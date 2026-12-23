"""Put the release into koma-setup.html, and build the hosted site.

flasher.json names the release; dist-release/koma-<release>.json (`koma make-release`) describes its files.

    python3 tools/komaset/web/bundle_install.py                 write the page
    python3 tools/komaset/web/bundle_install.py --check         the page holds exactly these files, and none of Ricoh's bytes
    python3 tools/komaset/web/bundle_install.py --release       the same, and the page is complete for the release
    python3 tools/komaset/web/bundle_install.py --site DIR      write the hosted page to DIR (runs --release first)
    KOMA_FIRMWARE=.../qrflect3 python3 tools/komaset/web/bundle_install.py --pin
                                                                rebuild firmware-1.0.delta and ricoh-blocks.bin

Only --pin needs Ricoh's file. Without it, Ricoh's bytes are found through ricoh-blocks.bin: 5-byte hashes of every
aligned 32-byte block of the firmware, so any shared run of 63 bytes or more is caught. With KOMA_FIRMWARE set, a shared
run of 16 bytes is caught in the Koma files and of 32 bytes in the rest of the page (its images hold shorter runs that
any file of their format does)."""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from koma import loader  # noqa: E402

PAGE = HERE / "koma-setup.html"
MANIFEST = HERE / "flasher.json"
BLOCKS = HERE / "ricoh-blocks.bin"
START, END = "const installData = ", "; // end install data"
IMAGES = {"installLogo": ("docs/assets/koma-logo-light.svg", "image/svg+xml"),
          "installLooks": ("docs/img/looks-real.jpg", "image/jpeg")}
SITE_URL = "https://overscanindustries.github.io/koma/"
BLOCK, HASH = 32, 5
CSP = re.compile(r'(<meta http-equiv="Content-Security-Policy" content=")[^"]*(">)')


class BundleError(ValueError):
    pass


def read(entry: dict) -> bytes:
    data = (ROOT / entry["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise BundleError(f"unexpected SHA-256 for {entry['file']}")
    return data


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def operations(delta: bytes):
    """(kind, length, literal bytes) of a KOMADLT1 delta."""
    if delta[:8] != loader.DELTA_MAGIC or delta[0x08:0x28].hex() != loader.STOCK_SHA256:
        raise BundleError("not a delta of Ricoh's 2.40 file")
    pos = 0x4C
    while pos < len(delta):
        word = struct.unpack_from(">I", delta, pos)[0]
        n = word & 0x3FFFFFFF
        pos += 4
        if word & 0x80000000:
            pos += 4
            yield "copy", n, b""
        elif word & 0x40000000:
            yield "zero", n, b""
        else:
            yield "literal", n, delta[pos:pos + n]
            pos += n


def outline(delta: bytes) -> bytes:
    """The delta's output with zeros where Ricoh's bytes go: enough to read Koma's own fields."""
    return b"".join(data if kind == "literal" else bytes(n) for kind, n, data in operations(delta))


def describe_package(delta: bytes) -> dict:
    out = outline(delta)
    version = re.search(rb"KOMA V(\d+\.\d+\.\d+) ([0-9A-F]{8}) G\d", out)
    body = out.find(b"KMOD")
    if out[:4] != b"GRMD" or not version or body < 0:
        raise BundleError("not a Koma package")
    major, minor, _ = version[1].decode().split(".")
    return dict(version=version[1].decode(), tag=f"240K{major}.{minor}", menu=f"2.40K{major}.{minor}",
                package=dict(delta=b64(delta), sha256=delta[0x28:0x48].hex(), bytes=len(out),
                             sum=f"0x{struct.unpack_from('>I', out, 16)[0]:08x}", build=version[2].decode(),
                             resident=struct.unpack_from(">I", out, body + 24)[0]))


def install_data(manifest: dict) -> dict:
    firmware = read(manifest["firmware"])
    if firmware[0x28:0x48].hex() != loader.KOMA10_SHA256:
        raise BundleError("the firmware delta does not make the Koma 1.0 firmware")
    data = describe_package(read(manifest["package"]))
    data["firmware"] = dict(delta=b64(firmware), sha256=loader.KOMA10_SHA256, tag="240K1.0")
    for key in ("install", "remove"):
        module = read(manifest[key]) if manifest[key] else None
        if module and module[:8] == loader.DELTA_MAGIC:
            data[key] = dict(delta=b64(module), sha256=module[0x28:0x48].hex())
            if data[key]["sha256"] != manifest[key].get("module", data[key]["sha256"]):
                raise BundleError(f"the {key} delta makes another module than the release manifest says")
        else:
            data[key] = module and dict(data=b64(module), sha256=hashlib.sha256(module).hexdigest())
    data["previous"] = [p for p in manifest["previous"] if p["sha256"] != data["package"]["sha256"]]
    return data


def release_manifest(release: str) -> dict:
    """What install_data needs: each file with its hash, from dist-release, plus the firmware delta of flasher.json."""
    dist = json.loads((ROOT / "dist-release" / f"koma-{release}.json").read_text())
    if dist["schema"] != "koma-release-v1" or dist["stock_sha256"] != loader.STOCK_SHA256:
        raise BundleError("unknown release manifest")
    entry = {k: dict(file=f"dist-release/{dist[k]['delta']['file']}", sha256=dist[k]["delta"]["sha256"],
                     module=dist[k]["sha256"]) for k in ("package", "install", "remove")}
    return dict(entry, previous=[{k: p[k] for k in ("bytes", "sum", "sha256")} for p in dist["previous"]])


def load() -> dict:
    spec = json.loads(MANIFEST.read_text())
    return dict(release_manifest(spec["release"]), **spec)


def render(page: str, manifest: dict) -> str:
    before, rest = page.split(START)
    _, after = rest.split(END)
    page = before + START + json.dumps(install_data(manifest), separators=(",", ":")) + END + after
    for element, (source, mime) in IMAGES.items():
        uri = f"data:{mime};base64,{b64((ROOT / source).read_bytes())}"
        page, n = re.subn(rf'(<img id="{element}"[^>]*?src=")[^"]*', lambda m: m[1] + uri, page)
        if n != 1:
            raise BundleError(f"{element} not found")
    return page


# ---------------------------------------------------------------- Ricoh's bytes
def payloads(page: str) -> dict[str, bytes]:
    """Everything a reader of the page could decode: the page itself, and every base64 string of 64 characters or more.
    A delta's operation words are left out, so each literal is searched by itself."""
    found = {"page text": page.encode()}
    koma = range(page.index(START), page.index(END))
    for i, match in enumerate(re.finditer(r"[A-Za-z0-9+/]{64,}={0,2}", page)):
        text = match[0]
        i = f"Koma file {i}" if match.start() in koma else f"image or sample {i}"
        data = base64.b64decode(text + "=" * (-len(text) % 4)) if len(text.rstrip("=")) % 4 != 1 else b""
        if data[:8] == loader.DELTA_MAGIC:
            for n, (kind, _, literal) in enumerate(operations(data)):
                if kind == "literal":
                    found[f"{i} literal {n}"] = literal
        else:
            found[i] = data
    return found


def plain(block: bytes) -> bool:
    return not block.strip(b"\0\xff") or len(set(block)) == 1


def block_hashes(stock: bytes) -> bytes:
    blocks = {stock[i:i + BLOCK] for i in range(0, len(stock) - BLOCK + 1, BLOCK)}
    return b"".join(sorted(hashlib.sha256(b).digest()[:HASH] for b in blocks if not plain(b)))


def ricoh_runs(page: str, stock: bytes | None = None) -> list[str]:
    """Where the page shares bytes with Ricoh's firmware: with ricoh-blocks.bin, or exactly with the file itself."""
    raw = BLOCKS.read_bytes()
    known = {raw[i:i + HASH] for i in range(0, len(raw), HASH)}
    windows = {n: {stock[i:i + n] for i in range(len(stock) - n + 1)} for n in (loader.DELTA_MIN_COPY, BLOCK)} if stock else {}
    hits = []
    for name, data in payloads(page).items():
        size = loader.DELTA_MIN_COPY if stock and name.startswith("Koma file") else BLOCK
        for i in range(len(data) - size + 1):
            window = data[i:i + size]
            shared = window in windows[size] if stock else hashlib.sha256(window).digest()[:HASH] in known
            if shared and not plain(window):
                hits.append(f"{name} at {i:#x}")
                break
    return hits


def firmware_delta(stock: bytes) -> bytes:
    """Koma's firmware image as a delta over the whole file; the 0x200-byte header is copied like everything else."""
    image = loader.build_koma10(stock)
    out = bytearray(loader.DELTA_MAGIC + bytes.fromhex(loader.STOCK_SHA256) + hashlib.sha256(image).digest()
                    + struct.pack(">I", len(image)))
    size = loader.DELTA_MIN_COPY
    where: dict[bytes, int] = {}
    for i in range(len(stock) - size + 1):
        where.setdefault(stock[i:i + size], i)

    def copy(at, n):
        out.extend(struct.pack(">II", 0x80000000 | n, at - 0x200 + loader.LOAD))

    def literal(data):
        if data:
            out.extend(struct.pack(">I", len(data)) + data)

    pos, kept = 0, bytearray()
    while pos < len(image):
        n, at = 0, pos
        while pos + n < len(image) and image[pos + n] == stock[pos + n] and n < 0x3FFFFFFF:
            n += 1
        if n < size:
            at = where.get(image[pos:pos + size], -1)
            n = 0
            while at >= 0 and pos + n < len(image) and at + n < len(stock) and image[pos + n] == stock[at + n]:
                n += 1
        if n < size:
            kept.append(image[pos])
            pos += 1
            continue
        literal(kept)
        kept = bytearray()
        copy(at, n)
        pos += n
    literal(kept)
    return bytes(out)


# ---------------------------------------------------------------- the site
def site(page: str) -> str:
    """The page as hosted: no network at all, and only its own script may run."""
    scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
    hashes = " ".join(f"'sha256-{b64(hashlib.sha256(s.encode()).digest())}'" for s in scripts)
    policy = (f"default-src 'none'; script-src {hashes}; style-src 'unsafe-inline'; img-src data: blob:; "
              "base-uri 'none'; form-action 'none'")
    page, n = CSP.subn(lambda m: m[1] + policy + m[2], page)
    title = re.search(r"<title>(.*?)</title>", page)[1]
    text = re.search(r'<meta name="description" content="([^"]*)"', page)[1]
    social = "".join(f'<meta property="og:{k}" content="{html.escape(html.unescape(v))}">\n' for k, v in (
        ("type", "website"), ("title", title), ("description", text), ("url", SITE_URL),
        ("image", SITE_URL + "preview.jpg"), ("image:alt", "One scene photographed with nine Koma looks")))
    social += f'<meta name="twitter:card" content="summary_large_image">\n<link rel="canonical" href="{SITE_URL}">\n'
    page, m = re.subn(r"</head>", lambda _: social + "</head>", page, count=1)
    page, k = re.subn(r'<html lang="en">', '<html lang="en" data-hosted>', page, count=1)
    if (n, m, k) != (1, 1, 1):
        raise BundleError("the page's head has changed")
    return page


def check(page: str, manifest: dict, release: bool = False) -> None:
    if render(page, manifest) != page:
        raise BundleError("koma-setup.html is not up to date: run bundle_install.py")
    stock = loader.read_stock(Path(os.environ["KOMA_FIRMWARE"])) if os.environ.get("KOMA_FIRMWARE") else None
    hits = ricoh_runs(page) + (ricoh_runs(page, stock) if stock else [])
    if hits:
        raise BundleError("the page holds bytes of Ricoh's firmware: " + ", ".join(hits))
    if release:
        missing = [k for k in ("install", "remove") if not manifest[k]]
        version = install_data(manifest)["version"]
        if missing or version != manifest["release"]:
            raise BundleError(f"not ready to release {manifest['release']}: the package is {version}"
                              + (f"; {' and '.join(missing)} missing" if missing else ""))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = ap.add_mutually_exclusive_group()
    what.add_argument("--check", action="store_true")
    what.add_argument("--release", action="store_true")
    what.add_argument("--site", type=Path, metavar="DIR")
    what.add_argument("--pin", action="store_true")
    args = ap.parse_args()
    manifest = load()
    if args.pin:
        stock = loader.read_stock(Path(os.environ["KOMA_FIRMWARE"]))
        BLOCKS.write_bytes(block_hashes(stock))
        delta = firmware_delta(stock)
        (ROOT / manifest["firmware"]["file"]).write_bytes(delta)
        print("firmware sha256", hashlib.sha256(delta).hexdigest())
        return
    page = PAGE.read_text(encoding="utf-8")
    if not (args.check or args.release or args.site):
        PAGE.write_text(render(page, manifest), encoding="utf-8")
        return
    check(page, manifest, release=not args.check)
    if args.site:
        args.site.mkdir(parents=True, exist_ok=True)
        (args.site / "index.html").write_text(site(page), encoding="utf-8")
        shutil.copyfile(ROOT / IMAGES["installLooks"][0], args.site / "preview.jpg")


if __name__ == "__main__":
    try:
        main()
    except (BundleError, OSError, KeyError) as exc:
        sys.exit(f"bundle_install: {exc}")
