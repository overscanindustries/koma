"""Trace real 2.40 registration and shutdown copy code with peripheral getters stubbed."""
from test_menu5_modes import boot, F, link, Unit
from koma.features import bwrecipes as B, mysettings as M
from unicorn.arm_const import UC_ARM_REG_R0


def test_my_settings_shutdown_and_restart():
    r = link([F.make("menu5"), F.make("bwrecipes", {"picker": "unified"}),
              F.make("mysettings"), F.make("settingsio-menu")])

    def start(mode):
        u = boot(r, feat=mode)
        for addr in (0x6E33C, 0x6DFA4, 0x6E91C, 0x6FBB0, 0x70A64, 0x7216E, 0x3CC28):
            u.stub(addr, "stock getter", 0)
        return u

    u = start(0)

    def put(addr, value):
        u.uc.mem_write(addr, bytes([value]))

    def register(slot, rid):
        put(B.ACT, rid)
        put(0x1B030, 3)
        site = (0x6D5AA, 0x6D5B4)[slot]
        u.thumb(site, {UC_ARM_REG_R0: slot}, stop=site + 4)
        assert u.u8(0x1B156 + slot) == 3

    def recall(slot, rid):
        put(0x1B0D4, slot)
        u.thumb(0x32BF0, {}, stop=0x32BF4)
        assert (u.u8(B.ACT), u.u8(0x1B030)) == (rid, 3)

    register(0, 1)
    register(1, 2)
    recall(3, 2)
    for slot, rid in ((0, 1), (1, 2)):
        recall(slot, rid)
        restarted = Unit(r.module)
        restarted.uc.mem_write(0x1B000, u.read(0x1B000, 4096))
        assert restarted.install() == 0
        assert restarted.u8(B.ACT) == restarted.u8(B.ST + 5) == rid
        assert restarted.u8(0x1B030) == 3
    put(M.SLOTS + 1, 0)
    recall(0, 0)
    put(M.SLOTS + 6, 1)
    recall(1, 0)
    register(0, 1)
    before = u.read(M.SLOTS, 8)
    u = start(1)
    u.uc.mem_write(M.SLOTS, before)
    register(0, 2)
    recall(0, 0)


def test_my_settings_changed_base_after_reselect():
    from test_menu5_modes import res
    from unicorn.arm_const import UC_ARM_REG_R1

    r = link([F.make("menu5"), F.make("bwrecipes", {"picker": "unified"}),
              F.make("mysettings"), F.make("settingsio-menu")])
    u = boot(r)
    for addr in (0x6E33C, 0x6DFA4, 0x6E91C, 0x6FBB0, 0x70A64, 0x7216E, 0x3CC28):
        u.stub(addr, "stock getter", 0)

    def change(addr, value):
        u.uc.mem_write(addr, bytes([value]))
        u.thumb(res(r, "kf_bwrecipes__on_change"), {UC_ARM_REG_R0: value, UC_ARM_REG_R1: addr})

    change(B.ACT, 1)
    u.thumb(0x6D5AA, {UC_ARM_REG_R0: 0}, stop=0x6D5AE)
    assert u.u8(0x1B156) == 3
    change(B.EB + B.P_TONE, 1)
    assert u.u8(0x1B030) == 6
    u.uc.mem_write(0x1B0D4, bytes([0]))
    u.thumb(0x32BF0, {}, stop=0x32BF4)
    assert u.u8(B.ACT) == 1 and u.u8(0x1B030) == 3
    restarted = Unit(r.module)
    restarted.uc.mem_write(0x1B000, u.read(0x1B000, 4096))
    assert restarted.install() == 0
    assert restarted.u8(B.ACT) == 1 and restarted.u8(B.EB + B.P_TONE) == 1
    assert restarted.u8(0x1B030) == 6
