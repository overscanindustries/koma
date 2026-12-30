"""Exercise the combined, statically linked camera preset all the way to the pre-JPEG hook.

Stock routines and register writes are captured by the emulator. The Y and UV inputs
are synthetic and independent of CC2. This does not predict a camera JPEG.
"""
import struct

from test_bwrecipes import B, CP, RU, call_site, expect_shot, shot, rid
from test_fx import seed_of
from koma import cli
from koma.features import fx as X, selcolour as S
from koma.linker import link
from koma.features import menu5 as M, lookpicker as P
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R4

STRIDE, WIDTH, LINES = 352, 336, 8
Y, UV = X.Y8, S.UV8


class Camera(RU):
    def sym(self, name):
        return self.addr("bwrecipes", name)

    def addr(self, feature, name):
        return self.res_base + self.link.symbols[f"kf_{feature}__{name}"] - self.link.symbols["koma_res"]


def boot(preset="koma11", essentials=False):
    r = link(cli._features(preset, []), resident=cli._set_resident(preset))
    u = Camera(r.module)
    u.link = r
    u.uc.mem_map(0x08000000, 0x01000000)
    u.uc.mem_write(0x1B8B0, b"KOMA\x01" + bytes(7) + bytes([essentials]))
    u.uc.mem_write(CP + 0x268, struct.pack(">3H", 185, 64, 172))
    u.stub(B.SHARP_GET, "stock_sharp", 3)
    u.stub(X.TARGET, "post")
    assert u.install() == 0 and u.callee_saved_ok
    return u


def master(u, color=0, rng=0, grain=0, vig=0):
    geom = (STRIDE, WIDTH, LINES)
    y = X.synthetic_plane(*geom)
    uv, _ = S.synthetic_plane(*geom)
    u.uc.mem_write(CP + 0x54, struct.pack(">II3H", Y, UV, *geom))
    u.uc.mem_write(Y, y)
    u.uc.mem_write(UV, uv)
    u.w8(S.MODEB, u.u8(CP + 0x22))
    u.calls.clear()
    u.thumb(0x117380, {UC_ARM_REG_R4: CP}, stop=0x117386)
    assert u.calls == [("post", CP)], u.calls
    if grain or vig:
        seed = seed_of(u.read(u.addr("fx", "state"), X.STATE_LEN))
        y = X.reference_pass(y, *geom, grain, vig, seed)
    if color:
        uv = S.reference_pass(uv, *geom, S.reference_lut(2 * (color - 1) + rng))
    assert u.read(Y, len(y)) == y
    assert u.read(UV, len(uv)) == uv


def test_preset_factory_shots():
    u = boot()
    for site in (0xD3A68, 0x6BDEA, 0xE3698):
        u.stub(site, "stock", 9 if site == 0xE3698 else 0)

    def menu(sym):
        return u.addr("menu5", sym)

    for i, r in enumerate(B.RECIPES, 1):
        u.w8(M.D_TAB, 2)
        u.w8(menu("kmv") + 1, 1)
        u.w8(menu("kmv") + 3, P.ORDER.index(i) + 1)
        u.thumb(menu("setup_enter"), {UC_ARM_REG_R0: 2})
        if i > B.NCUR:  # ADJUST on the custom slot home page
            for key in (0x40, 0x50):
                assert u.thumb(menu("classify"), {UC_ARM_REG_R0: key}) == 0xff
        assert u.thumb(menu("classify"), {UC_ARM_REG_R0: 0x50}) == 9
        assert u.u8(B.ACT) == i
        p, kind = r["params"], r["type"]
        expect_shot(u, p, r["name"], kind)
        assert call_site(u, B.SITES_SHARP[1]) == p[B.P_SHARP] + 1
        master(u, p[5] + 1 if kind == B.TYPE_SEL else 0, p[6])
        u.w8(menu("draft") + 16, 0)
        u.thumb(menu("ksync_load"), {})


def test_preset_extremes_and_standard():
    u = boot("koma11")
    for i, r in enumerate(B.RECIPES, 1):
        kind = r["type"]
        u.on_change(B.ACT, i)
        for high in (True, False):
            p = [limit - 1 if high else 0 for limit in B.LIMITS[kind & 3]]
            p[0] = r["params"][0]
            for j, v in enumerate(p):
                u.on_change(B.EB + j, v)
            level = 3 if high else 1
            u.on_change(B.FXG, level)
            u.on_change(B.FXV, level)
            expect_shot(u, p, r["name"], kind)
            color = p[5] + 1 if kind == B.TYPE_SEL else 0
            master(u, color, p[6], level, level)
            u.on_change(B.ACT, 0)
            u.w8(0x1B030, 1)
            assert shot(u, mono=0) in ({}, {"1201800c": "4008993a"})
            assert not u.cc2 and not u.te
            master(u)
            u.on_change(B.ACT, i)


def test_essentials_ignores_saved_effects():
    u = boot("koma11", essentials=True)
    u.w8(B.ACT, rid("SELECT"))
    u.uc.mem_write(B.ST, B.MAGIC + bytes([B.STORE_VER, 11, 11, B.N, B.TYPE_SEL, 1, 1, 3, 3]))
    for n in (1, 2):
        assert not shot(u, mono=0, pass_=n)
        assert not u.cc2 and not u.te
    master(u)
    for site in B.SITES_SHARP:
        assert call_site(u, site) == 3
        assert u.calls == [("stock_sharp", 0)]


def test_stock_base_disables_saved_effects():
    u = boot()
    for name in ("SHINJUKU", "SELECT", "BLEACH"):
        u.on_change(B.ACT, rid(name))
        u.on_change(B.FXG, 3)
        u.on_change(B.FXV, 3)
        u.w8(0x1B030, 0)
        for n in (1, 2):
            assert not shot(u, mono=0, pass_=n)
            assert not u.cc2 and not u.te
        master(u)


def test_release_usb_protects_rollback_data():
    import test_ksettings as usb

    u = boot()
    u.stub(usb.K.STOCK_APPLY, "apply")
    usb._idle(u)
    for off in (0xA13, *range(0xA18, 0xA1C)):
        assert usb._kset(u, off, 0x5E)[0].startswith("200 ")
        assert u.u8(usb.BLK + off) == 0x5E
    before = u.read(usb.BLK, 4096)
    for off in (*range(0xA14, 0xA18), *range(0xA1C, 0xA28)):
        reply, _, _, writes = usb._kset(u, off, 0x5E)
        assert reply == usb.K.S451_RANGE and not writes
    assert u.read(usb.BLK, 4096) == before


def test_explicit_reselect_restores_base_without_committing_stale_rows():
    import test_ksettings as usb

    u = boot()
    u.stub(usb.K.STOCK_APPLY, "apply")
    usb._idle(u)

    def write(off, value):
        assert usb._kset(u, off, value)[0].startswith("200 ")

    for look, tone, base in ((1, 0, 3), (1, 1, 6), (12, 0, 1)):
        write(0x8C0, look)
        if tone:
            write(0x8C7, tone)
        write(0x8CC, 2)
        write(0x30, 3 if base == 1 else 1)
        assert u.thumb(u.sym("getcur"), {}) == 0
        records = u.read(B.REC, 260)
        u.uc.mem_write(B.EB, bytes(9))
        u.uc.mem_write(B.FXG, bytes(2))
        write(0x8C0, look)
        assert u.u8(0x1B030) == base and u.thumb(u.sym("getcur"), {}) == look
        assert u.read(B.REC, 260) == records and u.u8(B.FXG) == 2
