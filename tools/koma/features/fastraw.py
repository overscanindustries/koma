"""fastraw: faster RAW (DNG) saving. A word-at-a-time 16 -> 12-bit packer replaces the byte loop of 0xde6d8.

0xde6d8 (ARM, reached through the veneer 0x174b3c from 0x68cf0 when the pack mode [r4+1] == 2) packs every RAW row
into the DNG's 12-bit format: for each pair of big-endian 16-bit pixels it writes the top 12 bits of each as 3 bytes.
Its inner loop 0xde83c..0xde884 does one pair per pass with byte loads and stores, about 25 instructions per pair,
for ~7.2 M pixels a shot. That is most of the 7-14 s a RAW + JPEG shot takes; the SD bus (4-bit DMA, 24 MHz) is not
the bottleneck.

The loop runs 0xde818..0xde894 and leaves to 0xde898. On entry: r0 rows, r1 source bytes per row, r2 source bytes to
skip after each row, r4 source, r5 destination. r3, r6-r8, ip and lr are free (0xde6d8 saved r4-r8 and lr).
Two records divert it:

  0xde818  cmp r0, #0       -> ldr pc, [pc, #-4]       (DATA)
  0xde81c  movhi r6, #0xf0  -> address of `fastraw`    (PTR, ARM: no +1)

`fastraw` repeats the stock tests and exits with `ldr pc, =0xde898`. Fast path: when source and destination are
word-aligned and >= 16 source bytes are left in the row, 4 words in (8 pixels) -> 3 words out. Otherwise one pair
exactly as the stock loop (ldrb/strb, any alignment), which also handles a row tail and r1 not a multiple of 4
(stock: ceil(r1 / 4) pairs per row). Output, r4 and r5 at exit equal the stock loop's (unit test: every row length
0..40, all four source and destination alignments, skips, full frames). At exit r0 is 0 (stock: rows) and r3, r6-r8,
ip hold other values: 0xde898 calls 0x2892c (through veneer 0x175040), which takes no argument and returns a new r0,
then 0x28920 with r1 from the stack; nothing after the loop reads r3, r6-r8 or ip before 0xde6d8 restores r4-r8.
r9 and r10 are used and saved.

About 2.9x fewer instructions for the packing. On a GR DIGITAL (2.40, Koma 1.0.0 with this same routine spliced in),
RAW + JPEG Fine 3:2 took 2-4 s per shot against 7-14 s with the stock loop on the same card (control shots with the
module off); every DNG was the expected 10,850,136 bytes and opened clean. Not yet tried on the camera: 4:3, RAW +
Normal / N640, continuous, bracketing, long exposures with noise reduction.

Not a Hook (0xde818 is ARM code, not a Thumb BL). The site runs only while a RAW file is written, never during boot or
install, so the records are not early sites.
"""
from __future__ import annotations

from .. import firmware as fw
from ..feature import Check, Feature, Patch, Pointer

NAME = "fastraw"
VERSION = "1.0"
SUMMARY = "faster RAW saving: word-at-a-time 16->12-bit DNG packer (0xde818), byte-identical output"
OPTIONS = {}

SITE, PTR = 0xDE818, 0xDE81C
LOOP_END, EXIT = 0xDE898, 0xDE898
LDR_PC = bytes.fromhex("e51ff004")          # ldr pc, [pc, #-4]  (ARM, big-endian): pc <- word at SITE + 4

SRC = f"""
.p2align 2
.arm
@ Entered with ldr pc from 0xde818 (ARM state). r0 rows, r1 source bytes per row, r2 skip, r4 src, r5 dst.
fastraw:
    cmp     r0, #0
    beq     9f                  @ stock: rows == 0 -> nothing
    push    {{r9, r10}}
1:  movs    ip, r1              @ source bytes left in this row
    beq     4f
2:  tst     r4, #3
    bne     3f
    tst     r5, #3
    bne     3f
    cmp     ip, #16
    blo     3f
fast:                           @ 4 words in (8 pixels) -> 3 words out
    ldmia   r4!, {{r6, r7, r8, r9}}
    mov     r10, r6, lsl #16
    mov     r6, r6, lsr #20
    mov     r10, r10, lsr #20
    orr     r6, r10, r6, lsl #12    @ X0 = p0>>4 : p1>>4 (24 bits)
    mov     r10, r7, lsl #16
    mov     r7, r7, lsr #20
    mov     r10, r10, lsr #20
    orr     r7, r10, r7, lsl #12    @ X1
    mov     r10, r8, lsl #16
    mov     r8, r8, lsr #20
    mov     r10, r10, lsr #20
    orr     r8, r10, r8, lsl #12    @ X2
    mov     r10, r9, lsl #16
    mov     r9, r9, lsr #20
    mov     r10, r10, lsr #20
    orr     r9, r10, r9, lsl #12    @ X3
    mov     r6, r6, lsl #8
    orr     r6, r6, r7, lsr #16     @ X0<<8  | X1>>16
    mov     r7, r7, lsl #16
    orr     r7, r7, r8, lsr #8      @ X1<<16 | X2>>8
    orr     r8, r9, r8, lsl #24     @ X2<<24 | X3
    stmia   r5!, {{r6, r7, r8}}
    sub     ip, ip, #16
    cmp     ip, #16
    bhs     fast
    cmp     ip, #0
    beq     4f
3:                              @ one pair, exactly the stock byte loop
    ldrb    r6, [r4]
    strb    r6, [r5]
    ldrb    r6, [r4, #1]
    ldrb    r7, [r4, #2]
    and     r6, r6, #0xf0
    orr     r6, r6, r7, lsr #4
    strb    r6, [r5, #1]
    ldrb    r6, [r4, #3]
    mov     r7, r7, lsl #4
    orr     r7, r7, r6, lsr #4
    strb    r7, [r5, #2]
    add     r4, r4, #4
    add     r5, r5, #3
    subs    ip, ip, #4
    bhi     2b                      @ stock: ceil(r1 / 4) pairs per row
4:  add     r4, r4, r2
    subs    r0, r0, #1
    bne     1b
    pop     {{r9, r10}}
9:  ldr     pc, ={EXIT:#x}
.ltorg
.p2align 2
.thumb
"""


def make(opts):
    return Feature(
        name=NAME, version=VERSION, summary=SUMMARY, options=opts, source=SRC,
        patches=[Patch(SITE, fw.ram(SITE, 4), LDR_PC, "0xde818 cmp r0,#0 -> ldr pc,[pc,#-4] (into fastraw)")],
        pointers=[Pointer(PTR, fw.ram(PTR, 4), "fastraw", thumb=False,
                          why="0xde81c movhi r6,#0xf0 -> fastraw (ARM); the loop's own tests run in fastraw")],
        checks=[Check(0xDE820, fw.ram(0xDE820, LOOP_END - 0xDE820),
                      "rest of the stock byte loop 0xde820..0xde898 (what fastraw replaces, unchanged)"),
                Check(EXIT, fw.ram(EXIT, 8), "0xde898 bl 0x175040 (-> 0x2892c, no argument); ldrb r1, [sp, #0x18]")])
