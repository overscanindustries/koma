"""widefs_init: apply widefs and mount the SDHC card at boot. Transient (freed after install).

Runs once from the installer, after every before-byte check passed. Does nothing unless the firmware has the Koma SDHC
driver (SIGNATURE) and an SDHC card is in (FLAG == 2). Then: FS semaphore -> IRQ/FIQ off -> write every widefs row ->
IRQ on -> remount /IROM (its drive struct still holds byte positions) -> FS_WIDE_OK := 1 -> mount the card -> release
-> drive status bytes and the DCF rescan, as the stock FORMAT path 0x138b76 does after its own remount -> /ATA1/WIDEFS.TXT.

It must run before every init that opens a file on the card (clockkeep, settingsio, telemetry).
"""
from __future__ import annotations

from ..feature import Feature
from . import widefs as W

NAME = "widefs_init"
SUMMARY = "apply widefs and mount the SDHC card at boot, before any other init opens a card file"
OPTIONS = {"always": "off (default) | on: skip the SDHC card test (emulator proofs)",
           "log": "on (default) | off: no /ATA1/WIDEFS.TXT"}

# The SDHC driver's two lockout BLs (mount guard, format guard). They exist only in a firmware with that driver. The
# photo tag slot 0x112578 is not used: it differs per firmware build and fwtag rewrites it.
SIGNATURE = [(0xB3970, bytes.fromhex("f7a3fd8b")), (0xB26E8, bytes.fromhex("f7a4feeb"))]

SRC = r"""
@ ======================================================================== widefs_init (transient)
@ r0 = service table, r1 = body base. Inert unless the firmware has the SDHC driver and an SDHC card is in, or always=on. Returns nothing useful.
wi_init:
    push {r4, r5, r6, r7, lr}
    movs r7, r0
    ldr r4, =wi_sig             @ SDHC driver signature: {u32 addr, u32 len, bytes[pad4]}..., u32 0
wi_s:
    ldr r5, [r4, #0]
    cmp r5, #0
    beq wi_s_ok
    ldr r6, [r4, #4]
    adds r4, #8
    movs r2, #0
wi_sc:
    ldrb r0, [r5, r2]
    ldrb r1, [r4, r2]
    cmp r0, r1
    bne wi_out0
    adds r2, #1
    cmp r2, r6
    blo wi_sc
    adds r6, #3
    lsrs r6, r6, #2
    lsls r6, r6, #2
    adds r4, r4, r6
    b wi_s
wi_out0:
    b wi_out
wi_s_ok:
    ldr r0, =FS_WIDE_OK
    ldr r0, [r0, #0]
    cmp r0, #0
    bne wi_out0                 @ already live (a second install): nothing to do
    ldr r0, =FLAG
    ldr r0, [r0, #0]
    cmp r0, #2
    beq wi_go
    ldr r0, =ALWAYS
    cmp r0, #0
    beq wi_out0                 @ no SDHC card: stock FS untouched
wi_go:
    ldr r0, =0x2bce14
    ldr r0, [r0, #0]            @ open files (max 2): an open handle would keep byte positions -> stay inert
    cmp r0, #0
    bne wi_out0
    @ ---- range pass: every BL handler within +-4 MB of its site (pool address is only known now)
    ldr r4, =wi_tab
wi_r:
    ldr r5, [r4, #0]
    cmp r5, #0
    beq wi_r_ok
    ldrh r6, [r4, #4]
    ldrh r0, [r4, #6]
    adds r4, #8
    cmp r0, #1
    bne wi_r_d
    ldr r0, [r4, #0]
    adds r1, r5, #4
    subs r0, r0, r1
    ldr r1, =0x400000
    adds r0, r0, r1
    lsrs r0, r0, #23
    bne wi_out0
    adds r4, #4
    b wi_r
wi_r_d:
    adds r6, #3
    lsrs r6, r6, #2
    lsls r6, r6, #2
    adds r4, r4, r6
    b wi_r
wi_r_ok:
    @ ---- FS semaphore (0x55950's): no task is inside the FAT layer while positions change unit
    ldr r0, =0x2bce14
    ldr r0, [r0, #4]
    movs r1, #0
    mvns r1, r1
    ldr r3, =0x5d979
    bl wi_call
    ldr r3, [r7, #0x28]         @ irq_set (ARM)
    movs r0, #0xc0
    bl wi_call
    ldr r1, =wi_mask
    str r0, [r1, #0]
    ldr r4, =wi_tab
wi_a:
    ldr r5, [r4, #0]
    cmp r5, #0
    beq wi_a_done
    ldrh r6, [r4, #4]
    ldrh r0, [r4, #6]
    adds r4, #8
    cmp r0, #1
    beq wi_a_bl
    movs r2, #0
wi_ad:
    ldrb r0, [r4, r2]
    strb r0, [r5, r2]
    adds r2, #1
    cmp r2, r6
    blo wi_ad
    adds r6, #3
    lsrs r6, r6, #2
    lsls r6, r6, #2
    adds r4, r4, r6
    b wi_a
wi_a_bl:
    ldr r0, [r4, #0]
    adds r1, r5, #4
    subs r0, r0, r1             @ displacement
    asrs r1, r0, #12
    ldr r2, =0x7ff
    ands r1, r2
    ldr r3, =0xf000
    orrs r1, r3
    strh r1, [r5, #0]
    asrs r1, r0, #1
    ands r1, r2
    ldr r3, =0xf800
    orrs r1, r3
    strh r1, [r5, #2]
    adds r4, #4
    b wi_a
wi_a_done:
    ldr r1, =wi_mask
    ldr r0, [r1, #0]
    ldr r3, [r7, #0x28]
    bl wi_call                  @ IRQ/FIQ mask restored
    @ ---- remount /IROM under the semaphore (b8090 = 0x55950's body): every field recomputed in sectors
    ldr r0, =s_irom
    movs r1, #5
    ldr r3, =0xb8091
    bl wi_call
    movs r5, r0
    @ ---- lift the firmware's lockout, mount the card
    ldr r0, =FS_WIDE_OK
    movs r1, #1
    str r1, [r0, #0]
    ldr r0, =s_ata1
    movs r1, #5
    ldr r3, =0xb8091
    bl wi_call
    movs r4, r0
    ldr r0, =0x2bce14
    ldr r0, [r0, #4]
    ldr r3, =0x5d9a5
    bl wi_call                  @ semaphore released
    @ ---- status bytes, as 0x55950 / 0x49384 set them
    cmp r5, #0
    beq wi_i_ok
    ldr r0, =0x1fb200
    movs r1, #0
    strb r1, [r0, #0]
    movs r0, #0
    movs r1, #3
    movs r2, #2
    ldr r3, =0x491dd
    bl wi_call
wi_i_ok:
    cmp r4, #0
    bne wi_c_fail
    ldr r0, =0x2bce20
    movs r1, #1
    str r1, [r0, #0]
    ldr r0, =0x1b9915           @ drive 1 status := 0 directly: 0x491dc refuses any change while it is 2 (0x49278),
    movs r1, #0                 @ and 2 is what the boot's refused mount left. 0 = what a stock mount sets.
    strb r1, [r0, #0]
    movs r0, #1
    movs r1, #1
    movs r2, #2
    ldr r3, =0x491dd
    bl wi_call
    @ ---- DCF state, as 0x138b76 after its remount
    ldr r3, =0x49637
    bl wi_call
    cmp r0, #1
    bne wi_d_other
    ldr r3, =0x4ab1d
    bl wi_call
    cmp r0, #0
    bne wi_log
    movs r0, #1
    movs r1, #0
    ldr r3, =0x4765d
    bl wi_call
    cmp r0, #0
    bne wi_log
    movs r0, #0
    ldr r3, =0x47b4f
    bl wi_call
    b wi_log
wi_d_other:
    movs r0, #1
    movs r1, #1
    ldr r3, =0x4765d
    bl wi_call
    cmp r0, #0
    bne wi_log
    movs r0, #1
    ldr r3, =0x47b4f
    bl wi_call
    b wi_log
wi_log:
    movs r0, r5
    bl wi_writelog
    b wi_out
wi_c_fail:
    movs r0, #1
    movs r1, #3
    movs r2, #2
    ldr r3, =0x491dd
    bl wi_call
wi_out:
    pop {r4, r5, r6, r7}
    pop {r3}
    bx r3
wi_call:
    bx r3

@ /ATA1/WIDEFS.TXT (blind check on a camera without a screen): written once per boot, only after the card mounted.
@ r0 = /IROM remount result. Text: header, then 'NAME  =XXXXXXXX' lines (hex), 'END'.
wi_writelog:
    push {r4, r5, r6, lr}
    ldr r1, =wi_iromr
    str r0, [r1, #0]
    ldr r4, =wl_addr
    ldr r5, =wl_text + 16 + 7
    movs r6, #13
wl_f:
    ldr r0, [r4, #0]
    ldr r0, [r0, #0]
    movs r1, r5
    bl wl_hex8
    adds r4, #4
    adds r5, #16
    subs r6, #1
    bne wl_f
    ldr r0, =wl_path
    ldr r3, =0x55d81            @ remove the previous record (result ignored)
    bl wi_call
    ldr r0, =wl_path
    movs r1, #0x80
    lsls r1, r1, #2             @ 0x200: create
    ldr r3, =0x55dc1
    bl wi_call
    movs r4, r0
    lsrs r0, r0, #31
    bne wl_out
    movs r0, r4
    ldr r1, =wl_text
    ldr r2, =228
    ldr r3, =0x560ed
    bl wi_call
    movs r0, r4
    ldr r3, =0x55f0d
    bl wi_call
wl_out:
    pop {r4, r5, r6}
    pop {r3}
    bx r3
wl_hex8:                        @ r0 value -> 8 hex digits at r1 (clobbers r0-r3)
    movs r2, #28
wl_h1:
    movs r3, r0
    lsrs r3, r2
    lsls r3, r3, #28
    lsrs r3, r3, #28
    cmp r3, #10
    blo wl_h2
    adds r3, #7
wl_h2:
    adds r3, #48
    strb r3, [r1, #0]
    adds r1, #1
    subs r2, #4
    bpl wl_h1
    bx lr
.ltorg
.p2align 2
wi_iromr:
    .word 0
wl_addr:
    .word wi_iromr
    .word FLAGW
    .word REALW
    .word 0x2dfec4
    .word 0x2dfef0
    .word 0x2dfec8
    .word 0x2dff10
    .word 0x2dfea0
    .word 0x2dfeac
    .word 0x2dfedc
    .word 0x2dff20
    .word 0x2dff24
    .word 0x2358dc
wl_path:
    .asciz "/ATA1/WIDEFS.TXT"
.p2align 2
wl_text:
    .ascii "KOMA WIDEFS V02\nIROMR =--------\nFLAG  =--------\nREAL  =--------\nCLUS  =--------\nFREE  =--------\nCBYTKB=--------\nFATSZ =--------\nPART  =--------\nDATA  =--------\nHINT  =--------\nFSFREE=--------\nFSNEXT=--------\nTICK  =--------\nEND\n"
.p2align 2
s_irom:
    .asciz "/IROM"
.p2align 2
s_ata1:
    .asciz "/ATA1"
.p2align 2
wi_mask:
    .word 0
"""


def _bytes(b: bytes) -> str:
    return "    .byte " + ", ".join(f"0x{x:02x}" for x in b + bytes(-len(b) % 4))


def tables() -> str:
    """The signature and the edits as data for the init."""
    sig = [".p2align 2", "wi_sig:"]
    for addr, b in SIGNATURE:
        sig += [f"    .word {addr:#x}, {len(b)}", _bytes(b)]
    tab = ["    .word 0", ".p2align 2", "wi_tab:"]
    data, bl = W.rows()
    for addr, before, after, _, why in data:
        a = bytes.fromhex(after)
        assert len(a) == len(before), hex(addr)
        tab += [f"    .word {addr:#x}            @ {why[:70]}", f"    .hword {len(a)}, 0", _bytes(a)]
    for site, _, handler, _, why in bl:
        tab += [f"    .word {site:#x}            @ BL -> {handler}: {why[:60]}", "    .hword 4, 1",
                f"    .word $widefs.{handler}"]
    return "\n".join(sig + tab + ["    .word 0"]) + "\n"


def _on(v) -> bool:
    return str(v).lower() in ("on", "1", "yes", "true")


def make(opts):
    src = (SRC.replace("=FS_WIDE_OK", f"={W.FS_WIDE_OK:#x}").replace("=FLAG", f"={W.FLAG:#x}")
           .replace("FLAGW", f"{W.FLAG:#x}").replace("REALW", f"{W.REAL:#x}")
           .replace("=ALWAYS", f"={int(_on(opts.get('always', 'off')))}")) + tables()
    if not _on(opts.get("log", "on")):
        src = src.replace("    bl wi_writelog\n", "")
    return Feature(name=NAME, version=W.VERSION, summary=SUMMARY, options=opts, source=src, init="wi_init",
                   transient=True, requires=["widefs"])
