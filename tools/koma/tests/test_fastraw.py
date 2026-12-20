"""fastraw: the word-at-a-time 12-bit RAW packer against the stock byte loop, unit-emulated.

The module is linked and installed by its own installer on the real 2.40 payload (Unit); the installed RAM is then
copied into a bare Unicorn (no per-instruction Python hook), and the loop is run from 0xde818 to 0xde898 there and on
an untouched stock copy, with the same registers and source bytes. Compared: every destination byte (with guard
bytes around the output), r4 / r5 at exit (0xde6d8 reads neither afterwards, but the stock values are kept anyway),
and the callee-saved registers and sp.

Covered: the install writes exactly the two records; every row length 0..64 bytes and the real 3276-pixel row, with
row skips, both source alignments 0 / 2 and all four destination alignments (fast path only when both are
word-aligned); 0 rows; whole frames (3:2 3276 x 2188, 4:3 3276 x 2460 and the 0x9ab-row 0x19f0-byte mode, a few
seconds each); and fewer instructions than stock by at least 2.5x (a whole 3:2 frame: 68.1 M -> 23.4 M, 2.91x).
"""
from __future__ import annotations

import random

from _util import fw  # noqa: F401  (sets sys.path)
from koma.features import fastraw as F
from koma.linker import link
from koma.unitemu import Unit
from unicorn import UC_ARCH_ARM, UC_HOOK_BLOCK, UC_MODE_ARM, UC_MODE_BIG_ENDIAN, Uc
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R4, UC_ARM_REG_R5,
                               UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11, UC_ARM_REG_SP)

SRC, DST, STACK = 0x08000000, 0x0A000000, 0x007F8000
GUARD = 64
KEPT = {UC_ARM_REG_R9: 0x99, UC_ARM_REG_R10: 0x1010, UC_ARM_REG_R11: 0x1111, UC_ARM_REG_SP: STACK}
_IMAGES = {}


def images():
    """(stock RAM, installed RAM) of 0..0x800000 and the install's writes to camera RAM, built once."""
    if not _IMAGES:
        u = Unit(link([F.make({})]).module)
        assert u.install() == 0
        _IMAGES["installed"] = u.read(0, 0x800000)
        _IMAGES["outside"] = u.outside_writes()
        s = Uc(UC_ARCH_ARM, UC_MODE_ARM | UC_MODE_BIG_ENDIAN)
        s.mem_map(0, 0x800000)
        s.mem_write(fw.LOAD, fw.payload())
        _IMAGES["stock"] = bytes(s.mem_read(0, 0x800000))
    return _IMAGES["stock"], _IMAGES["installed"]


def run(ram, rows, r1, r2, so, do, data, count=False):
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM | UC_MODE_BIG_ENDIAN)
    uc.mem_map(0, 0x800000)
    uc.mem_write(0, ram)
    uc.mem_map(SRC, 0x1200000)
    uc.mem_map(DST, 0x1000000)
    uc.mem_write(SRC + so, data)
    outlen = rows * ((r1 + 3) // 4) * 3
    uc.mem_write(DST, b"\xa5" * (do + outlen + 2 * GUARD))
    for reg, v in {UC_ARM_REG_R0: rows, UC_ARM_REG_R1: r1, UC_ARM_REG_R2: r2, UC_ARM_REG_R4: SRC + so,
                   UC_ARM_REG_R5: DST + GUARD + do, **KEPT}.items():
        uc.reg_write(reg, v)
    n = [0]
    if count:
        uc.hook_add(UC_HOOK_BLOCK, lambda _uc, a, size, _: n.__setitem__(0, n[0] + size // 4))
    uc.emu_start(F.SITE, F.EXIT)
    out = bytes(uc.mem_read(DST, do + outlen + 2 * GUARD))
    regs = {r: uc.reg_read(r) for r in (UC_ARM_REG_R4, UC_ARM_REG_R5, *KEPT)}
    return out, regs, n[0]


def compare(rows, r1, r2, so, do, rng, count=False):
    data = rng.randbytes(rows * (r1 + r2) + 16)
    stock, installed = images()
    a = run(stock, rows, r1, r2, so, do, data, count)
    b = run(installed, rows, r1, r2, so, do, data, count)
    assert a[0] == b[0], f"output differs: rows={rows} r1={r1} r2={r2} src+{so} dst+{do}"
    assert a[1] == b[1], f"registers differ: {a[1]} vs {b[1]}"
    assert all(b[1][r] == v for r, v in KEPT.items())
    return a[2], b[2]


def test_install_writes_only_the_two_records():
    stock, installed = images()
    written = {a + i for a, n in _IMAGES["outside"] for i in range(n)}
    published = set(range(0x58190, 0x58198))            # Koma core: manifest publish word
    assert written - published == set(range(F.SITE, F.SITE + 8)), sorted(hex(a) for a in written - published)
    assert installed[F.SITE:F.SITE + 4] == F.LDR_PC
    assert installed[F.SITE + 8:F.EXIT + 8] == stock[F.SITE + 8:F.EXIT + 8]   # rest of the loop untouched


def test_every_row_length_alignment_and_skip():
    rng = random.Random(1234)
    for r1 in list(range(0, 65)) + [6552]:
        for r2 in (0, 2, 4, 6, 88):
            for so in (0, 2):
                for do in (0, 1, 2, 3):
                    compare(2 if r1 > 1000 else 3, r1, r2, so, do, rng)


def test_zero_rows():
    compare(0, 6552, 88, 0, 0, random.Random(7))


def test_speed():
    stock_n, fast_n = compare(2188, 6552, 88, 0, 0, random.Random(42), count=True)
    assert stock_n / fast_n >= 2.5, (stock_n, fast_n)


def test_whole_frames():
    rng = random.Random(99)
    for rows, r1, r2 in ((2188, 6552, 88), (2460, 6552, 88), (0x9AB, 0x19F0, 0)):
        compare(rows, r1, r2, 0, 0, rng)
