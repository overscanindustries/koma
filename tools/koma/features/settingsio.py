"""Snapshot settings import and boot export.

Read PARAM.DAT once into a temporary pool allocation, verify the entire image,
then consume it before copying any bytes. Preserve body-specific fields. Report
status through KSIO and PARAM.OK/BAD. Failed consumption defers the import.
Stock power-off persists RAM. No flash calls.
"""
from __future__ import annotations

from .. import firmware as fw
from ..feature import Check, Feature, Settings

NAME = "settingsio"
SUMMARY = "boot import of /ATA1/PARAM.DAT (validated, one-shot) + export of /ATA1/PARAM.CUR every boot"
OPTIONS = {}
VERSION = "1.4"

BASE, SIZE = 0x1B000, 0x1000
CK_OFF = 0xFFC
CHUNK = 64                      # staged in 64-byte reads from a single open
BUF = 28                        # sp+24 tag-mismatch flag, sp+28 snapshot pointer
FRAME = BUF + 8
KOMA_OFF, KOMA_VER_OFF, KOMA_VERSION = 0x8B0, 0x8B4, 1        # linker.SET_MAGIC / SET_VERSION_ADDR / SET_VERSION
NOKOMA_LIMIT = 0x800            # file without a KOMA header: copy only the stock area 0x000..0x7ff
KSIO = 0x1B8D0                  # sub-header: +0 'KSIO', +4 version, +5..+11 firmware tag, +12 last-import status
KSIO_END = 0x1B900              # 0x1b8d0..0x1b8ff: per-body area, never imported (bwrecipes store starts at 0x1b900).
                                # settingsio owns 0x1b8d0..0x1b8df; clockkeep owns 0x1b8e0..0x1b8e3; the rest is reserve
KSIO_VERSION = 1
TAG_SRC, TAG_LEN = 0x112578, 7  # MakerNote version format: 'Rev%4.4x' stock, 'Rev024M' on the flash-1 image
ST_NONE, ST_OK, ST_BAD, ST_OK_TAG = 0, 1, 2, 3
STATUS = {ST_NONE: "NONE", ST_OK: "OK", ST_BAD: "BAD", ST_OK_TAG: "OK, tag differed"}   # KSIO byte 0x8dc values
SAVE_BYTE = 0x1B8BD             # settingsio-menu SAVE SETTINGS row (per-boot action state: never imported)

PATH_DAT, PATH_CUR, PATH_OK, PATH_BAD = "/ATA1/PARAM.DAT", "/ATA1/PARAM.CUR", "/ATA1/PARAM.OK", "/ATA1/PARAM.BAD"
DONE, OK_TEXT = b"DONE", b"OK\r\n"
REASONS = {1: b"BAD MAGIC\r\n", 2: b"BAD CHECKSUM\r\n", 3: b"BAD KOMA VERSION\r\n", 4: b"BAD CONSUME\r\n",
           6: b"BAD READ\r\n", 7: b"BAD SIZE\r\n", 8: b"NO MEMORY\r\n", 9: b"BAD RECIPE VERSION\r\n"}
# no status 5: a tag mismatch imports with status 3
KSIO_OFF, TAG_OFF = KSIO - BASE, KSIO - BASE + 5             # 0x8d0 'KSIO', 0x8d5..0x8db firmware tag (in a file)
SET_BASE = 0x1B8B0                                             # linker.SET_MAGIC: the clamp table's offsets are from here

# Firmware file API. open/read/close come from the loader service table (+0x14/+0x18/+0x1c); create/write/close are
# called by absolute address exactly as the hardware-proven telemetry feature does.
CREATE, WRITE, CLOSE = 0x55CF4, 0x560EC, 0x55F0C
# File remove (delete): r0 = path -> 0 / -1. STATIC only: 18 callers incl. the CONFIG rotation 0x653c0
# (`mov r0, sp; bl 0x55d80` at 0x6541e) and the GR match of the GX8/R2 PARAM.DAT helpers' remove
# Never run on hardware by Koma, so it is only a cleanup after the
# proven DONE marker.
REMOVE = 0x55D80

# exclude_on_merge of tools/komaset/settings-map.json, as (offset, size); the import keeps the
# running body's bytes there. tests/test_settingsio.py checks this table against the map file.
MAP_EXCLUDE = [(0x000, 4), (0x010, 14), (0x028, 8), (0x038, 1), (0x056, 1), (0x057, 1), (0x05E, 1), (0x063, 1),
               (0x064, 1), (0x06B, 1), (0x06F, 1), (0x070, 4), (0x074, 4), (0x07F, 1), (0x080, 26), (0x09E, 2),
               (0x0A2, 2), (0x0CE, 1), (0x0D0, 4), (0x0DA, 1), (0x0F4, 8), (0x14E, 4), (0x16C, 8), (0x18F, 1),
               (0x190, 1), (0x1A1, 1), (0x1A2, 1), (0x1A3, 1), (0x2F8, 48), (0x328, 16), (0x8B0, 5), (0x900, 16),
               (0xFFC, 4)]
# This feature's per-body additions: the KSIO sub-header (firmware tag and
# import status describe this body) and the SAVE TO CARD action byte.
SIO_EXCLUDE = [(SAVE_BYTE - BASE, 1), (KSIO - BASE, KSIO_END - KSIO)]
EXCLUDE_RANGES = sorted(MAP_EXCLUDE + SIO_EXCLUDE + [(0x8CA, 2)])  # one-shot SAVE / RESET


def exclude_mask(ranges=EXCLUDE_RANGES) -> bytes:
    """Host-side 4096-bit mask (bit o set = keep the running byte at offset o); tests and merge() use it."""
    m = bytearray(SIZE // 8)
    for off, n in ranges:
        for o in range(off, off + n):
            m[o >> 3] |= 1 << (o & 7)
    return bytes(m)


def be32(b: bytes) -> int:
    return int.from_bytes(b, "big")


def checksum(block: bytes) -> int:
    """Stock block checksum (0x3d9b8 / 0x4949c): u32 sum of big-endian u16 halves over 0x000..0xffb."""
    return sum(be32(block[i:i + 2]) for i in range(0, CK_OFF, 2)) & 0xFFFFFFFF


def with_checksum(block: bytes) -> bytes:
    b = bytearray(block)
    b[CK_OFF:] = checksum(b).to_bytes(4, "big")
    return bytes(b)


def merge(running: bytes, file: bytes) -> bytes:
    """Host model of the import copy (what the camera leaves in 0x1b000..0x1bfff after a valid import)."""
    out = bytearray(running)
    limit = CK_OFF if file[KOMA_OFF:KOMA_OFF + 4] == b"KOMA" else NOKOMA_LIMIT
    mask = exclude_mask()
    for o in range(limit):
        if not mask[o >> 3] >> (o & 7) & 1:
            out[o] = file[o]
    src = file[TAG_OFF:TAG_OFF + TAG_LEN]
    if (limit == CK_OFF and file[KSIO_OFF:KSIO_OFF + 4] == b"KSIO"
            and file[0x900:0x904] == b"RCP6" and src[:3].isdigit() and src[3:] == b"K1.0"):
        from . import bwrecipes as B, mysettings
        slots = mysettings.SLOTS - BASE
        out[slots:slots + 8] = bytes(8)
        if out[B.ACT - BASE] == 21:
            out[B.ACT - BASE], out[0x30] = 0, 1
    return bytes(out)


def clamp_rows(block: bytes, rows) -> bytes:
    """Host model of the post-import row repair: rows = linker row dicts (byte, options, default)."""
    b = bytearray(block)
    for r in rows:
        o = r["byte"] - BASE
        if b[o] >= len(r["options"]):
            b[o] = r["default"]
    return bytes(b)


def row_table(rows) -> bytes:
    """Link-time clamp table: (offset from 0x1b8b0, option count, default) per row, then 0xff."""
    out = bytearray()
    for r in sorted(rows, key=lambda r: r["byte"]):
        off, n = r["byte"] - SET_BASE, len(r["options"])
        assert 0 <= off < 0xFF and 0 < n < 256 and 0 <= r["default"] < n, r
        out += bytes([off, n, r["default"]])
    return bytes(out) + b"\xff"


def verdict(file: bytes, version: int = KOMA_VERSION, tag: bytes | None = None, *, recipes=False):
    """Host model of the envelope check: 'ignore' | 'ok' | 'ok:tag' | 'bad:<reason>'. tag = the running body's 7-byte
    firmware tag (0x112578); None skips the tag compare. 'ok:tag' = imported, KSIO status 3 (tag differed)."""
    if file[:4] == DONE:
        return "ignore"
    if len(file) != SIZE:
        return "bad:BAD SIZE"
    if file[:4] != b"MG1H":
        return "bad:" + REASONS[1].decode().strip()
    if checksum(file) != be32(file[CK_OFF:]):
        return "bad:" + REASONS[2].decode().strip()
    if file[KOMA_OFF:KOMA_OFF + 4] == b"KOMA" and file[KOMA_VER_OFF] != version:
        return "bad:" + REASONS[3].decode().strip()
    if recipes and file[KOMA_OFF:KOMA_OFF + 4] == b"KOMA":
        from . import bwrecipes as B
        off = B.ST - BASE
        if file[off:off + 5] != B.MAGIC + bytes([B.STORE_VER]) or file[off + 7] != B.N:
            return "bad:" + REASONS[9].decode().strip()
        src = file[TAG_OFF:TAG_OFF + TAG_LEN]
        known = src[:3].isdigit() and src[3:] in (b"K1.0", b"K1.1")
        if file[KSIO_OFF:KSIO_OFF + 4] != b"KSIO" or (tag is not None and src != tag and not known):
            return "bad:" + REASONS[9].decode().strip()
    if tag is not None and file[KSIO_OFF:KSIO_OFF + 4] == b"KSIO" and file[TAG_OFF:TAG_OFF + TAG_LEN] != tag:
        return "ok:tag"
    return "ok"


def _asc(b: bytes) -> str:
    return ", ".join(f"0x{x:02x}" for x in b)


def range_table(ranges=EXCLUDE_RANGES) -> bytes:
    """Sorted, merged (start, end) u16 BE pairs + a 0xffff sentinel: the import's keep-the-running-byte list."""
    merged = []
    for off, n in sorted(ranges):
        if merged and off <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], off + n)
        else:
            merged.append([off, off + n])
    return b"".join(a.to_bytes(2, "big") + e.to_bytes(2, "big") for a, e in merged) + b"\xff\xff\xff\xff"


def source(rows=()) -> str:
    """rows: the build's Koma rows (linker dicts), passed at link time through late_source; the clamp table."""
    reasons = "\n".join(f"r_{k}: .byte {_asc(v)}\n.p2align 2" for k, v in REASONS.items())
    sel = "\n".join(f"""    cmp r4, #{k}
    bne 1f
    ldr r1, =r_{k}
    movs r2, #{len(v)}
    b bad_put
1:""" for k, v in REASONS.items())
    kch, cch = KOMA_OFF & ~(CHUNK - 1), CK_OFF & ~(CHUNK - 1)
    sch = KSIO_OFF & ~(CHUNK - 1)
    assert len({kch, cch, sch}) == 3 and TAG_OFF + TAG_LEN <= sch + CHUNK
    rowtab = row_table(rows)
    recipe_check = sync = layout_check = ""
    if any(r.get("feature") == "bwrecipes" for r in rows):
        from . import bwrecipes as B, mysettings
        # The file's recipe header is excluded from the merge. Never interpret
        # another schema's records using this camera's header and slot IDs.
        recipe_check = f"""
    movs r4, #9
    ldr r0, [sp, #BUF]
    ldr r1, ={B.ST - BASE}
    adds r0, r0, r1
    ldr r1, [r0]
    ldr r3, =0x{be32(B.MAGIC):08x}
    cmp r1, r3
    bne bad
    ldrb r1, [r0, #4]
    cmp r1, #{B.STORE_VER}
    bne bad
    ldrb r1, [r0, #7]
    cmp r1, #{B.N}
    bne bad
    ldr r0, [sp, #BUF]
    ldr r1, [sp, #24]
    bl import_layout
    cmp r0, #0
    beq bad"""
        layout_check = f"""
@ r0 = validated snapshot, r1 = tag mismatch. Resolve the source layout
@ before copying, since the target keeps its own KSIO and rewrites its tag.
import_layout:
    ldr r2, ={KSIO_OFF}
    adds r2, r2, r0
    ldr r3, [r2]
    ldr r2, =0x{be32(b"KSIO"):08x}
    cmp r3, r2
    bne 9f
    cmp r1, #0
    beq 8f                      @ identical layout, including matching custom builds
    ldr r1, ={TAG_OFF}
    adds r1, r1, r0
    movs r2, #3
1:  subs r2, #1
    ldrb r3, [r1, r2]
    subs r3, #48
    cmp r3, #9
    bhi 9f
    cmp r2, #0
    bne 1b
    adds r1, #3
    ldr r1, [r1]                @ aligned suffix of dddK1.0 or dddK1.1
    ldr r3, =0x{be32(b"K1.0"):08x}
    subs r1, r1, r3
    cmp r1, #1
    bhi 9f
    beq 8f
    @ On 1.0 these bytes may still contain a previous 1.1 registration.
    @ They have no relationship to the incoming stock MY SETTINGS slots.
    ldr r1, ={mysettings.SLOTS - BASE}
    adds r1, r1, r0
    str r2, [r1]
    str r2, [r1, #4]
    @ 1.0 editable STANDARD is plain NORMAL in 1.1. Retain its
    @ original record and FX for downgrade, as desktop conversion does.
    ldr r1, ={B.ACT - BASE}
    ldrb r3, [r0, r1]
    cmp r3, #21
    bne 8f
    strb r2, [r0, r1]
    movs r1, #0x30
    movs r2, #1
    strb r2, [r0, r1]
8:  movs r0, #1
    bx lr
9:  movs r0, #0
    bx lr
"""
        sync = f"""
    @ Import restores the selected ID and stock mode together. Keep a valid
    @ stock override, even across ESSENTIAL -> FULL and stock-only imports.
    ldr r0, ={B.ACT}
    ldrb r1, [r0]
    ldr r0, ={BASE + 0x30}
    ldrb r2, [r0]
    cmp r2, #6
    bls 3f
    movs r2, #1                @ NORMAL for ACT=0 or while ESSENTIAL skips sync
    strb r2, [r0]
    movs r1, #255              @ FULL derives the active look's base
3:  ldr r0, ={B.ST}
    strb r1, [r0, #6]
    ldr r0, =$koma.ess
    ldrb r0, [r0]
    cmp r0, #1
    beq 1f
    ldr r3, =$bwrecipes.after_import + 1
    bl call_r3
    b 2f
1:  @ ESSENTIAL has no recipe init. For a full import, establish the
    @ validated schema and force FULL to reload records instead of writing
    @ stale edit rows to the imported active slot on the next boot.
    ldr r0, [sp, #20]
    ldr r1, =0x{CK_OFF:x}
    cmp r0, r1
    bne 2f
    ldr r0, =0x{B.ST:x}
    movs r1, #0
    str r1, [r0, #8]
    str r1, [r0, #12]
    movs r1, #255
    strb r1, [r0, #5]
    strb r1, [r0, #13]
    movs r1, #{B.N}
    strb r1, [r0, #7]
    movs r1, #{B.STORE_VER}
    strb r1, [r0, #4]
    ldr r1, =0x{be32(B.MAGIC):08x}
    str r1, [r0]
2:"""
    return f"""
.equ CHUNK, {CHUNK}
.equ FRAME, {FRAME}
.equ BUF, {BUF}
@ settingsio init (transient): r0 = service table, r1 = resident base. Runs once per boot from the installer.
@ frame: sp+0 fd, +4 word 0 of the file, +8 word at 0x8b0, +12 byte at 0x8b4, +16 stored checksum, +20 copy limit,
@ +24 tag mismatch (non-zero: the file's KSIO tag differs from 0x112578), +28 snapshot pointer, +32 EOF scratch. r7 = import status this boot (0 none, 1 ok,
@ 2 bad; header turns 1 into 3 when sp+24 is set), r4 = bad reason (pass 1) / exclusion-table cursor (pass 2)
sio_init:
    push {{r4, r5, r6, r7, lr}}
    sub sp, #FRAME
    ldr r1, =svc
    str r0, [r1]
    movs r7, #{ST_NONE}
    str r7, [sp, #BUF]         @ temporary snapshot pointer
@ ---- pass 1: size, checksum and header words
    ldr r0, =0x{KSIO + 14:x}
    strb r7, [r0]
    ldr r0, =p_dat
    bl s_open
    adds r1, r0, #1
    bne 1f
    b header                    @ no PARAM.DAT
1:  str r0, [sp, #0]
    ldr r4, =svc
    ldr r4, [r4]
    ldr r0, [r4, #16]
    add r1, sp, #BUF
    ldr r2, ={SIZE}
    movs r3, #0
    ldr r4, [r4, #8]
    bl call_r4
    cmp r0, #0
    beq 1f
    str r7, [sp, #BUF]
    b p1_nomem
1:  ldr r0, [sp, #BUF]
    cmp r0, #0
    bne 1f
    b p1_nomem
1:  movs r5, #0                 @ r5 = file offset of the chunk
    movs r6, #0                 @ r6 = u16-BE sum
    str r5, [sp, #24]           @ tag mismatch := 0
p1:
    ldr r0, [sp, #0]
    ldr r1, [sp, #BUF]
    adds r1, r1, r5
    bl s_chunk
    cmp r0, #CHUNK
    beq p1_full
    cmp r0, #0
    bge 1f
    b p1_read_failed
1:  cmp r5, #0
    bne 2f
    cmp r0, #4
    blo 2f
    ldr r1, [sp, #BUF]
    ldr r1, [r1]
    ldr r2, =0x{be32(DONE):08x}
    cmp r1, r2
    bne 2f
    ldr r0, [sp, #0]
    bl s_close
    b header
2:  b p1_size
p1_full:
    ldr r4, [sp, #BUF]
    adds r4, r4, r5
    cmp r5, #0
    bne 2f
    ldr r0, [r4]
    str r0, [sp, #4]
2:  ldr r0, =0x{kch:x}
    cmp r5, r0
    bne 3f
    ldr r0, [r4, #{KOMA_OFF - kch}]
    str r0, [sp, #8]
    ldr r0, [r4, #{KOMA_VER_OFF - kch}]
    lsrs r0, r0, #24            @ byte 0x8b4 (big-endian word 0x8b4..0x8b7)
    str r0, [sp, #12]
3:  ldr r0, =0x{sch:x}
    cmp r5, r0
    bne 7f
    ldr r0, [r4, #{KSIO_OFF - sch}]
    ldr r1, =0x{be32(b"KSIO"):08x}
    cmp r0, r1
    bne 7f                      @ no KSIO sub-header (stock body or older Koma): no tag check
    ldr r1, =0x{TAG_SRC:x}
    movs r3, #0
p1_tag:
    adds r0, r4, r3
    ldrb r0, [r0, #{TAG_OFF - sch}]
    ldrb r2, [r1, r3]
    cmp r0, r2
    beq p1_tnext
    str r1, [sp, #24]           @ mismatch (r1 = 0x112578, non-zero): import anyway, status 3
p1_tnext:
    adds r3, #1
    cmp r3, #{TAG_LEN}
    blo p1_tag
7:  movs r2, r4
    adds r2, #CHUNK
    ldr r0, =0x{cch:x}
    cmp r5, r0
    bne 4f
    ldr r0, [r4, #{CK_OFF - cch}]  @ last chunk: sum up to 0xffb, keep the stored checksum
    str r0, [sp, #16]
    subs r2, #{CHUNK - (CK_OFF - cch)}
4:  movs r1, r4
5:  ldrh r0, [r1]
    adds r6, r6, r0
    adds r1, #2
    cmp r1, r2
    blo 5b
    adds r5, #CHUNK
    lsrs r0, r5, #12
    beq p1
    ldr r0, [sp, #0]            @ exactly 4096 bytes: one more byte must not exist
    add r1, sp, #32
    movs r2, #1
    bl s_read
    cmp r0, #0
    beq p1_eof
    blt 1f
    b p1_size
1:  b p1_read_failed
p1_eof:
    ldr r0, [sp, #0]
    bl s_close
    cmp r0, #0
    beq 1f
    movs r4, #6
    b bad_status
1:
@ ---- envelope
    ldr r0, [sp, #4]
    ldr r1, =0x{be32(DONE):08x}           @ "DONE": already consumed (create did not truncate)
    cmp r0, r1
    beq header_far
    movs r4, #1
    ldr r1, =0x{be32(b"MG1H"):08x}
    cmp r0, r1
    bne bad
    movs r4, #2
    ldr r0, [sp, #16]
    cmp r0, r6
    bne bad
    movs r4, #3
    ldr r0, [sp, #8]
    ldr r1, =0x{be32(b"KOMA"):08x}
    ldr r2, =0x{NOKOMA_LIMIT:x}
    cmp r0, r1
    bne 6f
    ldr r0, [sp, #12]
    cmp r0, #{KOMA_VERSION}
    bne bad
{recipe_check}
    ldr r2, =0x{CK_OFF:x}
6:  str r2, [sp, #20]
@ Commit exactly the bytes verified above, only once the source has been consumed.
    bl consume
    cmp r0, #0
    beq 1f
    movs r4, #4
    b bad_status
1:  ldr r4, =keep
    movs r5, #0
p2:
    movs r3, r5
    ldr r0, [sp, #20]
    cmp r3, r0
    bhs p2_end
7:  ldrh r0, [r4, #2]           @ skip ranges that end at or before this offset
    cmp r3, r0
    blo 8f
    adds r4, #4
    b 7b
8:  ldrh r0, [r4]
    cmp r3, r0
    bhs p2_skip                 @ inside a kept range: keep the running byte
    ldr r1, [sp, #BUF]
    ldrb r0, [r1, r3]
    ldr r1, =0x{BASE:x}
    strb r0, [r1, r3]
p2_skip:
    adds r5, #1
    b p2
p2_end:
    bl clamp
{sync}
    movs r7, #{ST_OK}
    ldr r0, =p_ok
    ldr r1, =ok_s
    movs r2, #4
    bl put
    movs r1, r0
    ldr r0, =p_bad
    b cleanup
header_far:
    b header
p1_nomem:
    movs r4, #8
    b p1_cancel
p1_read_failed:
    movs r4, #6
    b p1_cancel
p1_size:
    movs r4, #7
p1_cancel:
    ldr r0, [sp, #0]
    bl s_close
    b bad_status
bad:
    bl consume
    cmp r0, #0
    beq bad_status
    movs r4, #4
bad_status:
    movs r7, #{ST_BAD}
{sel}
    ldr r1, =r_4
    movs r2, #{len(REASONS[4])}
bad_put:
    ldr r0, =p_bad
    bl put
    movs r1, r0
    ldr r0, =p_ok
cleanup:
    movs r4, r0
    movs r5, r1
    ldr r3, =0x{REMOVE | 1:x}
    bl call_r3
    cmp r0, #0
    beq marker_result
    movs r0, r4
    bl s_open
    adds r1, r0, #1
    beq marker_result
    bl s_close
    movs r5, #1                 @ opposite marker still present
marker_result:
    cmp r5, #0
    beq 1f
    movs r5, #1                 @ status write or cleanup failed
1:  ldr r0, =0x{KSIO + 14:x}
    strb r5, [r0]
@ ---- KSIO sub-header: magic, version, firmware tag, last-import status
header:
    ldr r0, [sp, #BUF]
    cmp r0, #0
    beq 1f
    ldr r3, =svc
    ldr r3, [r3]
    ldr r3, [r3, #12]
    bl call_r3
1:  ldr r0, =0x{KSIO:x}
    ldr r1, =0x{be32(b"KSIO"):08x}
    ldr r2, [r0]
    cmp r2, r1
    beq 8f
    str r1, [r0]                @ first time: status none
    movs r2, #{ST_NONE}
    strb r2, [r0, #12]
8:  movs r2, #{KSIO_VERSION}
    strb r2, [r0, #4]
    ldr r1, =0x{TAG_SRC:x}
    movs r3, #0
9:  ldrb r2, [r1, r3]
    adds r0, #1
    strb r2, [r0, #4]           @ 0x1b8d5 + i
    adds r3, #1
    cmp r3, #{TAG_LEN}
    blo 9b
    cmp r7, #{ST_NONE}
    beq export
    cmp r7, #{ST_OK}
    bne 7f
    ldr r0, [sp, #24]           @ r7 = ok implies pass 1 ran, so sp+24 was initialised
    cmp r0, #0
    beq 7f
    movs r7, #{ST_OK_TAG}       @ imported, but the file's KSIO tag differs from this body's
7:  ldr r0, =0x{KSIO + 12:x}
    strb r7, [r0]
@ ---- export: PARAM.CUR = the block as it is in RAM
export:
    ldr r0, =p_cur
    ldr r1, =0x{BASE:x}
    ldr r2, =0x{SIZE:x}
    bl put
    add sp, #FRAME
    pop {{r4, r5, r6, r7}}
    pop {{r3}}
    bx r3

s_open:                         @ r0 = path -> r0 = fd or -1
    push {{r4, lr}}
    movs r4, #0
    mvns r4, r4                 @ 0x55dc0 returns the caller's r4 when its path check fails (module-loader README)
    movs r1, #0
    ldr r3, =svc
    ldr r3, [r3]
    ldr r3, [r3, #0x14]
    bl call_r3
    pop {{r4}}
    pop {{r3}}
    bx r3

s_chunk:                        @ r0 = fd, r1 = buffer -> r0 = bytes read (CHUNK wanted)
    movs r2, #CHUNK
s_read:                         @ r0 = fd, r1 = buffer, r2 = count -> r0 = bytes read
    ldr r3, =svc
    ldr r3, [r3]
    ldr r3, [r3, #0x18]
    bx r3

s_close:                        @ r0 = fd
    ldr r3, =svc
    ldr r3, [r3]
    ldr r3, [r3, #0x1c]
    bx r3

consume:                        @ success if DONE committed or remove succeeded
    push {{r4, lr}}
    ldr r0, =p_dat
    ldr r1, =done_s
    movs r2, #4
    bl put
    movs r4, r0
    ldr r0, =p_dat
    ldr r3, =0x{REMOVE | 1:x}
    bl call_r3
    cmp r0, #0
    beq 1f
    movs r0, r4
1:  pop {{r4}}
    pop {{r3}}
    bx r3

put:                            @ create (truncates) / write / close: r0 = path, r1 = data, r2 = length
    push {{r4, r5, r6, lr}}
    movs r5, r1
    movs r6, r2
    movs r1, #2                 @ as stock callers and telemetry
    ldr r3, =0x{CREATE | 1:x}
    bl call_r3
    movs r4, r0
    adds r0, #1
    bne 2f
    movs r0, #1
    b 1f
2:  movs r0, r4
    movs r1, r5
    movs r2, r6
    ldr r3, =0x{WRITE | 1:x}
    bl call_r3
    movs r5, r0
    movs r0, r4
    ldr r3, =0x{CLOSE | 1:x}
    bl call_r3
    cmp r5, r6
    beq 1f
    movs r0, #1
1:  pop {{r4, r5, r6}}
    pop {{r3}}
    bx r3

clamp:                          @ Koma row bytes: >= option count -> default (koma_settings_init's boot repair)
    push {{r4, lr}}
    ldr r1, =rowtab             @ (offset from 0x1b8b0, option count, default) per row, 0xff end (link time)
    ldr r2, =0x{SET_BASE:x}
1:  ldrb r0, [r1]
    cmp r0, #0xff
    beq 2f
    adds r0, r2, r0
    ldrb r3, [r0]
    ldrb r4, [r1, #1]
    cmp r3, r4
    blo 3f
    ldrb r4, [r1, #2]
    strb r4, [r0]
3:  adds r1, #3
    b 1b
2:  pop {{r4}}
    pop {{r3}}
    bx r3

{layout_check}
call_r4:
    bx r4
call_r3:
    bx r3
.ltorg
.p2align 2
svc: .word 0
p_dat: .asciz "{PATH_DAT}"
.p2align 2
p_cur: .asciz "{PATH_CUR}"
.p2align 2
p_ok: .asciz "{PATH_OK}"
.p2align 2
p_bad: .asciz "{PATH_BAD}"
.p2align 2
done_s: .ascii "DONE"
ok_s: .byte {_asc(OK_TEXT)}
{reasons}
rowtab: .byte {_asc(rowtab)}
.p2align 2
"""


def make(opts):
    return Feature(
        name=NAME, version=VERSION, summary=SUMMARY, options={}, source=source(), late_source=source, init="sio_init",
        transient=True,
        blobs={"keep": range_table()},
        settings=[Settings(KSIO, KSIO + 0x10, True, "settings-io sub-header: KSIO, version, firmware tag, import status"),
                  Settings(BASE, BASE + CK_OFF, False, "boot import of a validated PARAM.DAT (bulk copy, per-body "
                           "bytes kept)", bulk=True)],
        checks=[Check(CREATE, fw.ram(CREATE, 4), "file create 0x55cf4 prologue"),
                Check(WRITE, fw.ram(WRITE, 4), "file write 0x560ec prologue"),
                Check(CLOSE, fw.ram(CLOSE, 4), "file close 0x55f0c prologue"),
                Check(REMOVE, fw.ram(REMOVE, 4), "file remove 0x55d80 prologue")],
        smoke=smoke_checks)


# ---------------------------------------------------------------- koma smoke (no PARAM.DAT on the smoke card)

def smoke_checks(obs):
    cur = obs.card_file(PATH_CUR) if hasattr(obs, "card_file") else None
    if cur is None:
        return [("PARAM.CUR written", False, f"{PATH_CUR} not on the emulated card")]
    hdr = cur[KSIO - BASE:KSIO - BASE + 13]
    return [("PARAM.CUR is 4096 B with MG1H", len(cur) == SIZE and cur[:4] == b"MG1H", f"{len(cur)} B {cur[:4]!r}"),
            ("KSIO header v1 in PARAM.CUR", hdr[:5] == b"KSIO\x01", hdr.hex()),
            ("no import without PARAM.DAT", obs.card_file(PATH_OK) is None and obs.card_file(PATH_BAD) is None, "")]
