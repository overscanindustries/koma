"""The run-once installer and remover on the emulated camera: cold boots of the Koma firmware from one simulated 2 GB card."""
import tempfile
from pathlib import Path

from _card import HOOK_POST, Card, calls, internal, internal_memory, koma_image
from _util import fw
from koma.emu.grdemu.boot import Emu, Scenario
from koma.emu.grdemu.sdhost import SdConfig
from koma.linker import MANIFEST_MAGIC
from test_once import linked, once, package, release_1_0, remove

SECTORS, SPC = 3_970_048, 64


def boot(card, contents):
    """One cold boot. -> (internal memory after it, is a Koma package running)"""
    emu = Emu(Scenario(name="once", image=koma_image(), max_insns=int(4e8),
                       sd_model=SdConfig(image=str(card.path), card_type="sdsc_v1", writeback=True)))
    internal(emu, contents)

    def script(m, ram):
        yield from ()
    st = calls(emu.m, HOOK_POST, script, after=1)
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
