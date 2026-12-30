"""Koma 1.0 <-> 1.1 on one settings block. The released 1.0 package (rebuilt from its delta) and the current set are
installed back to back in the unit emulator, by reboot and by PARAM.DAT, and the photographer's data is compared.

Shared store (0x1b900): 20 look records, their GRAIN / VIGNETTE bytes, and the ADJ. DIAL mask at 0x1ba18. 1.0 also has
an editable STANDARD (id 21, record 0x1ba1c, FX 0x1ba14); 1.1 has not, and must leave those bytes as they are. 1.1 adds
two MY SETTINGS slots at 0x1ba38, which 1.0 must leave alone.
"""
from functools import lru_cache, reduce
from operator import xor
from pathlib import Path

import pytest
from _util import fw
from koma import cli
from koma import loader as L
from koma.features import bwrecipes as B, lookpicker as P, mysettings as M, settingsio as S
from koma.inspector import parse
from koma.linker import link
from test_settingsio import OPEN, CardUnit
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1

DELTA_1_0 = Path(__file__).resolve().parents[3] / "dist-release" / "koma-1.0.0.grmod.delta"
SHA256_1_0 = "dd67a69ec0de60997cc741351261b611a90142e09b9b1815ea3f8a315a0840c6"
BASE = 0x1B000
STD_FX, STD_REC, STD_ID = 0x1BA14, 0x1BA1C, 21
RECORDS, SLOTS = (B.REC, B.N * B.RECLEN + B.N), (M.SLOTS, 8)
STANDARD = ((STD_FX, 1), (STD_REC, 12))
IDS = [0, 1, 7, 12, 16, 18, 19, 20]


@lru_cache(maxsize=2)
def package(which):
    if which == "1.0":
        return L.apply_delta(fw.stock(), DELTA_1_0.read_bytes(), SHA256_1_0)
    return link(cli._features("koma11", []), resident=cli._set_resident("koma11")).module


def record(params, kind):
    r = bytes(params) + bytes([kind, B.VALID])
    return r + bytes([reduce(xor, r[:10], 0x5A)])


def block(active=0, mask=(0, 1, 5, 12, 20), feat=0, std=None):
    """What a 1.0 body holds: every look edited, CUSTOM 1-3 = a color, a mono and a selective look."""
    b = bytearray(0x1000)
    b[:4] = b"MG1H"
    b[0x30] = 1
    b[0x8B0:0x8B5] = b"KOMA\x01"
    b[0x8BC] = feat
    b[0x8B5:0x8B8] = bytes([2, 1, 3])                         # SNAP FOCUS DIST., FULL PRESS SNAP, AUTO-ISO MAX
    b[0x8C0] = active
    b[0x900:0x908] = b"RCP6\x06\xff\xff\x14"

    def put(addr, data):
        b[addr - BASE:addr - BASE + len(data)] = data
    for i, source in enumerate([*range(1, 18), 12, 9, 11]):
        look = B.RECIPES[source - 1]
        put(B.REC + 12 * i, record([look["params"][0], i % 9, *look["params"][2:]], look["type"]))
        put(B.REC + B.N * B.RECLEN + i, bytes([0x50 | i % 16]))
    put(P.MASK, P.mask_bytes(mask))
    if std:
        put(STD_REC, record(std, 1))
        put(STD_FX, b"\x56")
    return bytes(b)


class Card(CardUnit):
    """1.0's clockkeep reads its missing KOMATIME.TXT through a stale handle on a path error; answer a plain -1."""

    def _code(self, uc, a, size, _):
        if a == OPEN and "KOMATIME" in self.cstr(uc.reg_read(UC_ARM_REG_R0)):
            return self._ret(0xFFFFFFFF)
        return super()._code(uc, a, size, _)


def boot(which, settings, card=None):
    u = Card(package(which), card)
    u.uc.mem_write(BASE, settings)
    assert u.install() == 0 and u.callee_saved_ok
    assert not any(c[0] == "ASSERT/HALT" for c in u.calls)
    return u


def sync_1_0(u):
    """Run 1.0's bwrecipes init (its sync) once more on the live block. The package is pinned, so is its layout:
    bwrecipes occupies 0x44c0..0x7e18 of the resident block."""
    init, = [i for i in parse(package("1.0"))["inits"] if 0x44C0 <= i < 0x7E18]
    u.thumb(u.res_base + init, {})


def at(u, *spans):
    return [u.read(a, n) for a, n in spans]


def mask(u):
    return P.mask_ids(u.read(P.MASK, 4))


@pytest.mark.parametrize("active", IDS)
def test_upgrade_keeps_looks_active_look_and_dial(active):
    old = boot("1.0", block(active))
    before = old.read(BASE, 0x1000)
    assert old.u8(B.ACT) == active and at(old, RECORDS) == [block()[0x910:0x910 + 260]]
    for feat in (0, 1):
        new = boot("1.1", before[:0x8BC] + bytes([feat]) + before[0x8BD:])
        assert at(new, RECORDS) == at(old, RECORDS)
        assert new.u8(B.ACT) == active and new.u8(0x1B030) == old.u8(0x1B030)
        assert new.read(B.EB, 9) == old.read(B.EB, 9)
        assert new.read(B.FXG, 2) == old.read(B.FXG, 2)
        assert mask(new) == {0, 1, 5, 12, 20}
        assert new.read(0x1B8B5, 6) == old.read(0x1B8B5, 6)
        if not feat:
            assert new.u8(P.ROW) == (active in mask(new)) == 1 - old.u8(P.ROW)


def test_active_standard_becomes_normal_and_returns_on_rollback():
    std = [4, 7, 4, 4, 4, 5, 3, 3, 4]
    old = boot("1.0", block(STD_ID, std=std))
    assert old.u8(B.ACT) == STD_ID and old.read(STD_REC, 9) == bytes(std)       # 1.0 accepts this store
    new = boot("1.1", old.read(BASE, 0x1000))
    assert (new.u8(B.ACT), new.u8(0x1B030)) == (0, 1)
    assert new.read(B.ST + 8, 5) == bytes(5)                       # no look, color or effect published for the shot
    assert at(new, *STANDARD, RECORDS) == at(old, *STANDARD, RECORDS)
    back = boot("1.0", new.read(BASE, 0x1000))
    assert at(back, *STANDARD, RECORDS) == at(old, *STANDARD, RECORDS)


def test_standard_id_in_essential_mode_stays_harmless_until_full():
    old = boot("1.0", block(STD_ID, feat=1, std=[4, 7, 4, 4, 4, 5, 3, 3, 4]))
    new = boot("1.1", old.read(BASE, 0x1000))
    assert new.u8(0x1B8BC) == 1 and new.u8(B.ACT) in (0, STD_ID)
    full = bytearray(new.read(BASE, 0x1000))
    full[0x8BC] = 0
    new = boot("1.1", bytes(full))
    assert (new.u8(B.ACT), new.u8(0x1B030)) == (0, 1) and at(new, RECORDS) == at(old, RECORDS)


@pytest.mark.parametrize("active", IDS)
def test_rollback_keeps_looks_and_dial(active):
    seed = bytearray(block(active))
    seed[M.SLOTS - BASE:M.SLOTS - BASE + 8] = bytes([18, 237, 1, 0x4B, 19, 236, 3, 0x4B])
    new = boot("1.1", bytes(seed))
    old = boot("1.0", new.read(BASE, 0x1000))
    assert old.u8(B.ACT) == active and at(old, RECORDS, SLOTS) == at(new, RECORDS, SLOTS)
    assert mask(old) == mask(new) == {0, 1, 5, 12, 20}
    if active:                                                     # 1.0 reloads the row (0 = ON) with the look
        assert old.u8(P.ROW) == 1 - (active in mask(old))
    sync_1_0(old)
    for look in (5, 1, 0, 20, active):                                      # and never writes the 1.1 row back as a choice
        old.uc.mem_write(B.ACT, bytes([look]))
        sync_1_0(old)
        assert mask(old) == mask(new) and at(old, RECORDS) == at(new, RECORDS)
    again = boot("1.1", old.read(BASE, 0x1000))
    assert at(again, RECORDS, SLOTS) == at(new, RECORDS, SLOTS) and again.u8(B.ACT) == active


def test_dial_edit_in_1_1_is_read_by_1_0():
    new = boot("1.1", block(5))
    r = link(cli._features("koma11", []), resident=cli._set_resident("koma11"))
    new.uc.mem_write(P.ROW, b"\0")
    new.thumb(new.res_base + r.symbols["kf_bwrecipes__on_change"] - r.symbols["koma_res"],
              {UC_ARM_REG_R0: 0, UC_ARM_REG_R1: P.ROW})
    assert mask(new) == {0, 1, 12, 20}
    old = boot("1.0", new.read(BASE, 0x1000))
    assert mask(old) == {0, 1, 12, 20} and old.u8(P.ROW) == 1


@pytest.mark.parametrize("bad", [bytes(4), b"\xff" * 4, b"\x01\x02\x03\x04"])
def test_a_damaged_mask_reads_as_the_default_list_on_both(bad):
    b = bytearray(block(1))
    b[P.MASK - BASE:P.MASK - BASE + 4] = bad
    new = boot("1.1", bytes(b))
    assert mask(new) == set(P.SHORTLIST) and new.u8(P.ROW) == 1
    assert mask(boot("1.0", new.read(BASE, 0x1000))) == set(P.SHORTLIST)


@pytest.mark.parametrize("direction", [("1.0", "1.1"), ("1.1", "1.0")])
def test_settings_file_from_the_other_release(direction):
    source, target = direction
    for active in (0, 1, 18, STD_ID) if source == "1.0" else (0, 1, 18):
        src = boot(source, block(active, std=[4, 7, 4, 4, 4, 5, 3, 3, 4]))
        f = S.with_checksum(src.card["PARAM.CUR"])
        assert S.verdict(f, recipes=True) == "ok"
        u = boot(target, block(3, mask=(2, 3)), {"PARAM.DAT": f})
        assert u.card["PARAM.OK"] == b"OK\r\n" and "PARAM.BAD" not in u.card
        assert at(u, RECORDS, *STANDARD) == at(src, RECORDS, *STANDARD) and mask(u) == mask(src)
        want = 0 if active == STD_ID else active
        assert u.u8(B.ACT) == want and (active == STD_ID or u.u8(0x1B030) == src.u8(0x1B030))
        assert u.read(B.EB, 9) == src.read(B.EB, 9) or want == 0
        if target == "1.0":
            sync_1_0(u)
            assert mask(u) == mask(src)
        if want or target == "1.1":
            assert u.u8(P.ROW) == ((want in mask(u)) == (target == "1.1"))


@pytest.mark.parametrize("essential", [0, 1])
@pytest.mark.parametrize("stock_only", [False, True])
def test_restore_preserves_stock_override_and_reselect_reapplies_look(essential, stock_only):
    import test_ksettings as usb
    from koma.features import settingsio_menu as menu

    # Save and restore a MONO selection which stock NORMAL has overridden.
    seed = bytearray(block(1))
    seed[0x906] = 1
    donor = boot("1.1", bytes(seed))
    assert donor.u8(B.ACT) == donor.u8(BASE + 0x30) == 1
    r = link(cli._features("koma11", []), resident=cli._set_resident("koma11"))

    def addr(u, name):
        return u.res_base + r.symbols[name] - r.symbols["koma_res"]

    donor.stub(menu.IRQ_SET, "irq_set", r0=0x13)
    donor.thumb(addr(donor, "kf_settingsio_menu__on_change"),
                {UC_ARM_REG_R0: menu.SAVE_YES, UC_ARM_REG_R1: menu.SAVE_BYTE})
    assert donor.u8(menu.STATUS_BYTE) == menu.SAVE_SAVED
    saved = bytearray(donor.card["PARAM.SAV"])
    assert saved[0x30] == 1
    if stock_only:
        saved[0x8B0:] = bytes(4096 - 0x8B0)
    else:
        saved[0x8C1:0x8CA] = bytes(9)  # discard stale edit and FX rows
        saved[0x8CC:0x8CE] = bytes([3, 3])
    target = bytearray(block(1 if stock_only else 12, feat=essential))
    target[0x30] = 3
    target[0x906] = target[0x8C0]
    restored = boot("1.1", bytes(target), {"PARAM.DAT": S.with_checksum(saved)})
    assert restored.card["PARAM.OK"] == S.OK_TEXT
    cur = bytearray(restored.card["PARAM.CUR"])
    assert (cur[0x8C0], cur[0x30]) == (1, 1)
    cur[0x8BC] = 0
    u = boot("1.1", S.with_checksum(cur))
    assert (u.u8(B.ACT), u.u8(BASE + 0x30)) == (1, 1)
    current = addr(u, "kf_bwrecipes__getcur")
    assert u.thumb(current, {}) == 0
    assert u.read(B.EB, 9) == donor.read(B.EB, 9)
    assert u.read(B.FXG, 2) == donor.read(B.FXG, 2)
    usb._idle(u)
    u.stub(usb.K.STOCK_APPLY, "apply")
    assert usb._kset(u, 0x8C0, 1)[0].startswith("200 ")
    assert u.u8(BASE + 0x30) == 3 and u.thumb(current, {}) == 1
    assert at(u, RECORDS) == at(donor, RECORDS)


@pytest.mark.parametrize("essential", [0, 1])
@pytest.mark.parametrize("source", ["1.0", "1.1", "stock", "unknown", "untagged"])
def test_direct_import_my_settings_by_source_layout(essential, source):
    slots = bytes.fromhex("01fe034b 02fd034b")
    seed = bytearray(block(1))
    seed[0x156:0x158] = bytes([3, 3])
    seed[0xA38:0xA40] = slots
    old = boot("1.0" if source == "1.0" else "1.1", bytes(seed))
    image = bytearray(old.card["PARAM.CUR"])
    target = bytearray(block(2, feat=essential))
    if source == "unknown":
        image[0x8D5:0x8DC] = b"240K9.9"
    if source == "untagged":
        image[0x8D0:0x8DC] = bytes(12)
    if source == "stock":
        image[0x8B0:] = bytes(4096 - 0x8B0)
        target[0xA38:0xA40] = slots
    image = S.with_checksum(image)
    u = boot("1.1", bytes(target), {"PARAM.DAT": image})
    if source in ("unknown", "untagged"):
        assert S.verdict(image, tag=b"240K1.1", recipes=True) == "bad:BAD RECIPE VERSION"
        assert u.card["PARAM.BAD"] == S.REASONS[9] and "PARAM.OK" not in u.card
        assert u.read(M.SLOTS, 8) == bytes(8) and u.u8(B.ACT) == 2
        return
    assert u.card["PARAM.OK"] == S.OK_TEXT and "PARAM.BAD" not in u.card
    expected = bytes(8) if source == "1.0" else slots
    assert u.card["PARAM.CUR"][0xA38:0xA40] == expected
    for addr in (0x6E33C, 0x6DFA4, 0x6E91C, 0x6FBB0, 0x70A64, 0x7216E, 0x3CC28):
        u.stub(addr, "stock getter", 0)
    for slot in (0, 1):
        u.uc.mem_write(BASE + 0xD4, bytes([slot]))
        u.uc.mem_write(B.ACT, bytes([3]))
        u.thumb(0x32BF0, {}, stop=0x32BF4)
        want = expected[slot * 4]
        assert (u.u8(B.ACT), u.u8(BASE + 0x30)) == (want, 3)
        restart = bytearray(u.block())
        restart[0x8BC] = 0
        full = boot("1.1", S.with_checksum(restart))
        assert (full.u8(B.ACT), full.u8(BASE + 0x30)) == (want, 3)
        assert full.read(M.SLOTS, 8) == expected


@pytest.mark.parametrize("essential", [0, 1])
@pytest.mark.parametrize("active,mode", [(0, 255), (1, 7), (STD_ID, 6)])
def test_direct_import_repairs_invalid_mode_and_converts_legacy_standard(essential, active, mode):
    src = boot("1.0", block(active, std=[4, 7, 4, 4, 4, 5, 3, 3, 4]))
    donor = bytearray(src.card["PARAM.CUR"])
    donor[0x30] = mode
    donor[0xA38:0xA40] = bytes.fromhex("01fe034b 02fd034b")
    image = S.with_checksum(donor)
    target = block(2, feat=essential)
    model = S.merge(target, image)
    assert model[0xA38:0xA40] == bytes(8)
    if active == STD_ID:
        assert (model[0x8C0], model[0x30]) == (0, 1)
    dest = boot("1.1", target, {"PARAM.DAT": image})
    assert dest.card["PARAM.OK"] == S.OK_TEXT
    current = bytearray(dest.card["PARAM.CUR"])
    assert current[0xA38:0xA40] == bytes(8)
    assert at(dest, *STANDARD) == at(src, *STANDARD)
    assert (current[0x8C0], current[0x30]) == ((1, 1 if essential else 3) if active == 1 else (0, 1))
    current[0x8BC] = 0
    full = boot("1.1", S.with_checksum(current))
    assert (full.u8(B.ACT), full.u8(BASE + 0x30)) == ((1, 3) if active == 1 else (0, 1))
