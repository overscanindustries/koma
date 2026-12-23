"""rootlist: the stock 2.40 reader 0xb7954 runs in unit emulation around the patched sites, with a FAT32 and a FAT16
drive struct, before (stock RAM) and after the install. The FAT32 root assertions fail on stock RAM (the bug)."""
from __future__ import annotations

import struct

from _util import fw
from koma.features import rootlist as RL
from koma.linker import link, phase_a_lines
from koma.unitemu import STACK, Unit
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_CPSR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                               UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5)

_R = link([RL.make({})])
DRV_TABLE, DRV_SIZE = 0x2DFCDC, 0x128
HND_TABLE, HND_SIZE = 0x2DFF2C, 0x170
SEL = 0x2E020C                          # +6 selected drive, +7 selected handle (0x2e0212 / 0x2e0213)
DRIVE, HANDLE = 1, 0                    # the card is drive 1
ROOTENT, CBYTES, FAT_TYPE = 0xB2, 0xC4, 0xC8         # drive struct: u16, u16, u8 (2 = FAT32)
H_SECTOR, H_COUNT = 0x84, 0xA0                      # handle: the root stream's sector and count
DBASE = DRV_TABLE + DRIVE * DRV_SIZE
NULL_EXIT, CONTINUE = 0xB799A, 0xB79B6  # end test: return NULL / go on reading
BOUND_AT = 0xB79E6                      # str r2,[sp,#8]: r2 = the entries bound


def _unit(installed=True):
    u = Unit(_R.module)
    if installed:
        assert u.install() == 0 and u.callee_saved_ok
    return u


def _drive(u, *, fat_type, rootent, cbytes, dffcc, depth=0):
    u.uc.mem_write(SEL + 6, bytes([DRIVE, HANDLE]))
    u.uc.mem_write(DBASE + ROOTENT, struct.pack(">H", rootent))
    u.uc.mem_write(DBASE + CBYTES, struct.pack(">H", cbytes))
    u.uc.mem_write(DBASE + FAT_TYPE, bytes([fat_type]))
    h = HND_TABLE + HANDLE * HND_SIZE
    u.uc.mem_write(h + 0xA, bytes([depth]))
    u.uc.mem_write(h + H_COUNT, struct.pack(">I", dffcc))


def _run_until(u, start, stops, regs):
    hit = []

    def code(uc, a, size, _):
        if a in stops:
            hit.append(a)
            uc.emu_stop()
    hh = u.uc.hook_add(UC_HOOK_CODE, code)
    try:
        u.thumb(start, regs, stop=0x7FFFFF0, count=200)
    finally:
        u.uc.hook_del(hh)
    return hit[0] if hit else None


def end_test(u, **drv):
    """0xb796c..: depth test, then the root end test. Returns (exit address, r3, r1, r0 at exit)."""
    _drive(u, **drv)
    at = _run_until(u, 0xB796C, {NULL_EXIT, CONTINUE}, {UC_ARM_REG_R0: 0x55, UC_ARM_REG_R3: 0x33})
    return at, u.uc.reg_read(UC_ARM_REG_R3), u.uc.reg_read(UC_ARM_REG_R1), u.uc.reg_read(UC_ARM_REG_R0)


def bound(u, **drv):
    """0xb79be..0xb79e6 (after bl 0xb5bc0 on the depth-0 path). Returns r2 (the bound stored at [sp+8]) and r3."""
    _drive(u, **drv)
    at = _run_until(u, 0xB79BE, {BOUND_AT}, {UC_ARM_REG_R4: SEL, UC_ARM_REG_R1: 0x1111})
    assert at == BOUND_AT
    return u.uc.reg_read(UC_ARM_REG_R2), u.uc.reg_read(UC_ARM_REG_R3), u.uc.reg_read(UC_ARM_REG_R1)


FAT32 = dict(fat_type=2, rootent=0, cbytes=0x8000)          # widefs / diskutil 64 GB card: 32 KiB clusters
FAT16 = dict(fat_type=1, rootent=512, cbytes=0x8000)        # 2 GB SDSC card


SITES = {site: bytes.fromhex(before) for site, before, _, _ in RL.SITES}


def _sym(u, name):
    return u.res_base + _R.symbols["kf_rootlist__" + name] - _R.symbols["koma_res"]


def test_records():
    f = RL.make({})
    assert {r.site: r.before for r in f.redirects} == SITES and len(SITES) == 4
    for site, before in SITES.items():
        assert fw.ram(site, 4) == before
    for c in f.checks:
        assert fw.ram(c.addr, len(c.before)) == c.before
    assert not f.patches and not f.hooks and not f.rows and f.init is None


def test_sites_not_in_phase_a():
    lines = phase_a_lines()
    for site in SITES:
        assert not [x for x in lines if x <= site < x + 32 or x <= site + 3 < x + 32], hex(site)


def test_install_writes_only_the_sites():
    u = _unit()
    out = {a & ~3 for a, _ in u.outside_writes() if not 0x58190 <= a < 0x58198}
    assert out <= {a & ~3 for s in SITES for a in range(s, s + 4)}, [hex(a) for a in out]
    assert all(u.read(s, 4) != b for s, b in SITES.items())


def test_bug_on_stock_fat32_root_reads_nothing():
    """Documents the bug: stock RAM returns NULL at once for a FAT32 root (RootEntCnt 0), bound 0."""
    u = _unit(installed=False)
    assert end_test(u, dffcc=1, **FAT32)[0] == NULL_EXIT
    assert bound(u, dffcc=1, **FAT32)[0] == 0


def test_fat32_root_is_read_after_fix():
    u = _unit()
    at, _, _, r0 = end_test(u, dffcc=1, **FAT32)
    assert at == CONTINUE and r0 == 0
    assert bound(u, dffcc=1, **FAT32)[0] == (-64) & 0xFFFFFFFF     # 64 sectors in the cluster
    assert bound(u, dffcc=1, fat_type=2, rootent=0, cbytes=0x4000)[0] == (-32) & 0xFFFFFFFF
    assert end_test(u, dffcc=64, **FAT32)[0] == CONTINUE           # the last sector is read too
    assert end_test(u, dffcc=65, **FAT32)[0] == NULL_EXIT


def test_fat16_unchanged():
    for installed in (False, True):
        u = _unit(installed)
        assert end_test(u, dffcc=1, **FAT16)[0] == CONTINUE
        assert end_test(u, dffcc=32, **FAT16)[0] == NULL_EXIT          # 512 <= 32*16: the stock end
        assert bound(u, dffcc=1, **FAT16)[0] == 512
        assert bound(u, dffcc=1, fat_type=0, rootent=224, cbytes=0x2000)[0] == 224   # FAT12 (/IROM style)


def test_subdirectory_path_never_reaches_the_sites():
    u = _unit()
    _drive(u, dffcc=1, depth=1, **FAT32)
    at = _run_until(u, 0xB796C, {0xB799E, 0xB7992}, {UC_ARM_REG_R0: 0})
    assert at == 0xB799E


def test_loop_ends_with_the_cluster_and_marks_only_the_selected_handle():
    u = _unit()
    u.uc.mem_write(SEL + 7, b"\x01")
    count = HND_TABLE + HND_SIZE + H_COUNT
    for limit, sector, index, stop in ((224, 14, 223, False), (224, 14, 224, True), (-64, 63, 16, False),
                                       (-64, 64, 15, False), (-64, 64, 16, True), (-1, 1, 16, True)):
        u.uc.mem_write(STACK + 8, struct.pack(">i", limit))
        u.uc.mem_write(count, struct.pack(">I", sector))
        u.thumb(_sym(u, "root_end"), {UC_ARM_REG_R1: HND_TABLE, UC_ARM_REG_R5: index})
        assert bool(u.uc.reg_read(UC_ARM_REG_CPSR) & (1 << 29)) == stop
        assert int.from_bytes(u.read(count, 4), "big") == sector + int(stop and limit < 0)


def test_step_advances_the_root_stream_in_the_units_in_use():
    """Bytes on the stock file system, sectors once widefs is live; every other caller gets the stock stepper."""
    h = HND_TABLE
    for wide, step in ((False, 512), (True, 1)):
        u = _unit()
        assert u.read(RL.STEP_SITE, 2) != struct.pack(">H", RL.STEP_WIDE)
        if wide:
            u.uc.mem_write(RL.STEP_SITE, struct.pack(">H", RL.STEP_WIDE))
        u.uc.mem_write(h + H_SECTOR, struct.pack(">I", 0x7F7A00))
        u.uc.mem_write(h + H_COUNT, struct.pack(">I", 3))
        u.uc.mem_write(STACK + 32, struct.pack(">I", 0xB7AE7))
        r0 = u.thumb(_sym(u, "root_step"), {UC_ARM_REG_R4: h + H_SECTOR, UC_ARM_REG_R0: 0x55})
        assert r0 == 0
        assert struct.unpack(">I", u.read(h + H_SECTOR, 4))[0] == 0x7F7A00 + step
        assert struct.unpack(">I", u.read(h + H_COUNT, 4))[0] == 4
        u.uc.mem_write(STACK + 32, struct.pack(">I", 0xB7001))
        assert _run_until(u, _sym(u, "root_step"), {0xB21AC}, {UC_ARM_REG_R4: h + H_SECTOR}) == 0xB21AC
        assert struct.unpack(">I", u.read(h + H_COUNT, 4))[0] == 4
