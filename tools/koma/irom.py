"""The card programs that put a package on the camera's internal storage, or take it off.

Copied to a card as GRMOD.BIN and run at power-on by the loader. They return 0, so nothing stays resident. A card of
2 GB or less only: the loader cannot read a larger one before widefs has run.

  build()                    irominstall: installs any valid package, removes, or lists, by the marker files below.
                             It stays on the card and runs again at the next start.
  build_once(package)        installs exactly `package`, over nothing or a known earlier release
  build_remove(package)      removes a known release, `package` included

The last two run once and only on an accepted Koma firmware (IMAGES): they take themselves off the card before the
internal storage changes, so an interrupted run is never repeated by itself. They refuse a card that already has a log,
and any marker or file that belongs to another action. On a firmware that is not accepted they do nothing at all.

build_once's program also finishes an interrupted installation (`result=recovered`). The internal file counts as
interrupted only when its bytes prove it: it is empty or a strict prefix of the package on the card, or of a whole
earlier release in KOMABAK.BIN on the card (an interrupted restore), or it is missing while KOMABAK.BIN holds such a
release. KOMABAK.BIN is only read then, and a partial file is never made the backup. To retry:
  - Same card: take IROMINST.TXT off if it is there, keep KOMAPKG.BIN, write the program as GRMOD.BIN again. Keep
    KOMABAK.BIN if it is a whole earlier release. If it is not, the interruption came while it was being written, before
    the internal storage changed: take it off the card.
  - Another card: KOMAPKG.BIN, a copy of the saved KOMABAK.BIN if there is one, and the program as GRMOD.BIN.

  /ATA1/KOMAPKG.BIN              the package to install as /IROM/GRMOD.BIN
  /ATA1/KOMARM.TXT  (empty)      remove /IROM/GRMOD.BIN instead (refused when KOMAPKG.BIN is also present)
  /ATA1/KOMALS.TXT  (empty)      list /IROM only
  /ATA1/KOMABAK.BIN              written: the package that was installed before, compared byte for byte
  /ATA1/IROMINST.TXT             written: the log, key=value lines (`result=`) and the /IROM listing

Safety rules:
  - The internal file is replaced only after a verified copy of it is on the card, and an unrelated KOMABAK.BIN is never
    overwritten. If the new file does not read back identical, the old one is restored from that copy.
  - open() returns -1 for "missing" and for "read error" alike, so a file counts as absent only when a directory walk
    reaches the FAT end marker without meeting its name.
  - The GRMOD checksum is not unique, so "already installed" and "backup is good" mean equal bytes, not equal sums. The
    known-release test is size and checksum only; the host compares SHA-256 of the package and the backup.
  - Deleting and writing the internal file are separate steps. A power cut between them leaves a missing or partial file,
    with the verified copy still on the card.

/IROM is not mounted when the loader runs with a card in the camera; the program mounts it the way the camera's own
COPY TO CARD does (0xb60bc: `if (!*0x1fb200) 0x49384(0)`).

Position-independent Thumb. Registers: r4 = -1 (open() returns the caller's r4 on a bad path), r5 = body base, r6 = work
area (pool, WSIZE bytes), r7 free.
"""
from __future__ import annotations

import json
import re

from . import firmware as fw
from . import loader
from .asm import assemble
from .linker import grmod

CONSTS = {'IROM_MOUNT': 0x49384,
 'IROM_D1': 0x1b990f,
 'BOOT_MODE': 0x1b9866,
 'OPEN': 0x55dc0,
 'CREATE_FLAG': 0x200,
 'READ': 0x56024,
 'WRITE': 0x560ec,
 'CLOSE': 0x55f0c,
 'REMOVE': 0x55d80,
 'OPENDIR': 0x563c0,
 'READDIR': 0x5644c,
 'CLOSEDIR': 0x56528,
 'IROM_MOUNTED': 0x1fb200,
 'IROM_STATUS': 0x1b9911}
WSIZE = 0x680                # work area: variables, 512-byte I/O buffer, log
V = {'LOGPOS': 0,
 'SVC': 4,
 'SIZE': 8,
 'STORED': 12,
 'SUM': 16,
 'VALID': 20,
 'BAD': 24,
 'MOUNTED': 28,
 'SRCSIZE': 32,
 'SRCSUM': 36,
 'PRESENT': 40,
 'DP': 44,
 'DI': 48,
 'DN': 52,
 'DE': 56,
 'TMP': 60,
 'TMP2': 64,
 'BACKED': 68,
 'OLDSIZE': 72,
 'OLDSUM': 76,
 'HDR': 80}
IO, LOG, LOGMAX = 0x80, 0x280, 0x3FC
CONSTS.update(WSIZE=WSIZE, IO=IO, LOG=LOG, LOGMAX=LOGMAX, **{f"V_{k}": v for k, v in V.items()})
CONSTS["IMAGE_VERSION"] = fw.IMAGE_VERSION

ENTRY = """
body0:
entry:                              @ r0 = service table, r1 = body base, r2 = L
    push {r4, r5, r6, r7, lr}
    sub sp, #8
    adds r5, r1, #0
    adds r7, r0, #0
    ldr r0, [r7, #0]
    cmp r0, #1                      @ ABI 1
    bne out
    ldr r0, [r7, #4]
    ldr r1, =IMAGE_VERSION          @ image version word
    cmp r0, r1
    bne out
    ldr r0, [r7, #0x10]             @ pool_alloc(pool, &p, WSIZE, 0)
    mov r1, sp
    ldr r2, =WSIZE
    ldr r3, [r7, #8]
    mov ip, r3
    movs r3, #0
    bl via12
    cmp r0, #0
    bne out
    ldr r6, [sp, #0]
    cmp r6, #0
    beq out
    lsls r0, r6, #30
    bne free                        @ not 4-aligned: give it back
    str r7, [r6, #V_SVC]
    movs r4, #0
    mvns r4, r4
    movs r0, #0
    str r0, [r6, #V_LOGPOS]
    bl main
free:
    ldr r0, [sp, #0]
    ldr r3, [r7, #0x0c]             @ pool_free(p)
    bl via
out:
    movs r0, #0                     @ nothing stays resident
    add sp, #8
    pop {r4, r5, r6, r7}
    pop {r3}
    bx r3
via:
    bx r3
via12:
    bx ip
.ltorg
"""

LIB = """
putc:                               @ r0 = byte; uses r1, r2 only
    ldr r1, [r6, #V_LOGPOS]
    ldr r2, =LOGMAX
    cmp r1, r2
    bhs 1f
    ldr r2, =LOG
    adds r2, r2, r6
    strb r0, [r2, r1]
    adds r1, #1
    str r1, [r6, #V_LOGPOS]
1:  bx lr
.ltorg

puts:                               @ r0 = string; returns r0 = byte after its NUL
    push {r7, lr}
    adds r7, r0, #0
2:  ldrb r0, [r7]
    adds r7, #1
    cmp r0, #0
    beq 3f
    bl putc
    b 2b
3:  adds r0, r7, #0
    pop {r7}
    pop {r3}
    bx r3

putdec:                             @ r0 = unsigned value, decimal
    push {r4, r7, lr}
    adds r7, r0, #0
    ldr r4, =(pow10 - body0)
    adds r4, r4, r5
    movs r3, #0
4:  ldr r1, [r4]
    cmp r1, #0
    beq 8f
    movs r0, #0
5:  cmp r7, r1
    blo 6f
    subs r7, r7, r1
    adds r0, #1
    b 5b
6:  adds r4, #4
    cmp r0, #0
    bne 7f
    cmp r3, #0
    bne 7f
    ldr r1, [r4]
    cmp r1, #0
    bne 4b
7:  movs r3, #1
    adds r0, #48
    bl putc
    b 4b
8:  pop {r4, r7}
    pop {r3}
    bx r3
.ltorg

puthex:                             @ r0 = value, 0x%08x
    push {r7, lr}
    adds r7, r0, #0
    movs r0, #48
    bl putc
    movs r0, #120
    bl putc
    movs r3, #8
1:  lsrs r0, r7, #28
    lsls r7, r7, #4
    cmp r0, #10
    blo 2f
    adds r0, #39
2:  adds r0, #48
    bl putc
    subs r3, #1
    bne 1b
    pop {r7}
    pop {r3}
    bx r3

kvd:                                @ r0 = key ("k="), r1 = value -> "k=<dec>\\n"
    push {r7, lr}
    adds r7, r1, #0
    bl puts
    adds r0, r7, #0
    bl putdec
    b kvnl
kvh:
    push {r7, lr}
    adds r7, r1, #0
    bl puts
    adds r0, r7, #0
    bl puthex
    b kvnl
kvs:                                @ r1 = string value
    push {r7, lr}
    adds r7, r1, #0
    bl puts
    adds r0, r7, #0
    bl puts
kvnl:
    movs r0, #10
    bl putc
    pop {r7}
    pop {r3}
    bx r3

exists:                             @ r0 = path -> r0 = 1 if open(path, 0) succeeds (then closed)
    push {lr}
    movs r1, #0
    FCALL OPEN
    cmp r0, r4
    beq 1f
    FCALL CLOSE
    movs r0, #1
    b 2f
1:  movs r0, #0
2:  pop {r3}
    bx r3
.ltorg

write_log:                          @ r0 = card path; replaces the file with the log buffer (skipped if no card)
    push {r7, lr}
    str r0, [r6, #V_TMP]
    bl exists
    cmp r0, #0
    beq 1f
    ldr r0, [r6, #V_TMP]
    FCALL REMOVE
1:  ldr r0, [r6, #V_TMP]
    ldr r1, =CREATE_FLAG
    FCALL OPEN
    cmp r0, r4
    beq 9f
    adds r7, r0, #0
    ldr r1, =LOG
    adds r1, r1, r6
    ldr r2, [r6, #V_LOGPOS]
    FCALL WRITE
    adds r0, r7, #0
    FCALL CLOSE
9:  pop {r7}
    pop {r3}
    bx r3
.ltorg
"""

INSTALL = """
.ifdef ONE_SHOT
.set CHECK_SELF, 0x60             @ work words after the 16-byte V_HDR
.set DIRSIZE, 0x64                @ directory size of the file require_absent found, -1 if none
.set RECOVER, 0x68                @ 1: finishing an interrupted installation
.set CARDBAK, 0x6c                @ card_backup's answer
@ Take this program off the card, so it cannot run a second time. Called once the previous package is backed up (or
@ already equals the new one) and before the internal storage changes. r0 = 0: the card file was this program and is gone.
retire:
    push {r7, lr}
    movs r0, #1
    str r0, [r6, #CHECK_SELF]
    STR r0, p_self
    bl sum_file
    movs r0, #0
    str r0, [r6, #CHECK_SELF]
    ldr r0, [r6, #V_VALID]
    cmp r0, #1
    bne retire_failed
    ldr r0, [r6, #V_HDR+12]
    cmp r0, #0
    bne retire_failed
    ldr r0, [r6, #V_SIZE]
    ldr r1, =(module_end - body0 + 20)
    cmp r0, r1
    bne retire_failed
    STR r0, p_self
    FCALL REMOVE
    cmp r0, #0
    bne retire_failed
    STR r0, p_self
    bl exists
    cmp r0, #0
    bne retire_failed
    STR r0, p_card
    STR r1, n_dst
    bl require_absent
    b retire_return
retire_failed:
    movs r0, #1
retire_return:
    pop {r7}
    pop {r3}
    bx r3
.ltorg
.endif
sum_file:                           @ r0 = path -> r0 = 1 present / 0 missing; V_SIZE, V_STORED, V_SUM, V_VALID
    push {r5, r7, lr}
    movs r1, #0
    str r1, [r6, #V_SIZE]
    str r1, [r6, #V_STORED]
    str r1, [r6, #V_SUM]
    str r1, [r6, #V_VALID]
    str r1, [r6, #V_BAD]
    str r1, [r6, #V_HDR]
    str r1, [r6, #V_HDR+4]
    str r1, [r6, #V_HDR+8]
    str r1, [r6, #V_HDR+12]
    FCALL OPEN
    cmp r0, r4
    bne 1f
    movs r0, #0
    b 9f
1:  adds r7, r0, #0
2:  adds r0, r7, #0
    ldr r1, =IO
    adds r1, r1, r6
    ldr r2, =0x200
    FCALL READ
    cmp r0, #0
    beq 6f                          @ end of file
    blt 5f                          @ read error
    lsls r1, r0, #30
    bne 5f                          @ not a whole number of words
    ldr r1, [r6, #V_SIZE]           @ r1 = file offset of this chunk
    adds r3, r1, r0
    str r3, [r6, #V_SIZE]
    ldr r2, =0x10014
    cmp r3, r2
    bhi 5f                          @ larger than any module: stop reading
    ldr r2, =IO
    adds r2, r2, r6
    adds r3, r2, r0
3:  cmp r2, r3
    bhs 2b
    ldr r0, [r2]                    @ BE word
    cmp r1, #16
    beq 4f                          @ stored checksum: not summed
    bhi 7f
    adds r5, r6, r1
    str r0, [r5, #V_HDR]
7:
.ifdef ONE_SHOT
    @ While CHECK_SELF is set, every body word of the file must equal this running program ([sp] = body base).
    ldr r5, [r6, #CHECK_SELF]
    cmp r5, #0
    beq summed
    cmp r1, #20
    blo summed
    ldr r5, =(module_end - body0 + 20)
    cmp r1, r5
    bhs 5f
    ldr r5, [sp]
    subs r5, #20
    ldr r5, [r5, r1]
    cmp r5, r0
    bne 5f
summed:
.endif
    ldr r5, [r6, #V_SUM]            @ c = rol32(c, 1) + w
    adds r5, r5, r5
    adcs r5, r0
    str r5, [r6, #V_SUM]
    b 8f
4:  str r0, [r6, #V_STORED]
8:  adds r1, #4
    adds r2, #4
    b 3b
5:  movs r0, #1
    str r0, [r6, #V_BAD]
6:  adds r0, r7, #0
    FCALL CLOSE
    cmp r0, #0
    bne 8f
    bl validate
8:
    movs r0, #1
9:  pop {r5, r7}
    pop {r3}
    bx r3
.ltorg

validate:                           @ the loader's rules (module-loader README section 1 step 4 and 7)
    ldr r0, [r6, #V_BAD]
    cmp r0, #0
    bne 1f
    ldr r0, [r6, #V_HDR]
    ldr r1, =0x47524d44
    cmp r0, r1
    bne 1f
    ldr r0, [r6, #V_HDR+4]
    ldr r1, =0x00010000             @ format 1, flags 0
    cmp r0, r1
    bne 1f
    ldr r0, [r6, #V_HDR+8]          @ L
    cmp r0, #0
    beq 1f
    lsls r1, r0, #30
    bne 1f
    ldr r1, =0x10000
    cmp r0, r1
    bhi 1f
    ldr r1, [r6, #V_HDR+12]         @ entry: even, < L
    lsls r2, r1, #31
    bne 1f
    cmp r1, r0
    bhs 1f
    adds r0, #20
    ldr r1, [r6, #V_SIZE]
    cmp r0, r1
    bne 1f
    ldr r0, [r6, #V_STORED]
    ldr r1, [r6, #V_SUM]
    cmp r0, r1
    bne 1f
    movs r0, #1
    str r0, [r6, #V_VALID]
1:  bx lr
.ltorg

matches:                            @ verify candidate vs internal package
    ldr r0, [r6, #V_SRCSIZE]
    ldr r1, [r6, #V_SRCSUM]
    STR r2, p_src
    b compare_dst
matches_old:                        @ verify service-card backup vs internal package
    ldr r0, [r6, #V_OLDSIZE]
    ldr r1, [r6, #V_OLDSUM]
    STR r2, p_bak
compare_dst:
    ldr r3, [r6, #V_VALID]
    cmp r3, #0
    beq mismatch
    ldr r3, [r6, #V_SIZE]
    cmp r0, r3
    bne mismatch
    ldr r3, [r6, #V_SUM]
    cmp r1, r3
    bne mismatch
    @ The GRMOD sum is not unique. Compare exactly, reusing the two halves
    @ of the 512-byte I/O buffer. Require exact lengths and clean closes.
    push {r5, r7, lr}
    sub sp, #12
    str r0, [sp]                    @ remaining length
    STR r0, p_dst
    str r0, [sp, #4]
    movs r0, #2
    str r0, [sp, #8]                @ 2: ambiguous comparison, never authorize replacement
    movs r0, r2
    movs r1, #0
    FCALL OPEN
    cmp r0, r4
    beq compare_end
    movs r7, r0
    ldr r0, [sp, #4]
    movs r1, #0
    FCALL OPEN
    cmp r0, r4
    beq compare_close
    movs r5, r0
compare_chunk:
    ldr r2, [sp]
    ldr r0, =256
    cmp r2, r0
    blo 1f
    movs r2, r0
1:  str r2, [sp, #4]
    cmp r2, #0
    bne 2f
    movs r2, #1                     @ EOF probe
2:  movs r0, r7
    ldr r1, =IO
    adds r1, r1, r6
    FCALL READ
    ldr r2, [sp, #4]
    cmp r0, r2
    bne compare_abort
    cmp r2, #0
    bne 3f
    movs r2, #1
3:  movs r0, r5
    ldr r1, =IO+256
    adds r1, r1, r6
    FCALL READ
    ldr r2, [sp, #4]
    cmp r0, r2
    bne compare_abort
    cmp r2, #0
    beq compare_eof
    ldr r0, [sp]
    subs r0, r0, r2
    str r0, [sp]
    ldr r0, =IO
    adds r0, r0, r6
    ldr r1, =IO+256
    adds r1, r1, r6
4:  subs r2, #4
    ldr r3, [r0, r2]
    ldr r4, [r1, r2]
    cmp r3, r4
    bne compare_abort
    cmp r2, #0
    bne 4b
    b compare_chunk
compare_eof:
    movs r0, #1
    str r0, [sp, #8]
compare_abort:
    movs r4, #0
    mvns r4, r4
    movs r0, r5
    FCALL CLOSE
    cmp r0, #0
    beq compare_close
    movs r0, #2
    str r0, [sp, #8]
compare_close:
    movs r0, r7
    FCALL CLOSE
    cmp r0, #0
    bne compare_end
    ldr r0, [sp, #8]
    b compare_ret
compare_end:
    movs r0, #2
compare_ret:
    add sp, #12
    pop {r5, r7}
    pop {r3}
    bx r3
.ltorg
mismatch:
    movs r0, #0
    bx lr

logsum:                             @ r0 = three consecutive keys: size, sum, valid
    push {r7, lr}
    bl puts
    adds r7, r0, #0
    ldr r0, [r6, #V_SIZE]
    bl putdec
    movs r0, #10
    bl putc
    adds r0, r7, #0
    bl puts
    adds r7, r0, #0
    ldr r0, [r6, #V_SUM]
    bl puthex
    movs r0, #10
    bl putc
    adds r0, r7, #0
    bl puts
    ldr r0, [r6, #V_VALID]
    bl putdec
    movs r0, #10
    bl putc
    pop {r7}
    pop {r3}
    bx r3

copyf:                              @ r0 = src, r1 = dst -> r0 = 0 ok, 1 no src, 2 no dst, 3 read err, 4 short write, 5 close error
    push {r5, r7, lr}
    str r1, [r6, #V_TMP]
    movs r1, #0
    FCALL OPEN
    cmp r0, r4
    beq 8f
    adds r7, r0, #0
    ldr r0, [r6, #V_TMP]
    ldr r1, =CREATE_FLAG
    FCALL OPEN
    cmp r0, r4
    bne 1f
    adds r0, r7, #0
    FCALL CLOSE
    movs r0, #2
    b 9f
1:  adds r5, r0, #0
    movs r0, #0
    str r0, [r6, #V_TMP]
2:  adds r0, r7, #0
    ldr r1, =IO
    adds r1, r1, r6
    ldr r2, =0x200
    FCALL READ
    cmp r0, #0
    beq 4f
    blt 3f
    str r0, [r6, #V_TMP2]
    adds r2, r0, #0
    adds r0, r5, #0
    ldr r1, =IO
    adds r1, r1, r6
    FCALL WRITE
    ldr r1, [r6, #V_TMP2]
    cmp r0, r1
    beq 2b
    movs r0, #4
    b 5f
3:  movs r0, #3
5:  str r0, [r6, #V_TMP]
4:  adds r0, r7, #0
    FCALL CLOSE
    cmp r0, #0
    beq 6f
    movs r0, #5
    str r0, [r6, #V_TMP]
6:  adds r0, r5, #0
    FCALL CLOSE
    cmp r0, #0
    beq 7f
    movs r0, #5
    str r0, [r6, #V_TMP]
7:  ldr r0, [r6, #V_TMP]
    b 9f
8:  movs r0, #1
9:  pop {r5, r7}
    pop {r3}
    bx r3
.ltorg

putname:                            @ r0 = 32-byte directory record (NUL-padded 8.3, as 0x5644c leaves it)
    push {r7, lr}
    adds r7, r0, #0
    movs r3, #0
1:  ldrb r0, [r7, r3]
    cmp r0, #0
    beq 2f
    bl putc
    adds r3, #1
    cmp r3, #8
    blo 1b
2:  ldrb r0, [r7, #8]
    cmp r0, #0
    beq 4f
    movs r0, #46
    bl putc
    movs r3, #8
3:  ldrb r0, [r7, r3]
    cmp r0, #0
    beq 4f
    bl putc
    adds r3, #1
    cmp r3, #11
    blo 3b
4:  pop {r7}
    pop {r3}
    bx r3

list_irom:                          @ "irom=NAME size=N[ dir=1]" per root entry, filters as -NLST 0xcc970 does
    push {r7, lr}
    STR r0, p_irom
    FCALL OPENDIR
    cmp r0, #0
    beq 9f
    cmp r0, r4
    beq 9f
    adds r7, r0, #0
    movs r0, #0
    str r0, [r6, #V_DN]
1:  ldr r0, [r6, #V_DN]
    adds r0, #1
    str r0, [r6, #V_DN]
    cmp r0, #64                     @ at most 64 x 16 records
    bhi 8f
    adds r0, r7, #0
    FCALL READDIR
    cmp r0, #0
    beq 8f
    str r0, [r6, #V_DP]
    movs r0, #0
    str r0, [r6, #V_DI]
2:  ldr r0, [r6, #V_DI]
    cmp r0, #16
    bhs 1b
    adds r1, r0, #1
    str r1, [r6, #V_DI]
    lsls r0, r0, #5
    ldr r1, [r6, #V_DP]
    adds r0, r0, r1
    str r0, [r6, #V_DE]
    ldrb r1, [r0]
    cmp r1, #0
    beq 2b
    cmp r1, #0xe5                   @ deleted
    beq 2b
    ldrb r1, [r0, #11]
    lsls r2, r1, #27
    bmi 3f                          @ directory: listed
    lsls r2, r1, #28
    bmi 2b                          @ volume label / long-name record
3:  STR r0, k_irom
    bl puts
    ldr r0, [r6, #V_DE]
    bl putname
    STR r0, k_size
    bl puts
    ldr r0, [r6, #V_DE]
    ldr r0, [r0, #0x1c]             @ size, byte-swapped to BE by 0x5644c
    bl putdec
    ldr r0, [r6, #V_DE]
    ldrb r1, [r0, #11]
    lsls r2, r1, #27
    bpl 4f
    STR r0, s_dir
    bl puts
4:  movs r0, #10
    bl putc
    b 2b
8:  adds r0, r7, #0
    FCALL CLOSEDIR
9:  pop {r7}
    pop {r3}
    bx r3
.ltorg

@ OPEN returns -1 both for absence and for I/O errors. Before treating a
@ failed lookup as authorization to write, independently walk the root using
@ the same 2.40 directory API as list_irom. Only a FAT end marker proves
@ absence. Reject ambiguous, full, unreadable or overlong roots.
@ r0 = volume, r1 = space-padded lowercase 8.3 name. Return 0 iff absent.
require_dst_absent:
    STR r0, p_irom
    STR r1, n_dst
require_absent:
    push {r5, r6, r7, lr}
    sub sp, #4
    movs r5, r1
    FCALL OPENDIR
    cmp r0, #0
    beq absent_fail
    cmp r0, r4
    beq absent_fail
    movs r7, r0
    movs r0, #64
    str r0, [sp]
absent_page:
    movs r0, r7
    FCALL READDIR
    cmp r0, #0
    beq absent_stop
    cmp r0, r4
    beq absent_stop
    ldr r1, =512
    adds r1, r1, r0
absent_record:
    ldrb r2, [r0]
    cmp r2, #0
    beq absent_end
    movs r2, #11
absent_byte:
    subs r2, #1
    ldrb r3, [r0, r2]
    movs r6, #32                    @ normalize NUL padding and case
    orrs r3, r6
    ldrb r6, [r5, r2]
    cmp r3, r6
    bne absent_next
    cmp r2, #0
    bne absent_byte
.ifdef INSTALL_ONLY
    ldr r6, [sp, #8]                @ the caller's r6: work area
    ldr r3, [r0, #0x1c]             @ size, byte-swapped to BE by 0x5644c
    str r3, [r6, #DIRSIZE]
.endif
    b absent_stop
absent_next:
    adds r0, #32
    cmp r0, r1
    blo absent_record
    ldr r0, [sp]
    subs r0, #1
    str r0, [sp]
    bne absent_page
absent_stop:
    movs r0, r7
    FCALL CLOSEDIR
absent_fail:
    movs r0, #1
    b absent_ret
absent_end:
    movs r0, r7
    FCALL CLOSEDIR
absent_ret:
    add sp, #4
    pop {r5, r6, r7}
    pop {r3}
    bx r3
.ltorg

@ A verified copy on the installer card survives loss of the internal file.
@ Never replace an unrelated backup. Refuse unreadable prior packages.
backup_current:
    push {r7, lr}
    movs r0, #0
    str r0, [r6, #V_BACKED]
    STR r0, p_dst
    bl exists
    cmp r0, #0
    bne 1f
    @ A disappearing file between sum_file and exists is an I/O failure.
    ldr r0, [r6, #V_PRESENT]
    cmp r0, #0
    bne 8f
    bl require_dst_absent
    b 9f
1:  ldr r0, [r6, #V_VALID]
    cmp r0, #1
    bne 8f
    ldr r0, [r6, #V_SIZE]
    str r0, [r6, #V_OLDSIZE]
    ldr r0, [r6, #V_SUM]
    str r0, [r6, #V_OLDSUM]
    @ OPEN conflates missing and I/O errors. Never clobber an existing backup
    @ because of one transient lookup failure.
    STR r0, p_bak
    bl exists
    cmp r0, #0
    bne 2f
    STR r0, p_bak
    bl exists
    cmp r0, #0
    bne 2f
    STR r0, p_card
    STR r1, n_bak
    bl require_absent
    cmp r0, #0
    bne 8f
    STR r0, p_dst
    STR r1, p_bak
    bl copyf
    cmp r0, #0
    bne 8f
2:  STR r0, p_bak
    bl sum_file
    bl matches_old
    cmp r0, #1
    bne 8f
    str r0, [r6, #V_BACKED]
    movs r0, #0
    b 9f
8:  movs r0, #1
9:  pop {r7}
    pop {r3}
    bx r3
.ltorg

clear_dst:
    push {r7, lr}
    STR r0, p_dst
    bl exists
    cmp r0, #0
    bne 2f
    bl require_dst_absent
    b 1f
2:
    STR r0, p_dst
    FCALL REMOVE
    cmp r0, #0
    bne 1f
    STR r0, p_dst
    bl exists
1:  pop {r7}
    pop {r3}
    bx r3
.ltorg

.ifdef ONE_SHOT
known:                              @ r0 = {size, sum}..., 0 -> r0 = 1 if the last sum_file is valid and listed
    push {r4, lr}
    ldr r1, [r6, #V_VALID]
    cmp r1, #1
    bne 2f
    ldr r1, [r6, #V_SIZE]
    ldr r2, [r6, #V_SUM]
1:  ldr r3, [r0]
    cmp r3, #0
    beq 2f
    ldr r4, [r0, #4]
    adds r0, #8
    cmp r3, r1
    bne 1b
    cmp r4, r2
    bne 1b
    movs r0, #1
    b 3f
2:  movs r0, #0
3:  pop {r4}
    pop {r3}
    bx r3

.ifdef INSTALL_ONLY
card_backup:                        @ KOMABAK.BIN: r0 = 0 not there, 1 a whole earlier release (OLDSIZE, OLDSUM), 2 other
    push {r7, lr}
    STR r0, p_bak
    bl exists
    cmp r0, #0
    bne 1f
    STR r0, p_card
    STR r1, n_bak
    bl require_absent
    cmp r0, #0
    beq 3f
    b 2f
1:  STR r0, p_bak
    bl sum_file
    STR r0, t_prior
    bl known
    cmp r0, #0
    beq 2f
    ldr r1, [r6, #V_SIZE]
    str r1, [r6, #V_OLDSIZE]
    ldr r1, [r6, #V_SUM]
    str r1, [r6, #V_OLDSUM]
    b 3f
2:  movs r0, #2
3:  pop {r7}
    pop {r3}
    bx r3
.ltorg

@ r0 = path of a verified file -> r0 = 1 if the internal file is empty or a strict prefix of it, byte for byte. The bytes
@ read must add up to the directory's size, so a file whose reading stops early is not taken for a short one.
prefix_of:
    push {r5, r7, lr}
    sub sp, #8                      @ [sp] bytes of this chunk, then the answer; [sp,#4] bytes so far
    adds r7, r0, #0
    str r4, [r6, #DIRSIZE]
    bl require_dst_absent
    movs r1, #0
    str r1, [sp, #4]
    adds r0, r7, #0
    FCALL OPEN
    cmp r0, r4
    beq prefix_no
    adds r7, r0, #0
    STR r0, p_dst
    movs r1, #0
    FCALL OPEN
    cmp r0, r4
    beq prefix_close
    adds r5, r0, #0
prefix_chunk:
    adds r0, r5, #0
    ldr r1, =IO
    adds r1, r1, r6
    ldr r2, =256
    FCALL READ
    str r0, [sp]
    cmp r0, #0
    blt prefix_bad
    beq prefix_eof
    adds r2, r0, #0
    adds r0, r7, #0
    ldr r1, =IO+256
    adds r1, r1, r6
    FCALL READ
    ldr r2, [sp]
    cmp r0, r2
    bne prefix_bad
    ldr r0, [sp, #4]
    adds r0, r0, r2
    str r0, [sp, #4]
    ldr r0, =IO
    adds r0, r0, r6
    ldr r1, =IO+256
    adds r1, r1, r6
1:  subs r2, #1
    ldrb r3, [r0, r2]
    ldrb r4, [r1, r2]
    cmp r3, r4
    bne prefix_bad
    cmp r2, #0
    bne 1b
    b prefix_chunk
prefix_eof:
    ldr r0, [sp, #4]
    ldr r1, [r6, #DIRSIZE]
    cmp r0, r1
    bne prefix_bad
    adds r0, r7, #0                 @ strict: the whole file goes on
    ldr r1, =IO+256
    adds r1, r1, r6
    movs r2, #1
    FCALL READ
    cmp r0, #1
    bne prefix_bad
    str r0, [sp]
    b 2f
prefix_bad:
    movs r0, #0
    str r0, [sp]
2:  movs r4, #0
    mvns r4, r4
    adds r0, r5, #0
    FCALL CLOSE
    cmp r0, #0
    beq 3f
prefix_close:
    movs r0, #0
    str r0, [sp]
3:  adds r0, r7, #0
    FCALL CLOSE
    cmp r0, #0
    bne prefix_no
    ldr r0, [sp]
    b 4f
prefix_no:
    movs r0, #0
4:  add sp, #8
    pop {r5, r7}
    pop {r3}
    bx r3
.ltorg
.endif

loader_matches:                     @ r0 = 0 if the running firmware is one of the accepted Koma images
    push {r4, lr}
    STR r1, t_image
0:  ldmia r1!, {r0, r4}             @ {address, byte count, words}..., 0, 0
    cmp r0, #0
    beq 2f
    adds r4, r4, r0
1:  ldmia r0!, {r2}
    ldmia r1!, {r3}
    cmp r2, r3
    bne 4f
    cmp r0, r4
    blo 1b
    b 0b
2:  STR r1, t_tag
    @ {tag word}..., 0: the accepted images differ only there
    ldr r2, =TAG_WORD
    ldr r2, [r2]
3:  ldr r3, [r1]
    adds r1, #4
    cmp r3, #0
    beq 4f
    cmp r2, r3
    bne 3b
    movs r0, #0
    b 5f
4:  movs r0, #1
5:  pop {r4}
    pop {r3}
    bx r3
.ltorg
.endif

main:
    push {r7, lr}
.ifdef ONE_SHOT
    movs r0, #0
    str r0, [r6, #CHECK_SELF]
    bl loader_matches
    cmp r0, #0
    bne once_abort
    STR r0, p_card
    STR r1, n_log
    bl require_absent
    cmp r0, #0
    beq fresh_card
once_abort:
    pop {r7}
    pop {r3}
    bx r3
fresh_card:
.endif
    STR r0, s_head
    bl puts
    ldr r1, =IROM_MOUNTED
    ldrb r1, [r1]
    str r1, [r6, #V_MOUNTED]
    STR r0, k_mounted
    bl kvd
    ldr r1, =IROM_STATUS
    ldrb r1, [r1]
    STR r0, k_iromst
    bl kvd
    ldr r1, =BOOT_MODE
    ldrb r1, [r1]
    STR r0, k_bootmode
    bl kvd
    ldr r1, =IROM_D1
    ldrb r1, [r1]
    STR r0, k_d1
    bl kvd
    ldr r0, [r6, #V_MOUNTED]
    cmp r0, #0
    bne 1f
    movs r0, #0                     @ as 0xb60bc (COPY TO CARD): /IROM not mounted -> 0x49384(0)
    FCALL IROM_MOUNT
    adds r1, r0, #0
    STR r0, k_mountrc
    bl kvh
    ldr r1, =IROM_MOUNTED
    ldrb r1, [r1]
    str r1, [r6, #V_MOUNTED]
    STR r0, k_mounted2
    bl kvd
    ldr r1, =IROM_STATUS
    ldrb r1, [r1]
    STR r0, k_iromst2
    bl kvd
    ldr r1, =IROM_D1
    ldrb r1, [r1]
    STR r0, k_d1b
    bl kvd
1:  STR r0, p_ls
    bl exists
    cmp r0, #0
    beq 1f
.ifdef ONE_SHOT
    b ambiguous_mode
.else
    b m_list
.endif
1:  STR r0, p_card
    STR r1, n_ls
    bl require_absent
    cmp r0, #0
    bne ambiguous_mode
    STR r0, p_rm
    bl exists
    cmp r0, #0
    beq 1f
.ifdef INSTALL_ONLY
    b ambiguous_mode
.else
    @ Never interpret a forgotten marker on an upgrade card as removal.
    STR r0, p_src
    bl exists
    cmp r0, #0
    bne ambiguous_mode
    STR r0, p_card
    STR r1, n_src
    bl require_absent
    cmp r0, #0
    bne ambiguous_mode
    @ Removal requires an explicitly empty marker and a clean read/close.
    STR r0, p_rm
    movs r1, #0
    FCALL OPEN
    cmp r0, r4
    beq ambiguous_mode
    movs r7, r0
    ldr r1, =IO
    adds r1, r1, r6
    movs r2, #1
    FCALL READ
    str r0, [r6, #V_TMP]
    movs r0, r7
    FCALL CLOSE
    ldr r1, [r6, #V_TMP]
    orrs r0, r1
    bne ambiguous_mode
    b m_rm
.endif
1:  STR r0, p_card
    STR r1, n_rm
    bl require_absent
    cmp r0, #0
.ifndef REMOVE_ONLY
    beq m_inst
.endif
ambiguous_mode:
    STR r0, r_modefail
    b m_res
m_inst:
    STR r0, k_mode
    STR r1, v_install
    bl kvs
    ldr r0, [r6, #V_MOUNTED]
    cmp r0, #1
    beq 1f
    b m_unmounted
1:  STR r0, p_src
    bl sum_file
    str r0, [r6, #V_PRESENT]
    STR r0, ks_src
    bl logsum
    ldr r0, [r6, #V_PRESENT]
    cmp r0, #0
    bne 2f
    STR r0, r_nosrc
    b m_res
2:  ldr r0, [r6, #V_VALID]
    cmp r0, #0
.ifdef ONE_SHOT
    beq wrong_package
    STR r0, t_new
    bl known
    cmp r0, #0
    bne 3f
wrong_package:
.else
    bne 3f
.endif
    STR r0, r_badsrc
    b m_res
3:  ldr r0, [r6, #V_SIZE]
    str r0, [r6, #V_SRCSIZE]
    ldr r0, [r6, #V_SUM]
    str r0, [r6, #V_SRCSUM]
    STR r0, p_dst
    bl sum_file
    str r0, [r6, #V_PRESENT]
    STR r0, ks_dstb
    bl logsum
    bl matches
    cmp r0, #0
    beq 4f
    cmp r0, #1
    beq 1f
    STR r0, r_verifyfail
    b m_res
1:
.ifdef ONE_SHOT
    bl retire
    cmp r0, #0
    bne disarm_error
.endif
    STR r0, r_same
    b m_res
4:
.ifdef ONE_SHOT
    @ Only a known earlier release is replaced, or what an interrupted installation left.
.ifdef INSTALL_ONLY
    movs r0, #0
    str r0, [r6, #RECOVER]
.endif
    ldr r0, [r6, #V_PRESENT]
    cmp r0, #0
    beq backup_allowed
    STR r0, t_prior
    bl known
    cmp r0, #0
    bne backup_allowed
.ifdef INSTALL_ONLY
    bl card_backup
    str r0, [r6, #CARDBAK]
    STR r0, p_src
    bl prefix_of
    cmp r0, #0
    beq 1f
    ldr r0, [r6, #CARDBAK]
    cmp r0, #2
    bne interrupted
    STR r0, r_backupfail
    b m_res
1:  ldr r0, [r6, #CARDBAK]
    cmp r0, #1
    bne unknown_prior
    STR r0, p_bak
    bl prefix_of
    cmp r0, #0
    beq unknown_prior
interrupted:
    ldr r0, [r6, #CARDBAK]
    str r0, [r6, #V_BACKED]         @ with a backup on the card a failed copy still restores it
    movs r0, #1
    str r0, [r6, #RECOVER]
    b disarm
.endif
unknown_prior:
    STR r0, r_unknown
    b m_res
disarm_error:
    STR r0, r_armed
    b m_res
backup_allowed:
.endif
    bl backup_current
    cmp r0, #0
    beq 5f
    STR r0, r_backupfail
    b m_res
5:
.ifdef INSTALL_ONLY
    ldr r0, [r6, #V_PRESENT]        @ nothing inside, but the previous release is on the card: also an interruption
    cmp r0, #0
    bne disarm
    bl card_backup
    cmp r0, #1
    bne disarm
    str r0, [r6, #V_BACKED]
    str r0, [r6, #RECOVER]
disarm:
.endif
.ifdef ONE_SHOT
    bl retire
    cmp r0, #0
    bne disarm_error
.endif
    ldr r0, [r6, #V_BACKED]
.ifdef INSTALL_ONLY
    ldr r1, [r6, #RECOVER]
    orrs r0, r1
.endif
    cmp r0, #0
    beq 6f
    bl clear_dst
    cmp r0, #0
    beq 6f
    STR r0, r_rmfail
    b m_res
6:  STR r0, p_src
    STR r1, p_dst
    bl copyf
    adds r7, r0, #0
    adds r1, r0, #0
    STR r0, k_copy
    bl kvd
    STR r0, p_dst
    bl sum_file
    STR r0, ks_dst
    bl logsum
    cmp r7, #0
    bne 7f
    bl matches
    cmp r0, #1
    bne 7f
.ifdef INSTALL_ONLY
    ldr r0, [r6, #RECOVER]
    cmp r0, #0
    beq 1f
    STR r0, r_recovered
    b m_res
1:
.endif
    STR r0, r_installed
    b m_res
7:  cmp r7, #1                     @ no source / no destination: nothing created
    beq 8f
    cmp r7, #2
    beq 8f
    bl clear_dst
    cmp r0, #0
    beq 8f
    STR r0, r_cleanupfail
    b m_res
8:  ldr r0, [r6, #V_BACKED]
    cmp r0, #0
    bne 9f
    STR r0, r_verifyfail
    b m_res
9:  STR r0, p_bak
    STR r1, p_dst
    bl copyf
    cmp r0, #0
    bne rollback_failed
    STR r0, p_dst
    bl sum_file
    bl matches_old
    cmp r0, #1
    bne rollback_failed
    STR r0, r_restored
    b m_res
rollback_failed:
    STR r0, r_restorefail
    b m_res
.ltorg
m_rm:
    STR r0, k_mode
    STR r1, v_remove
    bl kvs
    ldr r0, [r6, #V_MOUNTED]
    cmp r0, #1
    bne m_unmounted
    STR r0, p_dst
    bl exists
    cmp r0, #0
    bne 1f
    bl require_dst_absent
    cmp r0, #0
    bne 2f
.ifdef REMOVE_ONLY
    bl retire
    cmp r0, #0
    bne rm_disarm_failed
.endif
    STR r0, r_absent
    b m_res
1:  STR r0, p_dst
    bl sum_file
    str r0, [r6, #V_PRESENT]
    cmp r0, #1
    bne rm_no_backup
.ifdef REMOVE_ONLY
    @ Only a known release is removed. backup_current also validates the file and compares all bytes.
    STR r0, t_known
    bl known
    cmp r0, #0
    bne rm_known
rm_unknown:
    STR r0, r_unknown
    b m_res
rm_disarm_failed:
    STR r0, r_armed
    b m_res
rm_known:
.endif
    bl backup_current
    cmp r0, #0
    bne rm_no_backup
    ldr r0, [r6, #V_BACKED]
    cmp r0, #1
    beq 3f
rm_no_backup:
    STR r0, r_backupfail
    b m_res
3:
.ifdef REMOVE_ONLY
    bl retire
    cmp r0, #0
    bne rm_disarm_failed
.endif
    STR r0, p_dst
    FCALL REMOVE
    movs r7, r0
    adds r1, r0, #0
    STR r0, k_rmrc
    bl kvh
    cmp r7, #0
    bne 2f
    STR r0, p_dst
    bl exists
    cmp r0, #0
    bne 2f
    bl require_dst_absent
    cmp r0, #0
    bne 2f
    STR r0, r_removed
    b m_res
2:  STR r0, r_rmfail
    b m_res
m_list:
    STR r0, k_mode
    STR r1, v_list
    bl kvs
    ldr r0, [r6, #V_MOUNTED]
    cmp r0, #1
    bne m_unmounted
    STR r0, r_listed
    b m_res
m_unmounted:
    STR r0, r_unmounted
m_res:
    adds r1, r0, #0
    STR r0, k_result
    bl kvs
    ldr r0, [r6, #V_MOUNTED]
    cmp r0, #1
    bne 1f
    bl list_irom
1:  STR r0, s_end
    bl puts
    STR r0, p_log
    bl write_log
    pop {r7}
    pop {r3}
    bx r3
.ltorg
"""

DATA = {
    "s_head": "koma=irominstall\nversion=4\n",
    "s_end": "end=1\n",
    "s_dir": " dir=1",
    "k_mounted": "mounted=",
    "k_iromst": "irom_status=",
    "k_bootmode": "boot_mode_1b9866=",
    "k_d1": "irom_d1=",
    "k_mountrc": "mount_rc=",
    "k_mounted2": "mounted_after=",
    "k_iromst2": "irom_status_after=",
    "k_d1b": "irom_d1_after=",
    "k_mode": "mode=",
    "k_copy": "copy_rc=",
    "k_rmrc": "remove_rc=",
    "k_result": "result=",
    "k_irom": "irom=",
    "k_size": " size=",
    "ks_src": ["src_size=", "src_sum=", "src_valid="],
    "ks_dstb": ["dst_before_size=", "dst_before_sum=", "dst_before_valid="],
    "ks_dst": ["dst_size=", "dst_sum=", "dst_valid="],
    "v_install": "install",
    "v_remove": "remove",
    "v_list": "list",
    "r_nosrc": "nosrc",
    "r_badsrc": "badsrc",
    "r_same": "same",
    "r_installed": "installed",
    "p_bak": "/ATA1/KOMABAK.BIN",
    "r_backupfail": "backup_fail",
    "r_cleanupfail": "cleanup_fail",
    "r_restored": "restored",
    "r_restorefail": "restore_fail",
    "r_verifyfail": "verify_fail",
    "r_absent": "absent",
    "r_removed": "removed",
    "r_rmfail": "remove_fail",
    "r_listed": "listed",
    "r_unmounted": "unmounted",
    "p_src": "/ATA1/KOMAPKG.BIN",
    "p_dst": "/IROM/GRMOD.BIN",
    "p_rm": "/ATA1/KOMARM.TXT",
    "p_ls": "/ATA1/KOMALS.TXT",
    "p_card": "/ATA1",
    "n_ls": "komals  txt",
    "n_rm": "komarm  txt",
    "n_src": "komapkg bin",
    "n_dst": "grmod   bin",
    "n_bak": "komabak bin",
    "r_modefail": "mode_fail",
    "p_log": "/ATA1/IROMINST.TXT",
    "p_irom": "/IROM",
}


ONCE_DATA = {**DATA, "s_head": "koma=once\nversion=1\n", "p_self": "/ATA1/GRMOD.BIN", "n_log": "irominsttxt",
             "r_unknown": "unknown_prior", "r_armed": "retire_fail"}

# Releases that may be on the internal storage: name -> (size, GRMOD checksum, sha256).
RELEASES = {
    "koma04w": (58_092, 0xA4092853, "b22de5100314319de2362daf6c90fb532057f80b3ff7f24a6182fe23cf4e7427"),
    "koma-1.0.0": (61_784, 0xA1B81F2A, "dd67a69ec0de60997cc741351261b611a90142e09b9b1815ea3f8a315a0840c6"),
}

# Accepted firmware images: tag -> sha256. They are the same bytes except for the end of the tag, at TAG_WORD.
IMAGES = {
    "240K1.0": loader.KOMA10_SHA256,
    "240K2": "75425a70810f3c7b51554bb2941be30116f3f074e8e30afdbbda778095fa9680",
}
TAG_WORD = 0x11257C
CONSTS["TAG_WORD"] = TAG_WORD
DRIVER_STATE = range(0x5753C, 0x57558, 4)       # words the SDHC driver writes while the camera runs


def image_words(stock: bytes) -> dict[int, bytes]:
    """{address: word} of every instruction or data word the accepted images change, TAG_WORD and driver state excepted.
    Unchanged words are not compared: stock RAM holds data that a running camera modifies."""
    koma, base = loader.build_koma10(stock), loader.LOAD - loader.HEADER_SIZE
    return {base + o: koma[o:o + 4] for o in range(loader.HEADER_SIZE, len(stock), 4)
            if koma[o:o + 4] != stock[o:o + 4] and base + o != TAG_WORD and base + o not in DRIVER_STATE}


def identity(package: bytes) -> tuple[int, int]:
    """(size, GRMOD checksum) of a valid package."""
    info = grmod.parse_module(package)
    if not info["ok"]:
        raise ValueError("not a valid package")
    return len(package), int.from_bytes(package[16:20], "big")


def _tables(package: bytes, stock: bytes) -> str:
    # The image words are stored in runs, so that relocated Ricoh code in them is one stretch and ships as a stock copy in
    # the release delta.
    def words(label, values):
        return f"{label}:\n" + "".join(f"    .word {v:#x}\n" for v in values) + "    .word 0\n"
    new, prior = identity(package), [v for r in RELEASES.values() for v in r[:2]]
    runs: list[list[int]] = []
    for a, w in image_words(stock).items():
        if not runs or a != runs[-1][0] + runs[-1][1]:
            runs.append([a, 0])
        runs[-1][1] += 4
        runs[-1].append(int.from_bytes(w, "big"))
    tags = [int.from_bytes(t.encode().ljust(8, b"\0")[4:], "big") for t in IMAGES]
    return ".p2align 2\n" + words("t_new", new) + words("t_prior", prior) + words("t_known", [*new, *prior]) + \
        words("t_image", [v for run in runs for v in run]) + words("t_tag", tags) + "module_end:\n"


def _data_block(data):
    out = [".p2align 2", "pow10:"] + [f"    .word {10 ** i}" for i in range(9, -1, -1)] + ["    .word 0"]
    for k, v in data.items():
        out.append(f"{k}:")
        out += ["    .asciz " + json.dumps(s) for s in (v if isinstance(v, list) else [v])]
    return "\n".join(out) + "\n"


def _expand(src):
    """`FCALL NAME` -> call the firmware function; `STR rX, label` -> address of a body label; then the constants."""
    src = re.sub(r"^([ \t]*(?:\w+:)?)[ \t]*FCALL (\w+)[ \t]*$",
                 lambda m: f"{m[1]}    ldr r3, ={CONSTS[m[2]] | 1:#x}\n    bl via", src, flags=re.M)
    src = re.sub(r"^([ \t]*(?:\w+:)?)[ \t]*STR (r\d), (\w+)[ \t]*$",
                 lambda m: f"{m[1]}    ldr {m[2]}, =({m[3]} - body0)\n    adds {m[2]}, {m[2]}, r5", src, flags=re.M)
    for k in sorted(CONSTS, key=len, reverse=True):
        src = re.sub(rf"(?<![\w.]){k}(?!\w)", f"{CONSTS[k]:#x}", src)
    return src


def _build(data, head="", tail="") -> bytes:
    code, syms, _ = assemble(head + _expand(ENTRY + LIB + INSTALL) + _data_block(data) + tail)
    assert syms["entry"] == 0 and syms["body0"] == 0
    return grmod.pack_module(code, 0)


def build() -> bytes:
    return _build(DATA)


def _one_shot(mode: str, name: str, package: bytes, stock: bytes | None, more=()) -> bytes:
    data = {**ONCE_DATA, **dict(more), "s_head": f"koma={name}\nversion=1\n"}
    return _build(data, f".set ONE_SHOT, 1\n.set {mode}, 1\n", _tables(package, stock or fw.stock()))


def build_once(package: bytes, stock: bytes | None = None) -> bytes:
    return _one_shot("INSTALL_ONLY", "once", package, stock, {"r_recovered": "recovered"})


def build_remove(package: bytes, stock: bytes | None = None) -> bytes:
    return _one_shot("REMOVE_ONLY", "remove", package, stock)
