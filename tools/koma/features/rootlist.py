"""rootlist: list the root of a FAT32 card (without it, USB `-NLST /EXT0` on a FAT32 card hangs).

The directory reader 0xb7954 (readdir 0x5644c, used by `-NLST` 0xcc970) treats a depth-0 (root) handle as the FAT12/16
fixed root region bounded by the BPB's RootEntCnt. On FAT32 that count is 0, so the first call returns NULL, `-NLST`
answers 150 with zero data, and the USB state machine waits in state 6 for a "data sent" event that never comes.
Subdirectories take another path and work. Four exclusive redirects:

  0xb7992  root_bound     end test at entry: FAT32 uses the entries of one cluster ([drive+0xc4] >> 5), and compares the
                          current sector's start, not its end, so the cluster's last sector is read too
  0xb79ca  root_bound_r0  bound kept at [sp,#8] for the entry loop: FAT32 stores minus the cluster's sector count, a
                          tag root_end recognises
  0xb59f4  root_step      0xb58d4(1) called from the reader: advance the root stream's own sector (handle +0x84) and
                          count (+0xa0). The stock stepper 0xb21ac advances the path-lookup cursor (+0x74) instead,
                          which no root handle ever sets, so the second sector would come from LBA 1. Every other
                          caller of 0xb58d4 still reaches 0xb21ac.
  0xb7ad6  root_end       loop end test: at each 16-entry boundary of a FAT32 root, stop on the cluster's last sector
                          and mark the handle, so the next readdir call returns NULL

FAT12/16 roots (/IROM, small cards) take the stock values. The listing covers the first root cluster (1,024 slots at
32 KiB, long-name slots included). An empty root still hangs `-NLST`: zero records send no data.

Positions are sectors once widefs_init has converted the file system, bytes otherwise. root_step reads the instruction
widefs replaces in 0xb58d4's own FAT12/16 step to know which.
"""
from __future__ import annotations

from .. import firmware as fw
from ..feature import Check, Feature, Redirect

NAME = "rootlist"
VERSION = "2.0"
SUMMARY = "FAT32 card root lists over USB (-NLST /EXT0): the root reader is bounded by its cluster, not RootEntCnt 0"
OPTIONS: dict = {}

STEP_SITE, STEP_WIDE = 0xB5A0A, 0x2201      # 0xb58d4 `ldr r2,[sp,#8]` (bytes per sector); widefs: `movs r2,#1`
SITES = [
    (0xB7992, "32a08a52", "root_bound", "root end test: RootEntCnt -> FAT-type-aware bound"),
    (0xB79CA, "30a08a42", "root_bound_r0", "root loop bound [sp,#8]: RootEntCnt -> FAT-type-aware bound"),
    (0xB59F4, "f7fcfbda", "root_step", "FAT32 root: step the reader's own stream"),
    (0xB7AD6, "9a024295", "root_end", "stop at the end of the first root cluster"),
]
# (address, byte count or short hex, why): bytes around the sites that the handlers rely on
CHECKS = [
    (0xB58D4, "b5f0b084", "0xb58d4 saves the caller's lr at sp+32"),
    (0xB7AE2, "f7fdfef7", "the reader calls 0xb58d4 from here (return address 0xb7ae6)"),
    (0xB796C, 38, "0xb7954: r4 = 0x2e020c, r7 = 0x2dff2c, depth test, r1 = sector count * 16, r2 = drive base"),
    (0xB7996, 52, "0xb7954: cmp r1,r2 after the end test, depth > 0 path, r0 = drive base"),
    (0xB79CE, 32, "0xb7954: str r2,[sp,#8]; r0 overwritten at 0xb79e8"),
    (0xB7ABE, 20, "0xb7954 loop: r1 = handle table, r5 = entry index"),
    (0xB7BB0, 12, "0xb7954 literals 0x2e020c, 0x2dff2c, 0x2dfcdc"),
]
CHECKS_SHA256 = "96fac382f292e5f35cf558a84c2c7a173a3d2957d5d30ffbbe79874701add772"

SRC = f"""
@ At 0xb59f4 0xb58d4 has pushed r4-r7,lr and 16 bytes: sp+32 = its return address. r4 = handle + 0x84.
root_step:
    ldr r1, [sp, #32]
    ldr r2, =0xb7ae7
    cmp r1, r2
    beq 1f
    ldr r3, =0xb21ad
    bx r3
1:  movs r1, #1
    ldr r2, =0x{STEP_SITE:x}
    ldrh r2, [r2]
    ldr r3, =0x{STEP_WIDE:x}
    cmp r2, r3
    beq 2f
    lsls r1, r1, #9                 @ positions are bytes
2:  ldr r2, [r4, #0]
    adds r2, r2, r1
    str r2, [r4, #0]
    ldr r1, [r4, #0x1c]
    adds r1, #1
    str r1, [r4, #0x1c]
    movs r0, #0
    bx lr
.ltorg

@ r2 = drive base, r1 = sector count * 16 -> r2 = bound; FAT32 also moves r1 back one sector. r3 is dead here; the
@ stock cmp follows.
root_bound:
    adds r2, #0xb0
    ldrb r3, [r2, #0x18]            @ FAT type
    cmp r3, #2
    bne fixed_bound
    subs r1, #16
    ldrh r2, [r2, #0x14]            @ cluster bytes
    lsrs r2, r2, #5
    bx lr
fixed_bound:
    ldrh r2, [r2, #2]               @ RootEntCnt
    bx lr

@ r0 = drive base -> r2 = bound, FAT32: -(sectors per cluster).
root_bound_r0:
    movs r2, r0
    adds r2, #0xb0
    ldrb r3, [r2, #0x18]
    cmp r3, #2
    bne fixed_bound
    ldrh r2, [r2, #0x14]
    lsrs r2, r2, #9
    negs r2, r2
    bx lr

@ r5 = entry index within this call, r1 = handle table -> C = 1 to stop. The index restarts at 0 on a resumed readdir,
@ so FAT32 uses the handle's sector count at each 16-entry boundary (skipped slots included). The count is pushed past
@ the cluster on stop: root_bound then ends the next call.
root_end:
    ldr r3, [sp, #8]
    cmp r3, #0
    bmi 1f
    cmp r5, r3
    bx lr
1:  lsls r2, r5, #28
    bne 2f
    ldr r2, =0x2e0213
    ldrb r2, [r2]                   @ handle index, 0x170 bytes each
    movs r0, #0xff
    adds r0, #0x71
    muls r2, r0
    adds r2, r2, r1
    adds r2, #0xa0
    ldr r1, [r2]
    negs r3, r3
    cmp r1, r3
    blo 3f
    adds r1, #1
    str r1, [r2]
    cmp r1, r1
    bx lr
2:  movs r1, #0
    cmp r1, #1
3:  bx lr
.ltorg
"""


def make(opts):
    return Feature(
        name=NAME, version=VERSION, summary=SUMMARY, options=opts, source=SRC,
        redirects=[Redirect(a, bytes.fromhex(b), h, w) for a, b, h, w in SITES],
        checks=[Check(a, b, w) for a, b, w in fw.pinned(CHECKS, CHECKS_SHA256)])
