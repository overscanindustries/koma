"""widefs: full-capacity FAT32 for SDHC/SDXC cards.

The stock file system keeps card positions in bytes (u32), so it stops at 4 GiB. These edits keep them in sectors and
fix the mount, free-space and allocation limits behind that. Two features:

  widefs       resident. Helpers the patched FS calls (BL rows) + the FAT32 formatter, and a Check for every byte the
               init may change, so the installer verifies all of them before anything is written.
  widefs_init  transient (widefs_init.py). Applies the edits and mounts the card.

Edit groups:
  A1  position unit -> sectors (42 sites, incl. the internal-memory twin 0x1275f4)
  A2  mount gates (cluster-count gate, size gate, size literal)
  A3  FAT mirror window count / loop counter u8 -> u32; FSInfo write-back with the live hint
  A4  mount free count: trust FSInfo when sane, else full scan; refuse a FAT longer than 65,535 sectors
  A5  allocator wraps to cluster 2 once
  A6  free-space reporting: clamp at 0x56650, exact remaining shots, signed consumers
  A10 SD-spec FAT32 formatter for an SDHC card (replaces the stock format chain for that card only)

The rows are applied by widefs_init rather than as Koma DATA records: they must be live before the card is remounted,
and the installer applies its records after every init has run. The FAT32 root listing is the separate feature
rootlist.

The stock mount check 0xb3478 also refuses clusters smaller than 16 KB; that is unchanged, so a larger card needs
16 KB or 32 KB clusters.
"""
from __future__ import annotations

from .. import firmware as fw
from ..feature import Check, Feature

NAME = "widefs"
VERSION = "1.0"
SUMMARY = "full-capacity FAT32 on SDHC/SDXC cards (needs the Koma firmware's SDHC driver, else inert)"
OPTIONS: dict = {}

# Words of the Koma firmware's SDHC driver (in its code cave; stock 2.40 has none of this).
FLAG = 0x5753C          # u32: 0 stock path, 1 SD 2.0 standard capacity, 2 SDHC; |0x80 = card refused
REAL = FLAG + 8         # u32: card capacity in sectors
LIMIT = FLAG + 12       # u32: served capacity in sectors; the driver refuses I/O at or past it
FS_WIDE_OK = FLAG + 16  # u32: 0 = the driver refuses to mount or format an SDHC card. Set to 1 once the edits are live

# (address, before: hex or a byte count (fw.pinned), after, group, why)
DATA = [
    (0xB2014, "8999", "2101", "A1", "S1 b1ef4: [dffa0] += 1 sector (was += bps)"),
    (0xB215A, "899A", "2201", "A1", "S2 b2054: [dfff4] += 1"),
    (0xB22A2, "899A", "2201", "A1", "S3 b21ac: [dffa0] += 1"),
    (0xB240E, "025B", "46C0", "A1", "W7 b22f4: FAT mirror step pos += 3 sectors"),
    (0xB24C0, "8980", "2001", "A1", "I4 b24a4: FAT-dirty window index (LBA - fatStart)/3"),
    (0xB29B8, "6F81", "2101", "A1", "A1 b25a8 tail: partStart = startLBA (was *0x200)"),
    (0xB327A, "039B", "015B", "A1", "A5 b3078 (stock format): FAT fill pos += 32 sectors"),
    (0xB3760, "8992", "2201", "A1", "A2 b3478: FSInfo read pos = FSInfoSec + partStart"),
    (0xB38CA, "D023", "D123", "A1", "M1 (with the BL at 0xb38c6): bne -> mount error unless BytsPerSec == 512"),
    (0xB391C, 20, "1C281DC131791DC636B96A89024988B046C046C0", "A1", "A4 b3478 internal-memory check: dataStart (sectors) << 9 before the % clusterBytes test"),
    (0xB3AF2, "0240", "46C0", "A1", "W1 b3ad0: FAT window key = q*3 + fatStart"),
    (0xB3EF6, "6801", "2100", "A1", "B6a b3dc0: chain bound saturates (mov r1,#0)"),
    (0xB3EFC, "4341", "43C9", "A1", "B6b b3dc0: mvn r1,r1 -> 0xffffffff"),
    (0xB4074, "6801", "2100", "A1", "B7a b3f3c"),
    (0xB407A, "4341", "43C9", "A1", "B7b b3f3c"),
    (0xB4174, "680B", "2300", "A1", "B8a b40bc"),
    (0xB4176, "437B", "43DB", "A1", "B8b b40bc"),
    (0xB4786, "1889", "3371", "A1", "W3 (with the BL at 0xb4782): add r3,#0x71 after the helper"),
    (0xB47BA, "025B", "46C0", "A1", "W4 b4744: hit window = key..key+3"),
    (0xB47D4, "0240", "46C0", "A1", "W5 b4744: fold divisor 3"),
    (0xB47DE, "0240", "46C0", "A1", "W6 b4744: new key = idx*3 + fatStart"),
    (0xB4828, "0240", "46C0", "A1", "W2 b480c: window key"),
    (0xB4926, "8997", "2701", "A1", "A6 b4908 (stock format): backup VBR pos"),
    (0xB4A22, "8992", "2201", "A1", "A7 b4980 (stock format): FSInfo pos"),
    (0xB4A70, "8980", "2001", "A1", "A8 b4980 (stock format): FSInfo+1 pos"),
    (0xB4ACA, "8989", "2101", "A1", "A3 b4aa0: FSInfo refresh pos"),
    (0xB519C, "0949", "0109", "A1", "B1 b514c: (dfff4-e0004) sectors << 4 = entries"),
    (0xB5208, "0940", "0100", "A1", "B2 b514c: FAT32 root path"),
    (0xB5232, "0949", "0109", "A1", "B3 b514c: FAT12/16 root"),
    (0xB5A0A, "9A02", "2201", "A1", "B4 b58d4: dffb0 += 1 sector"),
    (0xB5B7C, "680A", "2200", "A1", "B9a b5a6c: chain bound saturates"),
    (0xB5B7E, "435A", "43D2", "A1", "B9b b5a6c"),
    (0xB5E7A, "1DC1", "1C01", "A1", "B5 b5dcc: SecPerClus load (1/3)"),
    (0xB5E7C, "31B9", "31A0", "A1", "B5 b5dcc (2/3)"),
    (0xB5E7E, "8889", "7B89", "A1", "B5 b5dcc: ldrb SecPerClus (3/3)"),
    (0xB5E86, "8980", "2001", "A1", "B5 b5dcc path 1: d2de4 + SPC - 1"),
    (0xB5E8E, "8980", "2001", "A1", "B5 b5dcc path 2: *p - 1"),
    (0xB7220, "8889", "1C11", "A1", "C1 b717c: r1 = SPC"),
    (0xB7224, "8980", "2001", "A1", "C1 b717c"),
    (0xB7230, "899B", "2301", "A1", "C2 b717c: dffa0 -= 1"),
    (0xB74C2, 14, "0A626F68188067681C1046C046C0", "A1", "C3 b7270 seek: dffa0 += r4>>9, dffcc += r4>>9 (needs M1)"),
    (0xCA16E, "8986", "2601", "A1", "I1 ca12c: FSInfo exception pos"),
    (0xCA2A2, "89A8", "2001", "A1", "I2 ca12c: FAT fold / 1"),
    (0xD2CA8, "89B8", "2001", "A1", "G1 d2c38: FAT32 Rsvd in sectors"),
    (0xD2CB2, "89B8", "2001", "A1", "G2 d2c38: FATSz32 in sectors"),
    (0xD2CBE, "89B8", "2001", "A1", "G3 d2c38: FAT12/16 Rsvd"),
    (0xD2CC8, "89B8", "2001", "A1", "G4 d2c38: FATSz16"),
    (0xD2CD2, "0140", "0900", "A1", "G5 d2c38: root dir sectors = RootEnt/16"),
    (0xD2DF8, "8980", "2001", "A1", "P1 d2de4: cluster -> sector (all 15 callers)"),
    (0xD3142, "F084FD9F", "1C0846C0", "A1", "P2 d311c: LBA = pos (all 4 callers)"),
    (0x127744, "89A0", "2001", "A1", "I3 1275f4 (internal memory): FAT fold / 1"),
    (0xB38A6, "DC01", "E001", "A2", "card size gate: always the literal limit (stock: FATSz when slot index >= 11)"),
    (0xB396E, "2800", "2000", "A2", "cluster-count gate off; the driver's mount guard keeps its own checks"),
    (0xB39B8, "7FFFFFFF", "FFFFFFFF", "A2", "size gate literal: TotSec < 2^32-1"),
    (0xB2330, "06050E2D", "1C0546C0", "A3", "b22f4 FAT32 window count r5 = FATSz/3 (no & 0xff)"),
    (0xB234E, "06050E2D", "1C0546C0", "A3", "b22f4 FAT12/16 window count (no & 0xff)"),
    (0xB2356, "1C6806050E2D", "1C6D46C046C0", "A3", "b22f4 round up: r5 += 1 (no & 0xff)"),
    (0xB2418, "1C6006040E24", "1C6446C046C0", "A3", "b22f4 loop counter r4 += 1 (no & 0xff)"),
    (0x4C3D2, "9803", "9802", "A6", "0x4c3b8: free*cluster signed test uses clamped out[2]"),
    (0x4C408, "9803", "9802", "A6", "0x4c3f0: same"),
    (0xE41DC, "9803", "9802", "A6", "0xe40bc movie time (mode 5): clamped out[2]"),
    (0xE421C, "9903", "9902", "A6", "0xe40bc movie time (mode 7): clamped out[2]"),
    (0xE41B0, "98039A05", "99039805", "A6", "0xe40bc stills: r1 = free-1, r0 = clusterBytes for shots_div"),
    (0xE41B8, "1C30F073FD63", "46C046C046C0", "A6", "0xe40bc stills: old mul/divide removed"),
    (0xE41D6, "F073FD55", "46C046C0", "A6", "0xe40bc stills (dir-overhead term): old divide removed"),
]
# (address, before, handler, group, why): 4 bytes become a Thumb BL to a resident handler
BL = [
    (0xB38C6, "89822A00", "h_bps", "A1", "M1: BytsPerSec == 512 test (Z set only for 512)"),
    (0xB4782, "9A003371", "h_b4744", "A1", "W3: FAT entry hit-test position fatStart + (off >> 9)"),
    (0xB4B80, "F01EF9A4", "fsinfo_hint", "A3", "b4aa0 FSInfo write-back: next-free = live hint 0x2dfdb4"),
    (0xB80BC, "F7F9FCA8", "mount_count", "A4", "b8090 mount: free count via trusted FSInfo or full scan"),
    (0xB4628, "F7FDFAA6", "alloc_wrap", "A5", "b45b8 free-cluster cache fill: b1b78 wraps to cluster 2 once"),
    (0x56666, "F061F88B", "vol_info", "A6", "0x56650 volume info: clamp free clusters / free bytes"),
    (0xE41B4, "43501C01", "shots_div", "A6", "0xe40bc stills: shots = (free-1) / (perShot / clusterBytes)"),
    (0xE41D2, "43411C30", "shots_div", "A6", "0xe40bc stills, dir-overhead term"),
    (0xB8442, "F7FAF8B1", "fmt_hook", "A10", "b83a4 format: SDHC card -> widefs formatter, else stock b25a8(2)"),
]
ROWS_SHA256 = "66d7ccab5e3eed891522221262393b56a478e5d57e0d71e85722f3d0ffec2316"

SRC = r"""
@ ======================================================================== widefs resident helpers
@ A1 M1: replaces 'ldrh r2,[r0,#0xc]; cmp r2,#0' at 0xb38c6 (r0 = drive+0xa0). Z=1 only for BytsPerSec == 512.
h_bps:
    ldrh r2, [r0, #0xc]
    subs r2, #0xff
    subs r2, #0xff
    cmp r2, #2
    bx lr

@ A1 W3: replaces 'ldr r2,[sp]; add r3,#0x71' at 0xb4782 (b4744). r1 = fatStart (sectors) + FAT byte offset >> 9.
h_b4744:
    ldr r2, [sp, #0]
    lsrs r2, r2, #9
    adds r1, r1, r2
    bx lr

@ A3: replaces bl 0xd2ecc(2, buf+0x1ec, &[0x2dfdfc]) in b4aa0 (FSInfo write-back). Writes the LIVE next-free hint
@ [0x2dfdb4] (clamped to 2..clusters+1) instead of the stale mount-time copy.
fsinfo_hint:
    push {r4, r5, lr}
    movs r4, r2                 @ &dfdfc (drive base + 0x120)
    movs r5, r2
    subs r5, #0x60              @ &dfd9c cluster count
    ldr r5, [r5, #0]
    adds r5, #1
    movs r3, r2
    subs r3, #0x48              @ &dfdb4 live hint
    ldr r3, [r3, #0]
    cmp r3, #2
    blo fh_2
    cmp r3, r5
    bls fh_ok
fh_2:
    movs r3, #2
fh_ok:
    str r3, [r4, #0]
    ldr r3, =0xd2ecd
    bl w_call
    pop {r4, r5}
    pop {r3}
    bx r3

@ A4: replaces bl 0xb1a10 in b8090 (mount). FAT32: refuse FATSz32 > 0xffff, then trust FSInfo when
@ 0 < free <= clusters and 2 <= hint <= clusters+1, else a full scan that never takes the stock shortcut.
@ FAT12/16 (SDSC cards, /IROM): the stock scan, unchanged.
mount_count:
    push {r4, r5, r6, r7, lr}
    ldr r4, =0x2e020c
    ldrb r4, [r4, #6]           @ selected drive
    movs r0, #0x94
    lsls r0, r0, #1             @ 0x128
    muls r4, r0, r4
    ldr r0, =0x2dfcdc
    adds r4, r4, r0             @ drive base
    movs r5, r4
    adds r5, #0xc0              @ +0 clusters (dfd9c), +8 FAT type (dfda4), +0x18 live hint (dfdb4)
    ldrh r0, [r5, #4]           @ cluster bytes (u16 0x2dfda0): 0 for 64 KiB clusters (65536 truncated)
    cmp r0, #0
    beq mc_big                  @ refuse the mount cleanly, before any write
    ldrb r0, [r5, #8]
    cmp r0, #2
    bne mc_scan
    movs r6, r4
    adds r6, #0xff
    adds r6, #0x0d              @ base+0x10c: +0 FATSz32 (dfde8), +0x10 FSInfo free, +0x14 FSInfo next-free
    ldr r0, [r6, #0]
    ldr r1, =0xffff
    cmp r0, r1
    bhi mc_big
    ldr r7, [r5, #0]            @ clusters
    ldr r0, [r6, #0x10]
    cmp r0, #0
    beq mc_full
    cmp r0, r7
    bhi mc_full
    ldr r0, [r6, #0x14]
    cmp r0, #2
    blo mc_full
    adds r1, r7, #1
    cmp r0, r1
    bhi mc_full
    ldr r3, =0xb3a7d            @ as b1a10 starts: drive-busy check, then the FAT window at fatStart (b1e2c(0))
    bl w_call
    cmp r0, #0
    bne mc_out
    movs r0, #0
    ldr r3, =0xb1e2d
    bl w_call
    cmp r0, #0
    bne mc_out
    ldr r3, =0xb4bad            @ stock FSInfo adoption: free, used, bad=0, live hint = max(2, hint), free bytes
    bl w_call
    b mc_out
mc_full:
    movs r0, #0
    mvns r0, r0
    str r0, [r6, #0x14]         @ hint := -1: the stock 'scan to the hint, then adopt' shortcut can never fire
    ldr r3, =0xb1a11
    bl w_call
    ldr r1, [r6, #0x14]         @ b1a10 leaves the first free cluster here on FAT32
    cmp r1, #2
    blo mc_h2
    adds r2, r7, #1
    cmp r1, r2
    bls mc_h
mc_h2:
    movs r1, #2
mc_h:
    str r1, [r5, #0x18]         @ live allocation hint
    b mc_out
mc_scan:
    ldr r3, =0xb1a11
    bl w_call
mc_out:
    pop {r4, r5, r6, r7}
    pop {r3}
    bx r3
mc_big:
    movs r0, #0x10              @ mount error: 64 KiB clusters, or FAT > 65535 sectors
    b mc_out
.ltorg

@ A5: replaces bl 0xb1b78(start) in b45b8 (free-cluster cache fill). Stock never wraps, so free clusters below the
@ hint read as 'full'. On 0x11 this rescans from cluster 2 up to the original start and SKIPS every cluster that is
@ already reserved but not yet linked in the FAT: the valid entries of the drive's free-cluster ring (count/head at
@ drive+0xe0/+0xe2) and the per-handle lists (count at handle+0x120, entries handle+0x128..+0x13c, both handles).
@ Without that check a wrapped scan can hand out a cached cluster twice (cross-link).
alloc_wrap:
    push {r4, r5, r6, r7, lr}
    movs r4, r0                 @ original start
    ldr r3, =0xb1b79
    bl w_call
    cmp r0, #0x11
    bne aw_out
    cmp r4, #2
    bls aw_out
    movs r5, #2                 @ wrapped scan position
aw_next:
    movs r0, r5
    ldr r3, =0xb1b79
    bl w_call
    cmp r0, #0
    bne aw_out                  @ 0x11 (nothing free / gave up) or an I/O error
    ldr r1, =0x2e020c
    ldrb r1, [r1, #7]
    movs r2, #0xb8
    lsls r2, r2, #1
    muls r1, r2, r1
    ldr r2, =0x2dff2c
    adds r7, r1, r2             @ current handle
    adds r7, #0x80
    ldr r6, [r7, #0x18]         @ found cluster (handle+0x98, as b45b8 reads it)
    cmp r6, r4
    bhs aw_full                 @ reached the original start: everything from there on was scanned already
    movs r0, r6
    bl aw_reserved
    cmp r0, #0
    beq aw_out                  @ r0 = 0: a genuinely free, unreserved cluster
    adds r5, r6, #1
    b aw_next
aw_full:
    movs r0, #0x11
aw_out:
    pop {r4, r5, r6, r7}
    pop {r3}
    bx r3

@ r0 = cluster -> r0 = 1 if it sits in the drive's free-cluster ring or in a handle's reserved list, else 0.
aw_reserved:
    push {r4, r5, r6, lr}
    ldr r1, =0x2e020c
    ldrb r1, [r1, #6]
    ldr r2, =0x1044
    muls r2, r1, r2
    ldr r3, =0x2e0a70           @ 0x2e022c + 0x844: ring entry 0 of drive 0
    adds r4, r2, r3             @ ring base for this drive
    movs r2, #0x94
    lsls r2, r2, #1
    muls r1, r2, r1
    ldr r2, =0x2dfdbc
    adds r1, r1, r2
    ldrh r5, [r1, #0]           @ valid count
    ldrh r6, [r1, #2]           @ head index
ar_ring:
    cmp r5, #0
    beq ar_handles
    lsls r2, r6, #2
    ldr r2, [r4, r2]
    cmp r2, r0
    beq ar_yes
    adds r6, #1
    lsls r6, r6, #24
    lsrs r6, r6, #24            @ 256-entry ring
    subs r5, #1
    b ar_ring
ar_handles:
    ldr r4, =0x2dff2c + 0x120
    movs r5, #2                 @ both file handles
ar_h:
    ldrh r1, [r4, #0]
    cmp r1, #0
    beq ar_hn
    movs r2, #8
ar_he:
    ldr r3, [r4, r2]            @ handle+0x128 .. +0x13c
    cmp r3, r0
    beq ar_yes
    adds r2, #4
    cmp r2, #0x1c
    bls ar_he
ar_hn:
    adds r4, #0xb8
    adds r4, #0xb8              @ next handle (+0x170)
    subs r5, #1
    bne ar_h
    movs r0, #0
    b ar_out
ar_yes:
    movs r0, #1
ar_out:
    pop {r4, r5, r6}
    pop {r3}
    bx r3
.ltorg

@ A6: replaces bl 0xb7780(drive, out) in 0x56650 (19 callers). out[2] := min(free, 0x7fffffff / clusterBytes),
@ out[4] (free bytes) := min(true free bytes, 0x7fffffff); out[3] stays the exact free count (remaining shots).
vol_info:
    push {r0, r4, lr}
    movs r4, r1
    ldr r3, =0xb7781
    bl w_call
    str r0, [sp, #0]
    ldr r0, [r4, #0x14]         @ cluster bytes (-1 on the no-volume path)
    adds r1, r0, #1
    beq vi_out
    cmp r0, #0
    beq vi_out
    ldr r1, =0x7fffffff
    ldr r3, =0x157c85           @ r0 = r1 / r0
    bl w_call
    ldr r1, [r4, #8]
    cmp r1, r0
    bls vi_1
    str r0, [r4, #8]
vi_1:
    ldr r1, [r4, #0xc]
    cmp r1, r0
    bls vi_out
    ldr r1, =0x7fffffff
    str r1, [r4, #0x10]
vi_out:
    pop {r0, r4}
    pop {r3}
    bx r3

@ A6: 0xe40bc stills. In: r0 = clusterBytes, r1 = free clusters (n), r6 = per-shot bytes (a cluster multiple).
@ Out: r0 = n / (r6 / clusterBytes), exact in 32 bits (stock: n * clusterBytes / r6 wraps above 4 GiB free).
shots_div:
    push {r1, lr}
    movs r1, r6
    ldr r3, =0x157c85
    bl w_call                   @ clusters per shot
    pop {r1}
    cmp r0, #0
    bne sd_1
    movs r0, #1
sd_1:
    ldr r3, =0x157c85
    bl w_call
    pop {r3}
    bx r3

@ A10: replaces bl 0xb25a8(2) in b83a4 (format), after b83a4 selected the drive and set the format flag.
@ Card drive with an SDHC card (firmware FLAG == 2): the widefs formatter, then b83a4's own success tail 0xb848e
@ (or its error tail 0xb844a with r0 = code). Everything else: the stock chain, untouched.
fmt_hook:
    ldr r1, =0x2e020c
    ldrb r1, [r1, #6]
    cmp r1, #1
    bne f_stock
    ldr r1, =FLAG
    ldr r1, [r1, #0]
    cmp r1, #2
    beq f_wide
f_stock:
    ldr r3, =0xb25a9
    bx r3
f_wide:
    push {r4, r5, r6, r7, lr}
    bl wide_format
    pop {r4, r5, r6, r7}
    pop {r3}
    cmp r0, #0
    bne f_err
    ldr r3, =0xb848f
    bx r3
f_err:
    ldr r3, =0xb844b
    bx r3

@ ------------------------------------------------------------------------ FAT32 formatter (mkfs layout)
@ P = BU = 8192 (<= 32 GiB) or 32768 (above), S = TS - P, F = (S/64 + 2 + 127) >> 7,
@ R = 32 + ((-(32 + 2F)) & (BU-1)), C = (S - R - 2F) / 64.
@ Writes: zero P .. P+R+2F+64 (reserved, both FATs, root cluster) and sectors 1..32; FAT heads; root label;
@ FSInfo (1, 7) + sector 2 (2, 8); boot sector (0, 6) at P; MBR last. Every write is b2560 op 1 (count in the
@ handle word +0x100, honoured while b83a4's format flag is set; LBA 0 is always 1 sector).
wide_format:
    push {r4, r5, r6, r7, lr}
    ldr r0, =REAL
    ldr r0, [r0, #0]            @ TS: real card sectors (driver's 'real'), never above the served limit
    ldr r1, =LIMIT
    ldr r1, [r1, #0]
    cmp r0, r1
    bls wf_ts
    movs r0, r1
wf_ts:
    ldr r1, =0x10000000
    cmp r0, r1
    bhi wf_refuse               @ > 128 GiB: over the FAT length limit
    ldr r7, =wf_v
    ldr r2, =8192               @ P = BU = 4 MiB up to 32 GiB (SDHC)
    ldr r1, =0x4000000
    cmp r0, r1
    bls wf_p
    lsls r2, r2, #2             @ 16 MiB above (SDXC sizes as FAT32)
wf_p:
    str r2, [r7, #28]           @ P (= boundary unit)
    cmp r0, r2
    bls wf_refuse
    subs r0, r0, r2
    str r0, [r7, #0]            @ S
    lsrs r1, r0, #6
    adds r1, #129
    lsrs r1, r1, #7
    str r1, [r7, #4]            @ F
    lsls r2, r1, #1
    adds r2, #32
    rsbs r2, r2, #0
    ldr r3, [r7, #28]
    subs r3, #1
    ands r2, r3
    adds r2, #32
    str r2, [r7, #8]            @ R
    subs r0, r0, r2
    lsls r3, r1, #1
    subs r0, r0, r3
    lsrs r0, r0, #6
    str r0, [r7, #12]           @ C
    ldr r1, =65525
    cmp r0, r1
    blo wf_refuse
    movs r0, #0
    str r0, [r7, #24]           @ sticky write error: after the first failure nothing more is written
    b wf_go
wf_refuse:
    movs r0, #0x10
    pop {r4, r5, r6, r7}
    pop {r3}
    bx r3
wf_go:
    ldr r0, =0x2e020c
    ldrb r0, [r0, #7]
    ldr r3, =0xd31cd            @ handle's 64 KiB transfer buffer
    bl w_call
    str r0, [r7, #16]           @ buf
    bl wf_clear32k
    @ ---- zero the reserved area, both FATs and the root cluster
    ldr r4, [r7, #28]
    ldr r5, [r7, #8]
    ldr r1, [r7, #4]
    lsls r1, r1, #1
    adds r5, r5, r1
    adds r5, r5, r4
    str r5, [r7, #20]           @ data start = cluster 2
    adds r5, #64
wf_z:
    subs r6, r5, r4
    cmp r6, #64
    bls wf_z1
    movs r6, #64
wf_z1:
    movs r0, r4
    movs r1, r6
    bl wf_wr
    adds r4, r4, r6
    cmp r4, r5
    blo wf_z
    movs r0, #1                 @ sectors 1..32: an old GPT header/entries must not survive next to our MBR
    movs r1, #32
    bl wf_wr
    @ ---- FAT heads (both copies): F8FFFF0F FFFFFF0F FFFFFF0F
    ldr r4, [r7, #16]
    ldr r0, =0x0ffffff8
    movs r1, r4
    bl st32
    ldr r0, =0x0fffffff
    adds r1, r4, #4
    bl st32
    ldr r0, =0x0fffffff
    movs r1, r4
    adds r1, #8
    bl st32
    ldr r0, [r7, #28]
    ldr r1, [r7, #8]
    adds r0, r0, r1
    movs r1, #1
    bl wf_wr
    ldr r0, [r7, #28]
    ldr r1, [r7, #8]
    adds r0, r0, r1
    ldr r1, [r7, #4]
    adds r0, r0, r1
    movs r1, #1
    bl wf_wr
    @ ---- root directory: volume label entry
    bl wf_clear512
    movs r0, r4
    bl wf_label
    movs r0, #8
    strb r0, [r4, #11]
    ldr r0, [r7, #20]
    movs r1, #1
    bl wf_wr
    @ ---- FSInfo at P+1 and P+7
    bl wf_clear512
    ldr r0, =0x41615252
    movs r1, r4
    bl st32
    ldr r0, =0x61417272
    movs r1, r4
    adds r1, #0xff
    adds r1, #0xe5              @ +484
    bl st32
    ldr r0, [r7, #12]
    subs r0, #1                 @ free = C - 1 (root uses cluster 2)
    adds r1, #4
    bl st32
    movs r0, #3                 @ next free
    adds r1, #4
    bl st32
    ldr r0, =0xaa550000
    adds r1, #16                @ +508: 00 00 55 AA
    bl st32
    ldr r0, [r7, #28]
    adds r0, #1
    movs r1, #1
    bl wf_wr
    ldr r0, [r7, #28]
    adds r0, #7
    movs r1, #1
    bl wf_wr
    @ ---- boot sector 2 (P+2, P+8): 55 AA only
    bl wf_clear512
    bl wf_sig
    ldr r0, [r7, #28]
    adds r0, #2
    movs r1, #1
    bl wf_wr
    ldr r0, [r7, #28]
    adds r0, #8
    movs r1, #1
    bl wf_wr
    @ ---- boot sector (P, P+6)
    ldr r1, =wf_bpb             @ 90-byte template
    movs r2, #0
wf_t:
    ldrb r0, [r1, r2]
    strb r0, [r4, r2]
    adds r2, #1
    cmp r2, #90
    blo wf_t
    ldr r0, [r7, #8]            @ R
    movs r1, r4
    adds r1, #14
    bl st16
    ldr r0, [r7, #28]
    movs r1, r4
    adds r1, #28
    bl st32
    ldr r0, [r7, #0]            @ S
    adds r1, #4
    bl st32
    ldr r0, [r7, #4]            @ F
    adds r1, #4
    bl st32
    ldr r0, =0x2358dc           @ volume id: tick counter
    ldr r0, [r0, #0]
    adds r1, #31                @ +67
    bl st32
    adds r0, r4, #7
    adds r0, #64                @ +71: label (adds rd,rn,#imm3 then #imm8)
    bl wf_label
    bl wf_sig
    ldr r0, [r7, #28]
    movs r1, #1
    bl wf_wr
    ldr r0, [r7, #28]
    adds r0, #6
    movs r1, #1
    bl wf_wr
    @ ---- MBR (last): one entry, type 0C, LBA-only CHS
    bl wf_clear512
    movs r1, r4
    adds r1, #0xff
    adds r1, #0xc0              @ +446 + 1 = CHS start
    ldr r0, =0x00feffff
    bl st32be3
    movs r0, #0x0c
    strb r0, [r1, #3]           @ +450 type
    adds r1, #4
    ldr r0, =0x00feffff
    bl st32be3                  @ +451 CHS end
    adds r1, #3                 @ +454
    ldr r0, [r7, #28]
    bl st32
    ldr r0, [r7, #0]
    adds r1, #4                 @ +458
    bl st32
    bl wf_sig
    movs r0, #0
    movs r1, #1
    bl wf_wr
    ldr r0, [r7, #24]           @ 0, or the first failing write's status
    pop {r4, r5, r6, r7}
    pop {r3}
    bx r3

@ write r1 sectors from the buffer to LBA r0 (b2560 op 1, rw 2); returns b2560's status
wf_wr:
    push {r4, r5, lr}
    sub sp, #4
    movs r4, r0
    ldr r2, =wf_v
    ldr r2, [r2, #24]
    cmp r2, #0
    bne wf_w_out
    ldr r2, =0x2e020c
    ldrb r2, [r2, #7]
    movs r3, #0xb8
    lsls r3, r3, #1             @ 0x170 per handle
    muls r2, r3, r2
    ldr r3, =0x2e002c           @ handle 0 + 0x100: op 1 sector count
    adds r2, r2, r3
    str r1, [r2, #0]
    ldr r2, =wf_v
    ldr r2, [r2, #16]
    str r2, [sp, #0]
    movs r3, r4
    movs r0, #1
    movs r1, #2
    movs r2, #0xa5
    ldr r5, =0xb2561
    bl w_call_r5
    ldr r5, =wf_v
    str r0, [r5, #24]
wf_w_out:
    add sp, #4
    pop {r4, r5}
    pop {r3}
    bx r3

wf_clear32k:
    movs r1, #1
    lsls r1, r1, #15
    b wf_clr
wf_clear512:
    movs r1, #1
    lsls r1, r1, #9
wf_clr:
    push {lr}
    ldr r2, =wf_v
    ldr r2, [r2, #16]
    movs r0, #0
    ldr r3, =0xd2e49            @ memset(value, length, dest)
    bl w_call
    pop {r3}
    bx r3

wf_sig:                         @ 55 AA at +510 of the buffer (r4)
    movs r0, #0x55
    movs r1, r4
    adds r1, #0xff
    adds r1, #0xff
    strb r0, [r1, #0]
    movs r0, #0xaa
    strb r0, [r1, #1]
    bx lr

wf_label:                       @ r0 = destination: the 11-byte card label b83a4 put at drive 1 base + 0xe
    ldr r1, =0x2dfe12
    movs r2, #0
wf_l:
    ldrb r3, [r1, r2]
    strb r3, [r0, r2]
    adds r2, #1
    cmp r2, #11
    blo wf_l
    bx lr

st32:                           @ little-endian u32 r0 at [r1] (byte stores; r1 kept)
    strb r0, [r1, #0]
    lsrs r2, r0, #8
    strb r2, [r1, #1]
    lsrs r2, r0, #16
    strb r2, [r1, #2]
    lsrs r2, r0, #24
    strb r2, [r1, #3]
    bx lr
st16:
    strb r0, [r1, #0]
    lsrs r2, r0, #8
    strb r2, [r1, #1]
    bx lr
st32be3:                        @ 3 bytes of r0 (bits 23..0) big-endian order at [r1]: CHS FE FF FF
    lsrs r2, r0, #16
    strb r2, [r1, #0]
    lsrs r2, r0, #8
    strb r2, [r1, #1]
    strb r0, [r1, #2]
    bx lr

w_call:
    bx r3
w_call_r5:
    bx r5
.ltorg
.p2align 2
wf_bpb:                         @ jmp, OEM, BPB fixed fields (variable ones patched), EBPB, 'FAT32   '
    .byte 0xeb, 0x58, 0x90
    .ascii "MSWIN4.1"
    .byte 0x00, 0x02, 0x40, 0x00, 0x00, 0x02, 0x00, 0x00, 0x00, 0x00, 0xf8, 0x00, 0x00
    .byte 0x3f, 0x00, 0xff, 0x00
    .byte 0, 0, 0, 0,  0, 0, 0, 0,  0, 0, 0, 0
    .byte 0x00, 0x00, 0x00, 0x00, 0x02, 0x00, 0x00, 0x00, 0x01, 0x00, 0x06, 0x00
    .byte 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    .byte 0x80, 0x00, 0x29
    .byte 0, 0, 0, 0
    .ascii "NO NAME    "
    .ascii "FAT32   "
.p2align 2
wf_v:
    .word 0, 0, 0, 0, 0, 0, 0, 0   @ S, F, R, C, buf, data start, sticky write error, P
"""


def rows():
    """(DATA rows, BL rows) with their before-bytes resolved from the 2.40 payload."""
    r = fw.pinned(DATA + BL, ROWS_SHA256)
    return r[:len(DATA)], r[len(DATA):]


def make(opts):
    src = SRC
    for name, addr in (("REAL", REAL), ("FLAG", FLAG), ("LIMIT", LIMIT)):
        src = src.replace(f"={name}", f"={addr:#x}")
    data, bl = rows()
    return Feature(name=NAME, version=VERSION, summary=SUMMARY, options=opts, source=src,
                   exports=sorted({r[2] for r in bl}),
                   checks=[Check(a, b, f"widefs {g}: {w}") for a, b, _, g, w in data] +
                          [Check(a, b, f"widefs {g} BL site: {w}") for a, b, _, g, w in bl])
