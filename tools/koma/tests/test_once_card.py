"""The run-once installer and remover on the emulated camera: cold boots of the Koma firmware from one simulated 2 GB card."""
import os
import tempfile
from pathlib import Path

from _card import HOOK_POST, OPEN, WRITE, Card, calls, internal, internal_memory, koma_image
from _util import fw
from koma.emu.grdemu.boot import Emu, Scenario
from koma.emu.grdemu.sdhost import SdConfig
from koma.linker import MANIFEST_MAGIC
from test_once import linked, once, package, release_1_0, remove

SECTORS, SPC = 3_970_048, 64


def boot(card, contents, cut=None):
    """One cold boot. -> (internal memory after it, is a Koma package running). With `cut`, the power goes at that write
    call to the internal file (0: right after it was deleted), with whatever had reached the flash by then."""
    emu = Emu(Scenario(name="once", image=koma_image(), max_insns=int(4e8),
                       sd_model=SdConfig(image=str(card.path), card_type="sdsc_v1", writeback=True)))
    internal(emu, contents)

    def script(m, ram):
        yield from ()
    st = calls(emu.m, HOOK_POST, script, after=1)
    if cut is not None:
        writes = {}                                                 # file handle -> writes; the internal copy is last

        def opened(m):
            if m.cstr(m.r(0)) == "/IROM/GRMOD.BIN" and m.r(1) == 0x200:
                writes["inside"] = 0
                if cut == 0:
                    m.stop("cut")

        def written(m):
            if "inside" in writes:
                writes["inside"] += 1
                if writes["inside"] > cut:
                    m.stop("cut")
        emu.m.at(OPEN, opened)
        emu.m.at(WRITE, written)
        assert emu.run()["stop_reason"] == "cut"
        emu.sd.card.image.close()
        return internal(emu), False
    rep = emu.run()
    assert st.get("done"), rep["stop_reason"]
    emu.sd.card.image.close()
    return internal(emu), bytes(emu.m.uc.mem_read(fw.PUBLISH, 4)) == MANIFEST_MAGIC


def test_upgrade_restart_and_removal():
    with tempfile.TemporaryDirectory() as tmp:
        card = Card(Path(tmp) / "install.img", SECTORS, SPC, {"KOMAPKG.BIN": package(), "GRMOD.BIN": once()}, fat16=True)
        contents, running = boot(card, internal_memory(release_1_0()))
        files = card.files()
        assert not running and "GRMOD.BIN" not in files
        assert b"result=installed\n" in files["IROMINST.TXT"] and files["IROMINST.TXT"].endswith(b"end=1\n")
        assert files["KOMABAK.BIN"] == release_1_0() and files["KOMAPKG.BIN"] == package()

        contents, running = boot(card, contents)                    # the same card again: 1.1 starts from inside
        after = card.files()
        assert running and "GRMOD.BIN" not in after and after["IROMINST.TXT"] == files["IROMINST.TXT"]
        log = after["KOMALOG.TXT"].decode("latin-1").upper()
        assert f"BUILD={linked().manifest['build_id'].upper()}" in log.replace(" ", ""), log[:300]

        card = Card(Path(tmp) / "remove.img", SECTORS, SPC, {"KOMARM.TXT": b"", "GRMOD.BIN": remove()}, fat16=True)
        contents, running = boot(card, contents)
        files = card.files()
        assert not running and "GRMOD.BIN" not in files and files["KOMABAK.BIN"] == package()
        assert b"result=removed\n" in files["IROMINST.TXT"]
        assert not boot(card, contents)[1]                          # nothing left to start


def install_card(tmp, name, **more):
    files = {"KOMAPKG.BIN": package(), **{k + ".BIN": v for k, v in more.items()}, "GRMOD.BIN": once()}
    return Card(Path(tmp) / f"{name}.img", SECTORS, SPC, files, fat16=True)


def test_partial_internal_files():
    new, old = package(), release_1_0()
    with tempfile.TemporaryDirectory() as tmp:
        for name, part, more, result in (("empty", b"", {}, "recovered"), ("new", new[:30_001], {}, "recovered"),
                                         ("old", old[:30_000], dict(KOMABAK=old), "recovered"),
                                         ("unproven", old[:30_000], {}, "unknown_prior")):
            card = install_card(tmp, name, **more)
            boot(card, internal_memory(part))
            files = card.files()
            assert f"result={result}\n".encode() in files["IROMINST.TXT"], (name, files["IROMINST.TXT"])
            size = len(new) if result == "recovered" else len(part)
            assert f"irom=GRMOD.BIN size={size}\n".encode() in files["IROMINST.TXT"]
            assert files.get("KOMABAK.BIN") == more.get("KOMABAK") and ("GRMOD.BIN" in files) == (result != "recovered")


def test_power_cut_during_the_copy():
    """The flash as it was when the power went, then a retry on the same card and a start from the inside."""
    with tempfile.TemporaryDirectory() as tmp:
        for cut in (0, 1, 60, 125) if os.environ.get("KOMA_FULL_SWEEP") == "1" else (60,):
            card = install_card(tmp, f"cut{cut}")
            contents, _ = boot(card, internal_memory(release_1_0()), cut)
            files = card.files()
            assert "GRMOD.BIN" not in files and files["KOMABAK.BIN"] == release_1_0()
            card = install_card(tmp, f"retry{cut}", KOMABAK=files["KOMABAK.BIN"])
            contents, _ = boot(card, contents)
            files = card.files()
            assert b"result=recovered\n" in files["IROMINST.TXT"] and files["KOMABAK.BIN"] == release_1_0()
            assert boot(card, contents)[1]
