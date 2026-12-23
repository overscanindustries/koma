"""koma-setup.html as a local file and as the hosted site, and the camera's reports, for tests."""
from __future__ import annotations

from pathlib import Path

import bundle_install as bundle


def page(folder: Path) -> Path:
    out = folder / "koma-setup.html"
    out.write_text(bundle.render(bundle.PAGE.read_text(encoding="utf-8"), bundle.load()), encoding="utf-8")
    return out


def site(folder: Path) -> Path:
    """The hosted page under /koma/, as GitHub Pages serves it. Returns the web root."""
    root = folder / "root"
    (root / "koma").mkdir(parents=True)
    text = page(folder).read_text(encoding="utf-8")
    (root / "koma" / "index.html").write_text(bundle.site(text), encoding="utf-8")
    return root


def report(mode: str, result: str, src: dict | None = None, before: dict | None = None) -> str:
    """The camera's IROMINST.TXT. src and before: {bytes, sum} of a package."""
    head = f"koma={'remove' if mode == 'remove' else 'once'}\nversion=1\nmounted=0\nmount_rc=0x00000000\nmode={mode}\n"
    if mode == "remove":
        return head + ("remove_rc=0x00000000\n" if result == "removed" else "") + f"result={result}\nend=1\n"

    def copy(prefix, p):
        return (f"{prefix}_size={p['bytes'] if p else 0}\n{prefix}_sum={p['sum'] if p else '0x00000000'}\n"
                f"{prefix}_valid={int(bool(p))}\n")

    return (head + copy("src", src) + copy("dst_before", before) + ("copy_rc=0\n" if result in ("installed", "recovered") else "")
            + copy("dst", src) + f"result={result}\nirom=GRMOD.BIN size={src['bytes']}\nend=1\n")
