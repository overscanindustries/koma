"""widefs / widefs_init / rootlist on whole FAT32 cards, with the release package in the internal memory (_card.py)."""
import tempfile
from pathlib import Path

import pytest

from _card import CLOSE, HOOK_POST, HOOK_PRE, OPEN, WRITE, Card, calls, internal, internal_memory, koma_image, listing, text
from koma import cli
from koma.emu.grdemu.boot import Emu, Scenario
from koma.emu.grdemu.sdhost import SdConfig
from koma.features import widefs
from koma.linker import link


def boot(tmp, sectors, spc, files, essential=False):
    card = Card(Path(tmp) / "card.img", sectors, spc, files)
    emu = Emu(Scenario(name="widefs", image=koma_image(), max_insns=int(5e8),
                       sd_model=SdConfig(image=str(card.path), card_type="sdhc")))
    m = emu.m
    internal(emu, internal_memory(link(cli._features("koma11", []), resident=cli._set_resident("koma11")).module))
    if essential:
        m.at(HOOK_PRE, lambda mm: mm.uc.mem_write(0x1B8B0, b"KOMA\x01" + bytes(7) + b"\x01"))
    got = {}

    def script(_, ram):
        for path in ("/ATA1", "/IROM", "/ATA1/DCIM"):
            got[path] = yield from listing(m, ram, path)
        fd = yield OPEN, text(m, ram, "/ATA1/NEW.BIN"), 0x200
        got["wrote"] = yield WRITE, fd, text(m, ram + 32, "written by the camera"), 21
        yield CLOSE, fd
        got["after"] = yield from listing(m, ram, "/ATA1")
    st = calls(m, HOOK_POST, script, after=1)
    rep = emu.run()
    assert st.get("done"), rep["stop_reason"]
    got.update(wide=m.u32(widefs.FS_WIDE_OK), rows=all(bytes(m.uc.mem_read(a, len(bytes.fromhex(x)))) == bytes.fromhex(x)
                                                     for a, _, x, _, _ in widefs.DATA))
    emu.sd.card.image.close()
    return got


CARDS = {"64gb": (125_173_760, 64), "4gb": (7_744_512, 32)}     # sectors, sectors per cluster


@pytest.mark.parametrize("case", [("64gb", False), ("64gb", True), ("4gb", False)])
def test_fat32_card(case):
    size, essential = case
    files = {f"FILE{i:03}.BIN": b"" for i in range(40)}              # the root runs over several sectors
    with tempfile.TemporaryDirectory() as tmp:
        got = boot(tmp, *CARDS[size], files, essential)
    root = set(got["/ATA1"])
    assert {"DCIM", "WIDEFS.TXT", *files} <= root and len(root) == len(got["/ATA1"])
    assert got["wide"] == 1 and got["rows"]
    assert got["/IROM"] == ["GRMOD.BIN"] and got["/ATA1/DCIM"] == ["TEST.BIN", "100RICOH"]
    assert got["wrote"] == 21 and set(got["after"]) == root | {"NEW.BIN"}


def test_inert_without_the_sdhc_driver():
    """On a firmware without the driver widefs_init changes nothing, whatever the driver's words happen to hold."""
    from test_release import boot as unit_boot, release
    u = unit_boot(release())
    assert all(u.read(a, len(bytes.fromhex(x))) != bytes.fromhex(x) for a, _, x, _, _ in widefs.DATA)
