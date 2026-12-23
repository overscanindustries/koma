"""Shooting controls exercised together in the installed 0.7 camera presets."""
import struct
from itertools import product

from _util import fw
from test_snapdist import CAL, ROM_CAL, EXPECT, snap_routine, preset, fp_sensor, fp_pending
from test_longexp import state
from koma import cli
from koma.features import autoiso as A, fullpress, snapdist, longexp
from koma.linker import link
from koma.unitemu import Unit
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1


def installed(name, essentials=False):
    r = link(cli._features(name, []), resident=cli._set_resident(name))
    u = Unit(r.module)
    u.uc.mem_map(CAL, 0x2000)
    u.uc.mem_write(CAL, fw.ram(ROM_CAL, 0x2000))
    u.uc.mem_write(0x1B8B0, b"KOMA\x01" + bytes(7) + bytes([essentials]))
    u.uc.mem_write(0x2C9E28, struct.pack(">I", 1))
    u.uc.mem_write(0x2C9E58, struct.pack(">I", 50))
    u.stub(0x32AEE, "scan")
    assert u.install() == 0 and u.callee_saved_ok
    posts = [c for c in u.calls if c[0] == "scan"]
    assert posts == ([] if essentials else [("scan", 20)])
    assert u.read(0xCA55E, 2) == (fw.ram(0xCA55E, 2) if essentials else b"\x21\x32")
    return u


def test_shooting_preset_snap_halfword_boundaries():
    u = installed("koma11")
    u.uc.mem_write(snapdist.BYTE, b"\x00")
    for snap, inf, expected in (
        (410, 0, 1025), (0, 0, 0), (1, 6, 1), (4096, 0, 4096),
        (65532, 65530, 65535), (65533, 65530, 65533), (65535, 65530, 65535),
    ):
        u.uc.mem_write(CAL + 0x892, struct.pack(">HH", snap, inf))
        assert snap_routine(u) == (expected, expected)
        assert preset(u, 2) == expected


def test_shooting_preset_focus_modes():
    for name, essentials in (("koma11", False), ("koma11", True)):
        u = installed(name, essentials)
        for distance in (*EXPECT, 6, 255):
            u.uc.mem_write(snapdist.BYTE, bytes([distance]))
            want = 410 if essentials else EXPECT.get(distance, 410)
            assert snap_routine(u) == (want, want)
            for enabled, mode in product((0, 1, 255), (0, 1, 2, 3, 6)):
                u.uc.mem_write(fullpress.BYTE, bytes([enabled]))
                applies = enabled == 1 and mode in (0, 6) and not essentials
                assert fp_sensor(u, mode, rl=1) == (3, 3)
                assert fp_pending(u, mode, macro=1) == (2, 0)
                assert fp_pending(u, mode) == ((1, 1) if applies else (2, 0))
                assert fp_sensor(u, mode) == ((1, 1) if applies else (3, 3))
                if applies:
                    assert preset(u, mode) == want


def test_shooting_preset_exposure_restore():
    for name, essentials in (("koma11", False), ("koma11", True)):
        u = installed(name, essentials)
        # Unlike the default store, the two gain limits differ.
        u.uc.mem_write(CAL + 0x80, b"\x51")
        u.uc.mem_write(CAL + 0x47E, b"\x00\x0b")
        u.uc.mem_write(CAL + 0x49A, b"\x00\x09")
        before = u.read(CAL, 0x2000)
        seen = []

        def observe(uc, pc, size, data):
            seen.append(tuple(int.from_bytes(u.read(CAL + off, n), "big")
                              for off, n in ((0x80, 1), (0x47E, 2), (0x49A, 2))))

        u.stub(A.TARGET, "AE", 123)
        u.uc.hook_add(UC_HOOK_CODE, observe, begin=A.TARGET, end=A.TARGET)
        for iso, ss, flash, fixed in product((*range(6), 255), (*range(10), 255), (0, 1, 0xf0, 0xff), (0, 6)):
            u.uc.mem_write(A.SET_ISO, bytes([iso, ss]))
            u.uc.mem_write(0x23B071, bytes([fixed]))
            u.uc.mem_write(0x23B078, bytes([flash]))
            active = not (essentials or fixed or (flash & 15))
            gain = iso * 16 if active and 1 <= iso <= 4 else 0
            tv = 144 - ss * 16 if active and 1 <= ss <= 8 else 81
            seen.clear()
            assert u.run_site(A.SITE, A.SITE + 4) == 123
            assert seen == [(tv, gain or 11, gain or 9)]
            assert u.read(CAL, 0x2000) == before
        u.stub(0x46EF4, "count")
        u.stub(0x29232, "fmt")
        for v in (1, 0, 1, 255):
            u.uc.mem_write(longexp.SET_LE, bytes([v]))
            expected = (7200, 240) if v == 1 and not essentials else (5395, 180)
            u.run_site(0x470F4, 0x470F8)
            assert state(u) == expected
            u.run_site(0x80112, 0x80116, {UC_ARM_REG_R0: 180, UC_ARM_REG_R1: 10})
            assert u.calls == [("fmt", expected[1])]
