"""Drive the linked editor classifier with deterministic key and dial sequences."""

import random

from test_menu5_modes import boot, F, link, res, word, text
from koma.features import bwrecipes as B, menu5 as M, lookpicker as P
from unicorn.arm_const import UC_ARM_REG_R0


def test_unified_editor_all_looks_in_all_layouts():
    r = link(
        [
            F.make("menu5"),
            F.make("bwrecipes", {"picker": "unified"}),
            F.make("fx"),
            F.make("settingsio-menu"),
        ]
    )

    def sym(name):
        return res(r, "kf_menu5__" + name)

    rng = random.Random(2005)
    for layout in range(3):
        u = boot(r, layout=layout)
        for site in (0xD3A68, 0x6BDEA, 0xE3698):
            u.stub(site, "stock", 9 if site == 0xE3698 else 0)

        def put(addr, val):
            u.uc.mem_write(addr, bytes([val]))

        def key(code):
            return u.thumb(sym("classify"), {UC_ARM_REG_R0: code})

        for pos, rid in enumerate(P.ORDER[1:], 2):
            put(M.D_TAB, 2)
            put(sym("kmv") + 1, 1)
            put(sym("kmv") + 3, pos)
            u.thumb(sym("setup_enter"), {UC_ARM_REG_R0: 2})
            table = word(u, M.D_TBL)
            draft = sym("draft")
            assert u.u8(draft) == rid and u.u8(draft + 16) == 1
            custom = rid > B.NCUR
            assert u.u8(M.D_CNT) == (3 if custom else 5)
            if custom:
                key(0x40)
                key(0x50)
                assert u.u8(M.D_CNT) == 5
            assert table == sym("tblE" if rid else "std_editor")
            before = u.read(0x1B000, 4096)
            row = 1
            if rid:
                kind = u.u8(draft + 15)
                names = [text(u, word(u, word(u, table + 12 * i))) for i in range(3)]
                assert (
                    names
                    == [
                        ["FILTER EFF.", "TONING", "TONE LEVEL"],
                        ["SATURATION", "WARMTH", "TINT"],
                        ["COLOR", "RANGE", "SATURATION"],
                    ][kind]
                ), (rid, names)
            for _ in range(3):
                key(0x40)
            key(0x50)
            count = 10 if custom else 9
            assert u.u8(M.D_CNT) == count
            # Exercise both ends, every row, repeated keys and normal keys.
            steps = [0x30] + [0x40] * 15 + [0x32] * 15
            steps += rng.choices([0x10, 0x12, 0x20, 0x22, 0x30, 0x32, 0x40, 0x42], k=40)
            for code in steps:
                if row == count and code == 0x20:
                    code = 0x30  # BACK is tested separately
                assert key(code) == 0xFF
                if code in (0x30, 0x32):
                    row = max(1, row - 1)
                if code in (0x40, 0x42):
                    row = min(count, row + 1)
                assert (u.u8(M.D_ROW), u.u8(M.D_PAGE), u.u8(M.D_STATE)) == (
                    row,
                    (row - 1) // 5 + 1,
                    2,
                )
                entry = table + 12 * (row - 1)
                assert 1 <= u.u8(entry + 9) <= u.u8(entry + 8)
            assert u.read(0x1B000, 4096) == before
            while row > 1:
                key(0x30)
                row -= 1
            assert key(0x50) == 9
            assert u.u8(B.ACT) == rid, (layout, rid, u.u8(B.ACT), u.read(draft, 20).hex())
            assert u.u8(0x1B030) == (B.imgset_of(list(u.read(draft + 1, 9)), u.u8(draft + 18)) if rid else 1)
            assert u.read(B.SAVE, 2) == bytes(2)
            put(draft + 16, 0)
            u.thumb(sym("ksync_load"), {})


def test_editor_marks_live_changes_and_respects_disabled_tone_level():
    r = link([F.make("menu5"), F.make("bwrecipes", {"picker": "unified"}),
              F.make("fx"), F.make("settingsio-menu")])
    u = boot(r, layout=2)

    def sym(name):
        return res(r, "kf_menu5__" + name)

    def put(addr, value):
        u.uc.mem_write(addr, bytes([value]))

    def key(code):
        return u.thumb(sym("classify"), {UC_ARM_REG_R0: code})

    def label(i):
        return text(u, word(u, word(u, sym("tblE") + 12 * i)))

    def title():
        return text(u, word(u, word(u, word(u, sym("ket_entry") + 4) + 8)))

    for site in (0xD3A68, 0x6BDEA, 0xE3698):
        u.stub(site, "stock", 9 if site == 0xE3698 else 0)
    put(M.D_TAB, 2)
    put(sym("kmv") + 1, 1)
    put(sym("kmv") + 3, P.ORDER.index(2) + 1)
    u.thumb(sym("setup_enter"), {UC_ARM_REG_R0: 2})
    before = u.read(0x1B000, 4096)
    assert title() == "SHINJUKU"
    left, right, up, down = 0x10, 0x20, 0x30, 0x40
    for _ in range(2):
        key(down)
    level = sym("tblE") + 12 * 2
    assert u.read(level + 8, 2) == bytes([1, 1])
    assert text(u, word(u, word(u, word(u, level + 4)))) == "--"
    key(right)
    assert u.u8(sym("draft") + 8) == 2
    key(up)
    key(right)
    assert label(1) == "TONING*" and label(2) == "TONE LEVEL"
    assert title() == "SHINJUKU*"
    assert u.read(level + 8, 2) == bytes([5, 3])
    key(down)
    key(right)
    assert label(2) == "TONE LEVEL*"
    key(left)
    key(up)
    key(left)
    assert title() == "SHINJUKU"
    assert not any(label(i).endswith("*") for i in range(5))
    for _ in range(2):
        key(down)
    key(right)
    assert u.u8(M.D_CNT) == 9
    for _ in range(5):
        key(down)
    key(right)
    assert title() == "SHINJUKU*" and label(5) == "GRAIN*"
    for _ in range(3):
        key(down)
    key(0x50)
    assert u.u8(M.D_ROW) == 4 and label(4) == "RESET TO DEFAULT"
    key(down)
    key(0x50)
    assert title() == "SHINJUKU*" and u.u8(M.D_ROW) == 5
    assert u.read(0x1B000, 4096) == before
    key(right)
    key(0x50)
    assert title() == "SHINJUKU"
    draft = sym("draft")
    assert u.u8(draft) == 2
    assert u.u8(draft + 6) == B.FILTERS.index("RED")


def test_copy_from_confirmation_reset_and_dial_list():
    r = link([F.make("menu5"), F.make("bwrecipes", {"picker": "unified"}),
              F.make("fx"), F.make("settingsio-menu")])
    u = boot(r)
    for site in (0xD3A68, 0x6BDEA, 0xE3698):
        u.stub(site, "stock", 9 if site == 0xE3698 else 0)

    def sym(name):
        return res(r, "kf_menu5__" + name)

    def put(addr, val):
        u.uc.mem_write(addr, bytes([val]))

    def key(*codes):
        for code in codes:
            assert u.thumb(sym("classify"), {UC_ARM_REG_R0: code}) == 0xff

    def label(index):
        return text(u, word(u, word(u, word(u, M.D_TBL) + 12 * index)))

    left, right, up, down, ok = 0x10, 0x20, 0x30, 0x40, 0x50
    put(M.D_TAB, 2)
    put(sym("kmv") + 1, 1)
    put(sym("kmv") + 3, P.ORDER.index(18) + 1)
    u.thumb(sym("setup_enter"), {UC_ARM_REG_R0: 2})
    assert [label(i) for i in range(3)] == ["COPY FROM", "ADJUST", "RESET TO DEFAULT"]
    initial = u.read(0x1b000, 4096)
    key(right, ok)
    assert label(0) == "REPLACE CUST 1"
    key(ok)
    assert label(0) == "COPY FROM"
    key(right, ok, right, down, up)
    assert label(0) == "COPY FROM"
    assert u.read(0x1b000, 4096) == initial
    key(right, ok, right, ok)
    dest = B.REC + 17 * 12
    assert u.read(dest, 9) == bytes(B.RECIPES[11]["params"])
    assert u.u8(dest + 10) == B.VALID and u.u8(B.ACT) == 0
    assert label(0) == "SATURATION"
    key(down, down, down, ok)
    assert label(8) == "CURVE"
    key(*([down] * 9), ok)
    assert label(4) == "BACK" and u.u8(M.D_ROW) == 4
    key(down, ok, down, right, ok)
    assert u.u8(dest + 10) == 0 and u.u8(B.ACT) == 0
    assert u.u8(M.D_ROW) == 3 and label(0) == "COPY FROM"
    put(sym("draft") + 16, 0)
    u.uc.mem_write(M.D_TBL, sym("tblG1").to_bytes(4, "big"))
    put(M.D_CNT, 10)
    put(M.D_ROW, 10)
    put(M.D_PAGE, 2)
    assert label(9) == "ADJ. LOOK LIST"
    before = u.read(P.MASK, 4)
    key(right)
    assert u.u8(M.D_CNT) == 21
    for i, rid in enumerate(P.ORDER):
        assert label(i) == (B.RECIPES[rid-1]["name"] if rid else "STANDARD")
        assert u.u8(sym("dial_table") + i * 12 + 9) == 1 + (rid in P.SHORTLIST)
        key(left if rid in P.SHORTLIST else right, down)
    assert u.read(P.MASK, 4) == before
    key(ok)
    assert u.read(P.MASK, 4) == P.mask_bytes(set(range(21)) - set(P.SHORTLIST))
    assert u.u8(M.D_ROW) == 10 and word(u, M.D_TBL) == sym("tblG1")


def test_legacy_curve_visible_until_restored_and_shinjuku_default_hint():
    from functools import reduce
    from operator import xor
    from koma.features import menu_footer
    from unicorn.arm_const import UC_ARM_REG_R7

    r = link([F.make("menu5"), F.make("bwrecipes", {"picker": "unified"}),
              F.make("fx"), F.make("settingsio-menu")])
    u = boot(r)
    for site in (0xD3A68, 0x6BDEA, 0xE3698):
        u.stub(site, "stock", 9 if site == 0xE3698 else 0)

    def sym(name):
        return res(r, "kf_menu5__" + name)

    def key(*codes):
        for code in codes:
            assert u.thumb(sym("classify"), {UC_ARM_REG_R0: code}) == 0xff

    def label(i):
        return text(u, word(u, word(u, sym("tblE") + 12 * i)))

    p = bytearray(B.CURATED[1]["params"] + [B.TYPE_BW])
    change = 1 if p[0] == 0 else -1
    p[0] += change
    record = bytes(p) + bytes([B.VALID, reduce(xor, p, 0x5a)])
    u.uc.mem_write(B.REC + 12, record)
    u.uc.mem_write(M.D_TAB, bytes([2]))
    u.uc.mem_write(sym("kmv") + 1, bytes([1, 0, P.ORDER.index(2) + 1]))
    u.thumb(sym("setup_enter"), {UC_ARM_REG_R0: 2})
    left, right, down, ok = 0x10, 0x20, 0x40, 0x50
    assert label(3) == "DETAILS*"
    key(right)
    assert label(0) == "FILTER EFF.*"
    u.run_site(menu_footer.SITE, menu_footer.SITE + 4, {UC_ARM_REG_R0: 15, UC_ARM_REG_R7: 3})
    assert text(u, word(u, sym("hint_long"))) == "DEFAULT RED"
    key(left, down, down, down, ok)
    assert label(8) == "CURVE*"
    key(*([down] * 8), left if change > 0 else right)
    assert label(8) == "CURVE"
    key(down, ok)
    assert label(3) == "DETAILS"
    key(ok)
    assert label(8) == "BACK" and u.u8(M.D_CNT) == 9
    assert u.read(B.REC + 12, 12) == record


def _editor_link():
    return link([F.make("menu5"), F.make("bwrecipes", {"picker": "unified"}),
                 F.make("fx"), F.make("settingsio-menu")])


def _open_editor(r, u, rid):
    for site in (0xD3A68, 0x6BDEA, 0xE3698):
        u.stub(site, "stock", 9 if site == 0xE3698 else 0)
    u.uc.mem_write(M.D_TAB, bytes([2]))
    u.uc.mem_write(res(r, "kf_menu5__kmv") + 1, bytes([1, 0, P.ORDER.index(rid) + 1]))
    u.thumb(res(r, "kf_menu5__setup_enter"), {UC_ARM_REG_R0: 2})

    def press(*codes):
        for code in codes:
            assert u.thumb(res(r, "kf_menu5__classify"), {UC_ARM_REG_R0: code}) == 0xff
    return press


def _record(source):
    from functools import reduce
    from operator import xor
    recipe = B.CURATED[source - 1]
    p = bytes(recipe["params"] + [recipe["type"]])
    return p + bytes([B.VALID, reduce(xor, p, 0x5a)])


def test_reset_refreshes_list_before_leaving_editor():
    r = _editor_link()
    u = boot(r)
    u.uc.mem_write(B.REC + 12, _record(2))
    u.uc.mem_write(B.REC + B.N * 12 + 1, bytes([0x51]))
    u.thumb(res(r, "kf_bwrecipes__refresh_names"), {})
    name = res(r, "kf_bwrecipes__imgopts") + 4 * P.ORDER.index(2)
    assert text(u, word(u, word(u, name))) == "SHINJUKU*"
    press = _open_editor(r, u, 2)
    press(0x40, 0x40, 0x40, 0x40, 0x20, 0x50)
    assert u.u8(B.ACT) == 0 and u.u8(B.REC + 22) == 0
    assert text(u, word(u, word(u, name))) == "SHINJUKU"


def test_save_to_custom_never_overwrites_changed_destination():
    r = _editor_link()
    down, right, ok = 0x40, 0x20, 0x50
    for slot in range(3):
        dest = B.REC + (B.NCUR + slot) * 12
        for changed in (dest, B.REC + B.N * 12 + B.NCUR + slot):
            u = boot(r)
            u.uc.mem_write(dest, _record(1))
            press = _open_editor(r, u, 2)
            press(down, down, down, ok, *([down] * 7), *([right] * (slot + 1)), ok, right)
            assert u.u8(res(r, "kf_menu5__draft") + 17) == slot + 1
            if changed == dest:
                u.uc.mem_write(dest, _record(12))
            else:
                u.uc.mem_write(changed, bytes([0x57]))
            before = u.read(0x1b000, 4096)
            press(ok)
            assert u.read(0x1b000, 4096) == before


def test_copy_from_all_named_looks_preserves_kind_and_effects():
    r = _editor_link()
    right, ok = 0x20, 0x50
    fx = B.REC + B.N * 12
    for pos, source in enumerate(P.ORDER[1:B.NCUR + 1], 1):
        u = boot(r)
        slot = B.NCUR + (pos % 3) + 1
        dest = B.REC + (slot - 1) * 12
        u.uc.mem_write(dest, _record(1))
        u.uc.mem_write(fx + source - 1, bytes([0x5b]))
        press = _open_editor(r, u, slot)
        before = u.read(0x1b000, 4096)
        press(*([right] * pos), ok, right)
        assert u.read(0x1b000, 4096) == before
        press(ok)
        assert u.read(dest, 12) == _record(source)
        assert u.u8(fx + slot - 1) == 0x5b and u.u8(B.ACT) == 0
        assert u.u8(res(r, "kf_menu5__draft") + 18) == B.CURATED[source - 1]["type"]


def test_tone_level_disabled_and_reenabled_with_pending_edit():
    from koma.features import menu_footer
    from unicorn.arm_const import UC_ARM_REG_R1, UC_ARM_REG_R7

    r = link([F.make("menu5"), F.make("bwrecipes", {"picker": "unified"}),
              F.make("fx"), F.make("settingsio-menu")])
    for save in (False, True):
        u = boot(r)
        for site in (0xD3A68, 0x6BDEA, 0xE3698):
            u.stub(site, "stock", 9 if site == 0xE3698 else 0)

        def sym(name):
            return res(r, "kf_menu5__" + name)

        def keys(*codes):
            for code in codes:
                assert u.thumb(sym("classify"), {UC_ARM_REG_R0: code}) == 0xff

        def hint():
            u.run_site(menu_footer.SITE, menu_footer.SITE + 4, {UC_ARM_REG_R0: 15, UC_ARM_REG_R7: 3})
            return u.uc.reg_read(UC_ARM_REG_R0) + u.uc.reg_read(UC_ARM_REG_R1)

        u.uc.mem_write(M.D_TAB, bytes([2]))
        u.uc.mem_write(sym("kmv") + 1, bytes([1, 0, P.ORDER.index(1) + 1]))
        u.thumb(sym("setup_enter"), {UC_ARM_REG_R0: 2})
        before = u.read(0x1B000, 4096)
        left, right, up, down = 0x10, 0x20, 0x30, 0x40
        keys(down, right, down, right, up, left, down)
        row = sym("tblE") + 24
        assert text(u, word(u, word(u, row))) == "TONE LEVEL"
        assert text(u, word(u, word(u, word(u, row + 4)))) == "--"
        assert hint() == sym("hint_save_only_end")
        keys(left, right)
        assert u.u8(sym("draft") + 8) == 3
        keys(up, right, down)
        assert text(u, word(u, word(u, row))) == "TONE LEVEL*"
        assert u.u8(row + 9) == 4 and hint() == sym("hint_long_end")
        assert text(u, word(u, sym("hint_long"))) == "DEFAULT 3"
        keys(up, left, down)
        assert hint() == sym("hint_save_only_end")
        if save:
            assert u.thumb(sym("classify"), {UC_ARM_REG_R0: 0x50}) == 9
            assert u.u8(B.ACT) == 1 and u.read(B.EB + 6, 2) == bytes([0, 3])
        else:
            # The stock cancel path commits the SETUP table, never the private draft.
            u.thumb(sym("ksync_store"), {})
            assert u.read(0x1B000, 4096) == before
