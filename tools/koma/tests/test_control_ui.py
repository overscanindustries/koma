"""Compatibility and native footer checks for the unified Image Control picker."""

import random
from test_bwrecipes import B, call_site, unit
from test_menu5_modes import F, boot, link, res, word, _load, _stock_maps
from koma.features import lookpicker as P, menu5 as M, menu_footer as footer
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R7


def test_dial_preferences_use_persisted_ids_and_preserve_the_old_cycle():
    # The independent pre-0.6 order matters even for a fully customized dial.
    cycle = [0, 1, 5, 4, 3, 2, 6, 7, 8, 9, 10, 11, 12, 13, 17, 16, 14, 15, 18, 19, 20]
    assert list(P.DIAL_ORDER) == cycle
    assert sorted(P.ORDER) == list(range(21))
    assert [B.RECIPES[i - 1]["name"] for i in P.ORDER[1:]] == [
        "POSITIVE",
        "NEGATIVE",
        "WARM NEG",
        "SLIDE 50",
        "RETRO",
        "BLEACH",
        "MONO",
        "SOFT MONO",
        "MATTE",
        "FINE 100",
        "FILM 400",
        "DENSE",
        "HARD MONO",
        "HICON B&W",
        "NOIR",
        "SHINJUKU",
        "SELECT",
        "CUSTOM 1",
        "CUSTOM 2",
        "CUSTOM 3",
    ]
    u = unit(opts={"picker": "unified"})
    call_site(u, B.SITE_ADJ_OPEN[0])
    rng = random.Random(240)
    active = 0
    for mask in [0, 2**21 - 1, 1, 1 << 20] + [rng.getrandbits(21) for _ in range(6)]:
        prefs = P.mask_bytes(i for i in range(21) if mask >> i & 1)
        u.uc.mem_write(P.MASK, prefs)
        for step in [1] * 22 + [-1] * 22:
            cursor = u.u8(B.ADJD + 9)
            assert P.ORDER[cursor - 1] == active
            u.w8(B.ADJD + 9, (cursor - 1 + step) % 21 + 1)
            for k in range(1, 22):
                candidate = cycle[(cycle.index(active) + k * step) % 21]
                if mask & (1 << candidate):
                    active = candidate
                    break
            call_site(u, rng.choice(B.SITES_ADJ_STEP))
            call_site(u, rng.choice(B.SITES_ADJ_COMMIT))
            assert u.u8(B.ACT) == active
            assert u.read(P.MASK, 4) == prefs
            assert u.u8(0x1B030) in (1, 3, 6)


def test_localized_titles_and_contextual_footers():
    r = link(
        [
            F.make("menu5"),
            F.make("bwrecipes", {"picker": "unified"}),
            F.make("settingsio-menu"),
        ]
    )

    def sym(name):
        return res(r, "kf_menu5__" + name)

    for layout in range(3):
        for essential in (0, 1):
            u = boot(r, layout=layout, feat=essential)
            assert word(u, sym("metatab_g2") + 20) == len(M.G2_KEY) + (not essential)

            def put(addr, val):
                u.uc.mem_write(addr, bytes([val]))

            def hint(key):
                regs = {UC_ARM_REG_R0: key * 5, UC_ARM_REG_R7: key}
                u.run_site(footer.SITE, footer.SITE + 4, regs)
                return u.uc.reg_read(UC_ARM_REG_R0) + u.uc.reg_read(UC_ARM_REG_R1)

            for site in B.IMG_ROWS:
                table = word(u, site)
                for slot in range(9):
                    ptr = word(u, table + 4 * slot)
                    if slot == 1 and not essential:
                        assert u.read(ptr, 28) == B.glyphs("IMAGE CONTROL")
                    else:
                        assert ptr == word(u, 0x191C44 + 4 * slot)
            for addr in (0x29E14, 0x5AAF0, 0x5AEB4):
                u.stub(addr, "stub", r0=0)
            _stock_maps(u)
            u.thumb(sym("krowmap"), {})
            for table, page in enumerate((0, 6, 7)):
                _load(u, table)
                put(0x1C23B8, page)
                put(M.D_TAB, 1)
                put(M.D_STATE, 3)
                put(M.D_ROW + 1, 2)
                row = u.u8((0x1A91BD, 0x1A91E3, 0x1A91EF)[table])
                for n in [0, 1, row, 31]:
                    put(M.D_ROW, n)
                    want = (
                        sym("hint_list_end") if n == row and not essential else 0x1F34A8
                    )
                    assert hint(4) == want, (layout, essential, page, n, row)
                put(M.D_ROW, row)
                put(M.D_ROW + 1, 22)
                assert hint(4) == 0x1F34A8
            put(M.D_TAB, 2)
            put(M.D_STATE, 2)
            if not essential:
                put(sym("draft") + 16, 1)
            if not essential:
                u.uc.mem_write(M.D_TBL, sym("dial_table").to_bytes(4, "big"))
                assert hint(3) == sym("hint_edit_end")
            for name in ("tblE", "std_editor", "ghost_editor", "tbl1"):
                u.uc.mem_write(M.D_TBL, sym(name).to_bytes(4, "big"))
                for key in range(1, 29):
                    want = 0x1F3458 + key * 20
                    if key == 3 and not essential and name in ("tblE", "std_editor"):
                        want = sym("hint_edit_end")
                    assert hint(key) == want, (name, key)


def test_gr_ii_iso_neighbors_reload_and_commit_in_all_still_modes():
    from koma.features import autoiso
    from koma.linker import collect_rows

    features = [
        F.make(name, F.SET_OPTIONS["koma11"].get(name)) for name in F.SETS["koma11"]
    ]
    rows, errors, _ = collect_rows(features)
    assert not errors
    main, editor, _ = M.layout(rows)
    shoot, keys, setup, hidden = M.g2_layout(rows, main, editor)
    assert not hidden
    iso = shoot.index("ISO SETTING")
    assert [r[1]["id"] for r in shoot[iso + 1 : iso + 3]] == ["isomax", "slowshut"]
    assert all(item not in keys + setup for item in shoot[iso + 1 : iso + 3])
    r = link(features, resident="static")
    for essential in (0, 1):
        u = boot(r, layout=2, feat=essential)
        for a in (0x29E14, 0x5AAF0, 0x5AEB4, 0x5B4E4, 0x5A260):
            u.stub(a, "stock", 0)
        _stock_maps(u)
        base = r.manifest["layout"]["static_addr"]

        def locate(symbol):
            return (
                int(base, 16) + r.symbols["kf_menu5__" + symbol] - r.symbols["koma_res"]
            )

        u.thumb(locate("krowmap"), {})
        for i, site in enumerate((0x58882, 0x5A0A8, 0x5A0A8)):
            u.uc.mem_write(autoiso.SET_ISO, bytes([1, 2]))
            _load(u, i)
            high = locate("kmbuf") + 12 * (iso + 1) + 9
            if not essential:
                assert (u.u8(high), u.u8(high + 12)) == (2, 3)
            u.uc.mem_write(high, b"\x05")
            u.uc.mem_write(high + 12, b"\x09")
            u.run_site(site, site + 4, {UC_ARM_REG_R0: int(i != 0)})
            assert u.read(autoiso.SET_ISO, 2) == (
                bytes([1, 2]) if essential else bytes([4, 8])
            )
            _load(u, i)
            if not essential:
                assert (u.u8(high), u.u8(high + 12)) == (5, 9)


def test_dial_has_no_stray_detail_hints():
    u = unit(opts={"picker": "unified"})
    assert u.read(word(u, B.ADJ_HINT_LIT), 22 * 12) == bytes(22 * 12)


def test_mode_exit_converts_display_cursor_to_stock_for_every_pam_commit():
    assert B.SITES_COMMIT == M.G2_COMMITS
    r = link(
        [
            F.make("menu5"),
            F.make("bwrecipes", {"picker": "unified"}),
            F.make("settingsio-menu"),
        ]
    )
    for layout in range(3):
        u = boot(r, layout=layout)
        for addr in (0x29E14, B.LOAD_PAM, B.COMMIT_PAM):
            u.stub(addr, "stock", 0)
        _stock_maps(u)
        u.thumb(res(r, "kf_menu5__krowmap"), {})
        for tid in (1, 2):
            for site, rid in ((0x58852, 11), (0x5A0A8, 12), (0x6DBB6, 4)):
                _load(u, tid)
                pos = u.u8((0x1A91E3, 0x1A91EF)[tid - 1])
                row = res(r, "kf_menu5__kmbuf") + 12 * (pos - 1)
                cursor = P.ORDER.index(rid) + 1
                u.uc.mem_write(row + 9, bytes([cursor]))
                u.run_site(site, site + 4, {UC_ARM_REG_R0: 0})
                assert u.u8(B.ACT) == rid, (layout, tid, site)
                assert u.u8(row + 9) == cursor
                assert u.u8(0x1B030) == (6 if rid == 4 else 1)


def test_stock_dispatch_slot_eight_cannot_index_past_image_mode_table():
    # Exercise actual 2.40 byte stores. Reaching slot eight in normal use
    # has not been established. Stub the peripheral getters only.
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_BIG_ENDIAN
    from unicorn.arm_const import UC_ARM_REG_PC
    from koma import firmware

    for mode, stop in ((0, 0x5A502), (2, 0x5A39C)):
        u = unit(opts={"picker": "unified"})
        dis = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_BIG_ENDIAN)
        for ins in dis.disasm(firmware.ram(B.COMMIT_PAM, 0x350), B.COMMIT_PAM):
            if ins.mnemonic == "bl":
                addr = int(ins.op_str[1:], 0)
                u.stub(addr, "getter", r0=mode if addr == 0x6F7EC else 0)
        u.w8(0x1BF01D, mode)
        u.uc.mem_write(0x1BD480, (8).to_bytes(4, "big"))
        u.w8(B.IMG_ROWS[1 + (mode == 2)] + 9, P.ORDER.index(9) + 1)
        u.thumb(0x58804, {}, stop=stop)
        assert u.uc.reg_read(UC_ARM_REG_PC) == stop
        assert (u.u8(0x1B030), u.u8(B.ACT)) == (3, 9)


def test_integrated_menu_groups_on_release_packages():
    from koma.linker import collect_rows
    for preset in ("koma11",):
        features = [F.make(n, F.SET_OPTIONS[preset].get(n)) for n in F.SETS[preset]]
        rows, errors, _ = collect_rows(features)
        assert not errors
        main, editor, _ = M.layout(rows)
        shoot, keys, setup, hidden = M.g2_layout(rows, main, editor)
        assert not hidden and M.G2_STRIP == ["SHOOTING", "CUSTOM", "SETUP"]
        def name(x):
            if not isinstance(x, tuple):
                return x
            return x[1]["id"] if x[0] == "row" else x[0]
        assert list(map(name, shoot[:10])) == [
            "IMG SET", "WHITE BALANCE", "ISO SETTING", "isomax", "slowshut",
            "FOCUS", "snapdist", "fullsnap", "PHOTOMETRY", "EXPOSURE COMP.",
        ]
        assert list(map(name, setup[:4])) == [3, 9, 30, "hilite"]
        assert [1, 2] == setup[18:20]
        assert list(map(name, setup[-3:])) == ["komafeat", "savecard", "version"]
        for table, spec, mapping, editor_pos in M.g2_shoot(shoot):
            assert spec[0] == ("stock", 5)
            assert not editor_pos
            assert any(old == 5 and new == 1 for _, old, new in mapping)


def test_user_guides_follow_picker_order_and_auto_iso_defaults():
    from pathlib import Path
    from koma.features import autoiso

    docs = Path(__file__).resolve().parents[3] / "docs"
    order = ", ".join(["STANDARD"] + [B.RECIPES[i - 1]["name"] for i in P.ORDER[1:]])
    for guide in (docs / "user-guide.md", docs / "ja/user-guide.md"):
        text = guide.read_text(encoding="utf-8")
        assert order in text
        assert f"| AUTO-ISO MAX | {autoiso.ISO_OPTIONS[0]}," in text
        assert f"| MIN. SHUTTER | {autoiso.SS_OPTIONS[0]}," in text
