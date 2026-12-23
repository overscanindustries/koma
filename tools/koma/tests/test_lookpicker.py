"""Exercise native hooks for the unified picker, including stored-ID compatibility."""

from test_bwrecipes import AUTO_ROW, INV, call_site, unit, B
from test_menu5_modes import boot, res, word, F, link
from koma.features import lookpicker as P

OPT = {"picker": "unified"}


def test_unified_roundtrip():
    u = unit(opts=OPT)
    for cursor, look in enumerate(P.ORDER, 1):
        u.w8(AUTO_ROW + 9, cursor)
        call_site(u, 0x58882)
        assert u.u8(B.ACT) == look
        assert u.u8(0x1B030) in (1, 3, 6)
        call_site(u, 0x5B394)
        assert u.u8(AUTO_ROW + 9) == cursor
        assert u.u8(AUTO_ROW + 8) == 21
    u.w8(AUTO_ROW + 9, 1)
    call_site(u, 0x58882)
    assert (u.u8(0x1B030), u.u8(B.ACT)) == (1, 0)


def test_ghost_preserved_until_change():
    u = unit(opts=OPT)
    for base in (0, 2, 3, 4, 5, 6):
        u.w8(0x1B030, base)
        call_site(u, 0x5B394)
        assert u.read(AUTO_ROW + 8, 2) == bytes([22, 22])
        assert word(u, u.sym("imgopts") + 84) == word(
            u, B.IMG_OPTS + 4 * (INV[base] - 1)
        )
        call_site(u, 0x58882)
        assert u.u8(0x1B030) == base and u.u8(B.ACT) == 0
        u.w8(AUTO_ROW + 9, 1)
        call_site(u, 0x58882)
        assert u.read(AUTO_ROW + 8, 2) == bytes([21, 1])


def test_lever_wrap_reverse_edit_and_empty():
    u = unit(opts=OPT)

    def move(direction):
        u.w8(B.ADJD + 9, (u.u8(B.ADJD + 9) - 1 + direction) % 21 + 1)
        call_site(u, B.SITES_ADJ_STEP[0])
        call_site(u, B.SITES_ADJ_COMMIT[0])
        return u.u8(B.ACT)

    call_site(u, B.SITE_ADJ_OPEN[0])
    assert [move(1) for _ in range(7)] == [*P.SHORTLIST[1:], 0]
    assert move(-1) == 18
    u.on_change(P.ROW, 0)
    assert P.mask_ids(u.read(P.MASK, 4)) == set(P.SHORTLIST) - {18}
    assert move(1) == 0
    assert move(-1) == 12
    u.uc.mem_write(P.MASK, P.mask_bytes(()))
    assert move(1) == 12 and move(-1) == 12


def test_essential_blocks_editor_and_transient_commands():
    r = link([F.make("menu5"), F.make("bwrecipes", OPT), F.make("settingsio-menu")])
    for layout in range(3):
        u = boot(r, layout=layout, feat=1)
        tab = res(r, "kf_menu5__ktab")
        for item in range(tab, res(r, "kf_menu5__ktab_end"), 16):
            if word(u, item) in (B.SAVE, B.RST):
                assert u.u8(item + 14) == 2
                u.uc.mem_write(word(u, item + 8) + 9, b"\x02")
        u.thumb(res(r, "kf_menu5__ksync_store"), {})
        assert u.read(B.SAVE, 2) == bytes(2)


def test_right_opens_editor_in_each_layout_and_confirmation_is_bound_to_source():
    from test_menu5_modes import _R0, _stock_maps, _load, text

    r = link(
        [
            F.make("menu5"),
            F.make("snapdist"),
            F.make("fullpress"),
            F.make("bwrecipes", OPT),
            F.make("settingsio-menu"),
        ]
    )

    def sym(name):
        return res(r, "kf_menu5__" + name)

    for layout in range(3):
        u = boot(r, layout=layout)

        def put(address, value):
            u.uc.mem_write(address, bytes([value]))

        for a in (0x29E14, 0x5AAF0, 0x5AEB4, 0x79118, 0xD3A68, 0x6BDEA, 0xE3698):
            u.stub(a, "stub", r0=9 if a == 0xE3698 else 0)
        _stock_maps(u)
        u.thumb(sym("krowmap"), {})

        def open_list(pos, table=0):
            _load(u, table)
            put(sym("kmv") + 2, 0)  # previous synchronous SETUP return consumed LEFT
            page = (0, 6, 7)[table]
            put(0x1C23B8, page)
            put(0x1C23B9, 1)
            put(0x1C23F0, 3)
            put(0x1BEFE2, 1)  # stock sets its option latch on list entry
            row = u.u8((0x1A91BD, 0x1A91E3, 0x1A91EF)[table])
            put(0x1C23EE, row)
            put(0x1C23EF, pos)
            u.thumb(sym("kright"), {_R0: 0x17})
            if pos == 1:
                assert u.u8(0x1BEFE2) == 1
                return None
            assert u.u8(0x1BEFE2) == 0
            assert u.u8(0x1C23F0) == 0, (
                layout,
                table,
                row,
                word(u, 0x1C23C0 + 4 * page),
                u.read(word(u, 0x1C23C0 + 4 * page) + 12 * (row - 1), 12).hex(),
                u.read(0x1C23B8, 2),
                u.calls[-4:],
                u.u8(res(r, "koma_ess")),
            )
            put(sym("kmv") + 1, 1)
            put(0x1C23B9, 2)
            u.thumb(sym("setup_enter"), {_R0: 2})
            return word(u, 0x1C23E0)

        def edit(addr, pos):
            entry = next(
                x for x in range(sym("ktab"), sym("ktab_end"), 16) if word(u, x) == addr
            )
            put(word(u, entry + 8) + 9, pos)
            u.thumb(sym("ksync_store"), {})
            return text(u, word(u, word(u, word(u, entry + 8))))

        def key(code):
            return u.thumb(sym("classify"), {_R0: code})

        def finish():
            assert key(0x50) == 9
            # kright is stubbed at the modal SETUP call. Model its cleanup.
            put(sym("draft") + 16, 0)
            u.thumb(sym("ksync_load"), {})

        left, right, up, down, ok = 0x10, 0x20, 0x30, 0x40, 0x50
        put(0x1B030, 3)
        def details(custom=False):
            if custom:
                key(down)
                key(ok)
            for _ in range(3):
                key(down)
            key(ok)
            assert u.u8(0x1C23EE) == 1

        assert open_list(1) is None
        assert u.u8(0x1B030) == 3
        put(0x1B030, 4)
        assert open_list(22) == sym("ghost_editor")
        finish()
        target = P.ORDER.index(5) + 1
        record = B.REC + 4 * 12
        for i in range(3):
            assert open_list(target, i) == sym("tblE")
            assert (u.u8(B.ACT), u.u8(0x1B030)) == ((5, 3) if i else (0, 4))
            key(up)
            assert u.u8(0x1C23EE) == 1
            details()
            before = u.read(record, 12)
            old = u.u8(sym("draft") + 2)
            key(right if old < 8 else left)
            value = u.u8(sym("draft") + 2)
            assert value == (old + 1 if old < 8 else old - 1)
            u.thumb(sym("ksync_store"), {})
            assert u.read(record, 12) == before
            finish()
            assert u.u8(record + 1) == value
            assert (u.u8(B.ACT), u.u8(0x1B030)) == (5, 3)

        assert open_list(target) == sym("tblE")
        save = sym("tblE") + 5 * 12   # this fixture has no FX rows
        dst = B.REC + 17 * 12
        details()
        for _ in range(5):
            key(down)
        assert u.u8(dst + 10) != B.VALID
        key(right)
        finish()
        assert u.u8(dst + 10) == B.VALID
        assert u.u8(B.ACT) == 18
        assert u.u8(sym("kmv") + 3) == P.ORDER.index(18) + 1
        assert open_list(target) == sym("tblE")
        details()
        for _ in range(5):
            key(down)
        first = u.read(dst, 12)
        assert first == u.read(record, 12)
        key(up)
        key(up)
        key(right)
        key(down)
        key(down)
        key(right)
        key(ok)
        assert text(u, word(u, word(u, save))) == "REPLACE CUST 1"
        assert u.read(save + 8, 2) == bytes([2, 1])
        key(ok)  # NO cancels
        assert text(u, word(u, word(u, save))) == "SAVE TO CUSTOM"
        # A pending YES is discarded on navigation, including repeat keys.
        key(right)
        key(ok)
        key(right)
        key(0x32)
        key(0x42)
        assert u.read(save + 8, 2) == bytes([4, 1])
        assert text(u, word(u, word(u, save))) == "SAVE TO CUSTOM"
        assert u.read(dst, 12) == first
        key(right)
        key(ok)
        key(right)
        finish()
        assert u.u8(B.ACT) == 18
        assert u.read(dst, 12) != first
        assert u.read(record, 12) == first
        assert open_list(target) == sym("tblE")
        for _ in range(4):
            key(down)
        key(right)
        key(ok)
        assert u.u8(record + 10) == 0
        assert text(u, word(u, word(u, word(u, sym("tblE") + 4 * 12 + 4)))) == "DONE"
        key(down)
        assert u.u8(0x1C23EE) == 5
        key(right)  # no pending reset for a pristine look
        assert u.u8(sym("draft") + 11) == 0
        key(up)
        key(ok)
        for _ in range(5):
            key(down)
        key(right)
        key(ok)
        key(right)
        saved = u.read(dst, 12)
        put(B.ACT, 2)
        assert key(ok) == 9
        assert u.read(dst, 12) == saved
        put(sym("draft") + 16, 0)
        u.thumb(sym("ksync_load"), {})
        assert edit(0x1B8BC, 2) == "MODE RESTART"
        assert edit(0x1B8BC, 1) == "KOMA FEATURES"

        for source in (18, 19, 20):
            assert open_list(P.ORDER.index(source) + 1) == sym("tblE")
            details(custom=True)
            for _ in range(5):
                key(down)
            choices = [slot for slot in (1, 2, 3) if slot + B.NCUR != source]
            for code, expected in zip((right, right, right, left, left), [*choices, choices[-1], choices[0], 0]):
                key(code)
                assert u.u8(sym("draft") + 10) == expected
            key(up)
            finish()

        # An out-of-band same-ID change must not be overwritten by a stale draft.
        put(B.ACT, 0)
        assert open_list(target) == sym("tblE")
        key(down)
        key(right)
        put(record, 8)
        before = u.read(record, 12)
        finish()
        assert u.read(record, 12) == before

        for rid in (1, 12, 20):
            open_list(P.ORDER.index(rid) + 1)
            if rid == 20:
                key(down)
                key(ok)
            pref = P.mask_ids(u.read(P.MASK, 4)) ^ {rid}
            u.uc.mem_write(P.MASK, P.mask_bytes(pref))
            finish()
            assert P.mask_ids(u.read(P.MASK, 4)) == pref


def test_release_layout_includes_every_editor_control():
    from koma.features.menu5 import layout
    from koma.linker import collect_rows

    for release in ("koma11",):
        opts = F.SET_OPTIONS[release]
        rows, errors, _ = collect_rows(
            [F.make(n, opts.get(n)) for n in F.SETS[release]]
        )
        assert not errors
        main, editor, _ = layout(rows)
        assert [x[1] for x in main[::5]] == [
            "KOMA: FOCUS",
            "KOMA: EXPOSURE",
            "KOMA: DISPLAY",
            "KOMA: SYSTEM",
        ]
        assert [x[1]["label"] for x in main if x[0] == "row"] == [
            "SNAP FOCUS DIST.",
            "FULL PRESS SNAP",
            "AUTO-ISO MAX",
            "MIN. SHUTTER",
            "LONG EXP. LIMIT",
            "HIGHLIGHT ALERT",
            "FOCUS PEAKING",
            "KOMA FEATURES",
            "BACK UP TO SD",
        ]
        assert main[-1] == ("version",)
        assert [x[1]["label"] for x in editor] == [
            "CONTRAST",
            "KEY",
            "HIGHLIGHT",
            "SHADOW",
            "SHARPNESS",
            "SATURATION",
            "WARMTH",
            "TINT",
            "GRAIN",
            "VIGNETTE",
            "CURVE",
            "ADJ. DIAL",
            "SAVE TO CUSTOM",
            "RESET TO DEFAULT",
        ]


def test_edit_record_all_looks_stay_inactive_until_selected():
    from test_bwrecipes import CP, UC_ARM_REG_R0, UC_ARM_REG_R1

    u = unit(opts=OPT)
    u.w8(AUTO_ROW + 9, P.ORDER.index(1) + 1)
    call_site(u, 0x58882)

    def draft(op):
        u.thumb(u.sym("edit_record"), {UC_ARM_REG_R0: CP, UC_ARM_REG_R1: op})

    for look in P.ORDER[1:]:
        record = B.REC + (look - 1) * 12
        u.w8(CP, look)
        before = u.read(B.ACT, 15)
        draft(0)
        assert u.read(CP + 1, 9) == bytes(B.RECIPES[look - 1]["params"])
        assert u.u8(CP + 15) == B.RECIPES[look - 1]["type"] & 3
        draft(1)
        assert u.u8(record + 10) == 0
        u.w8(CP + 2, 1)
        u.w8(CP + 12, 2)
        u.w8(CP + 13, 3)
        draft(1)
        assert u.u8(record + 10) == B.VALID
        assert u.u8(B.ACT) == 1
        if look != 1:
            assert u.read(B.ACT, 15) == before
        else:
            assert u.u8(B.EB + 1) == 1
            assert u.read(B.FXG, 2) == bytes([2, 3])
        draft(0)
        assert u.u8(CP + 2) == 1 and u.read(CP + 12, 2) == bytes([2, 3])
        draft(3)
        assert u.u8(record + 10) == 0 and u.u8(B.ACT) == 1
        assert u.u8(0x1B030) == 3


def test_edit_record_active_target_updates_type_and_base():
    from test_bwrecipes import CP, UC_ARM_REG_R0, UC_ARM_REG_R1

    u = unit(opts=OPT)

    def draft(op):
        u.thumb(u.sym("edit_record"), {UC_ARM_REG_R0: CP, UC_ARM_REG_R1: op})

    u.w8(AUTO_ROW + 9, P.ORDER.index(18) + 1)
    call_site(u, 0x58882)
    assert u.u8(B.ACT) == 18 and u.u8(0x1B030) == 3
    u.w8(CP, 12)
    draft(0)
    u.w8(CP + 10, 1)
    draft(2)
    assert u.u8(B.ACT) == 18 and u.u8(0x1B030) == 1
    assert u.u8(B.SELB) == 1
    assert u.read(B.EB, 9) == u.read(CP + 1, 9)
    u.w8(CP, 18)
    draft(0)
    draft(3)
    assert u.u8(B.ACT) == 18 and u.u8(0x1B030) == 3
    assert u.u8(B.SELB) == 0


def test_markers_compare_effective_values_not_record_presence():
    from test_bwrecipes import CP, UC_ARM_REG_R0, UC_ARM_REG_R1
    from test_menu5_modes import text
    u = unit(opts=OPT)

    def draft(op):
        return u.thumb(u.sym("edit_record"), {UC_ARM_REG_R0: CP, UC_ARM_REG_R1: op})

    def label(look):
        addr = u.sym("imgopts") + 4 * P.ORDER.index(look)
        return text(u, word(u, word(u, addr)))

    call_site(u, 0x5B394)
    for rid in P.ORDER[1:]:
        name = B.RECIPES[rid - 1]["name"]
        assert label(rid) == name
        u.w8(CP, rid)
        draft(0)
        assert draft(4) == 0
        for index in (*range(1, 10), 12, 13, 14):
            original = u.u8(CP + index)
            u.w8(CP + index, original ^ 1)
            assert draft(4) == (0 if index == 14 else 1 << index)
            u.w8(CP + index, original)
            assert draft(4) == 0
        u.w8(CP + 12, 2)
        assert draft(1) == 1
    call_site(u, B.SITE_ADJ_OPEN[0])
    for rid in P.ORDER[1:]:
        assert len(label(rid)) <= 9 and label(rid).endswith("*") == (rid <= B.NCUR)
        u.w8(CP, rid)
        draft(0)
        u.w8(CP + 12, 0)
        assert draft(1) == 1
        assert u.u8(B.REC + 12 * (rid - 1) + 10) == B.VALID
    call_site(u, 0x5B394)
    for rid in P.ORDER[1:]:
        assert label(rid) == B.RECIPES[rid - 1]["name"]


def test_new_install_defaults_to_integrated_layout():
    from koma.unitemu import Unit
    r = link([F.make("menu5"), F.make("bwrecipes", OPT), F.make("settingsio-menu")])
    u = Unit(r.module)
    assert u.install() == 0
    assert u.u8(res(r, "kf_menu5__vars") + 12) == 3
    assert u.u8(res(r, "kf_menu5__vars") + 14) == 1
