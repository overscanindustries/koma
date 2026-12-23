"""Build a release from source: the package, its run-once installer and remover, and what dist-release/ ships of them.

A module holds stock bytes, so only deltas ship (loader.encode_delta). DIR gets:

  koma-VERSION.grmod.delta, koma-VERSION-install.grmod.delta, koma-VERSION-remove.grmod.delta
  koma-VERSION.json      the manifest (`manifest()` below) that the installer pages and tools read
  SHA256SUMS             of every other file in DIR, for `shasum -c`; the rebuilt modules' hashes are in the manifest
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import features as F
from . import firmware as fw
from . import irom, loader
from .linker import KOMA_VERSION, LinkError, link
from .selfcheck import selfcheck

SET = "koma11"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build() -> tuple[dict[str, bytes], dict]:
    """({"package" | "install" | "remove": module}, package sidecar manifest). The two card programs are built for the
    package linked here, so they cannot name another one."""
    from .cli import _features
    r = link(_features(SET, []), resident=F.SET_RESIDENT[SET])
    if not selfcheck(r.module, r.manifest, verbose=False)["ok"]:
        raise LinkError(["selfcheck failed; run `koma build` and `koma selfcheck` for the details"])
    return dict(package=r.module, install=irom.build_once(r.module), remove=irom.build_remove(r.module)), r.manifest


def names() -> dict[str, str]:
    base = f"koma-{KOMA_VERSION}"
    return dict(package=f"{base}.grmod", install=f"{base}-install.grmod", remove=f"{base}-remove.grmod")


def manifest(modules: dict[str, bytes], deltas: dict[str, bytes], side: dict) -> dict:
    def described(kind):
        size, total = irom.identity(modules[kind])
        return dict(name=names()[kind], bytes=size, sum=f"{total:#010x}", sha256=_sha(modules[kind]),
                    delta=dict(file=names()[kind] + ".delta", bytes=len(deltas[kind]), sha256=_sha(deltas[kind])))
    return dict(
        schema="koma-release-v1",
        version=KOMA_VERSION,
        stock_sha256=loader.STOCK_SHA256,
        package=dict(described("package"), **{k: side[k] for k in (
            "version_string", "build_id", "menu_version", "photo_tag", "min_firmware_gen")}),
        # card: the file name each module takes on the card; report: lines of the IROMINST.TXT it writes;
        # success: its good `result=` values
        install=dict(described("install"), report=dict(koma="once", version="1", mode="install"),
                     success=["installed", "recovered", "same"],
                     card=dict(program="GRMOD.BIN", package="KOMAPKG.BIN", report="IROMINST.TXT", backup="KOMABAK.BIN")),
        remove=dict(described("remove"), report=dict(koma="remove", version="1", mode="remove"),
                    success=["removed", "absent"],
                    card=dict(program="GRMOD.BIN", marker="KOMARM.TXT", report="IROMINST.TXT", backup="KOMABAK.BIN")),
        # firmware the two programs run on, and the earlier packages they replace or remove
        firmware=[dict(tag=t, sha256=s) for t, s in irom.IMAGES.items()],
        previous=[dict(name=n, bytes=b, sum=f"{c:#010x}", sha256=s) for n, (b, c, s) in irom.RELEASES.items()],
    )


def make(out: Path, modules_dir: Path | None = None) -> list[tuple[str, str]]:
    """Write the release into `out`; returns the (name, sha256) list of the modules and of this version's files."""
    modules, side = build()
    stock = fw.stock()
    deltas = {k: loader.encode_delta(stock, m) for k, m in modules.items()}
    side_json = f"koma-{KOMA_VERSION}.json"
    text = (json.dumps(manifest(modules, deltas, side), indent=2) + "\n").encode()
    out.mkdir(parents=True, exist_ok=True)
    sums = []
    for kind, name in names().items():
        (out / f"{name}.delta").write_bytes(deltas[kind])
        sums += [(name, _sha(modules[kind])), (f"{name}.delta", _sha(deltas[kind]))]
        if modules_dir:
            modules_dir.mkdir(parents=True, exist_ok=True)
            (modules_dir / name).write_bytes(modules[kind])
    if modules_dir:
        (modules_dir / f"{names()['package']}.json").write_text(json.dumps(side, indent=1) + "\n")
    (out / side_json).write_bytes(text)
    sums.append((side_json, _sha(text)))
    shipped = sorted(p for p in out.iterdir() if p.is_file() and p.name.startswith("koma-") and p.suffix in (".delta", ".json")
                     and not p.name.endswith(".grmod.json"))
    (out / "SHA256SUMS").write_text("".join(f"{_sha(p.read_bytes())}  {p.name}\n" for p in shipped))
    return sums
