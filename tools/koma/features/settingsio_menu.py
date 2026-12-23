"""Boot-mode choices and a two-choice SAVE SETTINGS action.
Copy the pool service fields at install, never retain a pointer to the loader's
stack. Freeze a single snapshot with IRQs masked, restore the mask before I/O,
and show status separately from the action. A failed allocation, short write or
failed close is never reported as SAVED. Compare the exact saved file to
the snapshot in 64-byte chunks before reporting success.
"""
from __future__ import annotations

from .. import firmware as fw
from ..feature import Check, Feature
from .settingsio import BASE, CK_OFF, CLOSE, CREATE, SAVE_BYTE, WRITE

# Not PARAM.DAT: the same body re-imports that at its next boot and would revert later changes.
PATH_SAV = "/ATA1/PARAM.SAV"

IRQ_SET = 0x1C5B4               # ARM: old = irq_set(bits) (I/F mask in bits 6-7); loader service table +0x28

NAME = "settingsio-menu"
SUMMARY = "KOMA rows KOMA FEATURES + BACK UP TO SD (writes /ATA1/PARAM.SAV)"
OPTIONS = {}
VERSION = "1.3"

# 0x1B8BB is reserved for older firmware. Never repurpose it.
FEATURES_BYTE = 0x1B8BC
SAVE_NO, SAVE_YES, SAVE_SAVED, SAVE_FAILED = 0, 1, 2, 3
STATUS_BYTE = 0x1B8DD
ROWS = [dict(id="komafeat", label="KOMA FEATURES", options=["FULL", "ESSENTIAL"], byte=FEATURES_BYTE, default=0,
             group="settings"),
        dict(id="savecard", label="BACK UP TO SD", options=["NO", "YES"], byte=SAVE_BYTE, default=0,
             variants=dict(sel=STATUS_BYTE, alts=[(label, ["NO", "YES"]) for label in
                                                  ("BACK UP TO SD", "BACK UP TO SD", "SAVED", "SAVE FAILED")]),
             group="settings")]

SRC = f"""
@ init (resident, once per boot): SAVE SETTINGS back to NO
init:
    push {{r4, lr}}
    ldr r1, =services
    ldr r2, [r0, #8]
    str r2, [r1]
    ldr r2, [r0, #12]
    str r2, [r1, #4]
    ldr r2, [r0, #16]
    str r2, [r1, #8]
    ldr r2, [r0, #20]
    str r2, [r1, #12]
    ldr r2, [r0, #24]
    str r2, [r1, #16]
    ldr r0, =0x{SAVE_BYTE:x}
    movs r1, #0
    strb r1, [r0]
    ldr r0, =0x{STATUS_BYTE:x}
    strb r1, [r0]
    pop {{r4}}
    pop {{r3}}
    bx r3

on_change:
    push {{r4, r5, r6, r7, lr}}
    sub sp, #12
    ldr r2, =0x{SAVE_BYTE:x}
    cmp r1, r2
    bne oc_out
    movs r1, #0
    strb r1, [r2]
    cmp r0, #{SAVE_YES}
    bne oc_out
    ldr r4, =services
    ldr r0, [r4, #8]
    mov r1, sp
    ldr r2, =4160                 @ 4096-byte snapshot + 64-byte readback buffer
    movs r3, #0
    ldr r4, [r4]
    bl call_r4
    cmp r0, #0
    bne oc_fail
    ldr r7, [sp]
    cmp r7, #0
    beq oc_fail
    movs r0, #0xc0
    ldr r3, =0x{IRQ_SET:x}
    bl call_r3
    movs r4, r0
    ldr r1, =0x{BASE:x}
    ldr r2, =0x{BASE + CK_OFF:x}
    movs r5, r7
    movs r0, #0
1:  ldrh r3, [r1]
    strh r3, [r5]
    adds r5, #2
    adds r0, r0, r3
    adds r1, #2
    cmp r1, r2
    blo 1b
    str r0, [r5]
    movs r0, r4
    ldr r3, =0x{IRQ_SET:x}
    bl call_r3
    movs r6, #{SAVE_FAILED}
    ldr r0, =path
    movs r1, #2
    ldr r3, =0x{CREATE | 1:x}
    bl call_r3
    movs r4, r0
    adds r0, #1
    beq release
    movs r0, r4
    movs r1, r7
    ldr r2, =4096
    ldr r3, =0x{WRITE | 1:x}
    bl call_r3
    movs r5, r0
    movs r0, r4
    ldr r3, =0x{CLOSE | 1:x}
    bl call_r3
    cmp r0, #0
    bne release
    ldr r0, =4096
    cmp r5, r0
    bne release
    @ The card can acknowledge a write yet contain stale data or trailing
    @ bytes. Verify only on explicit SAVE, never on the startup path.
    ldr r0, =path
    movs r1, #0
    mvns r4, r1                    @ path errors in OPEN return caller's r4
    ldr r3, =services
    ldr r3, [r3, #12]
    bl call_r3
    cmp r0, r4
    beq release
    movs r4, r0
    movs r5, r7
    ldr r6, =4096
    adds r6, r6, r7
verify_next:
    movs r2, #64
    bl readback
    cmp r0, #64
    bne verify_failed
    movs r2, #0
1:  ldr r0, [r5, r2]
    ldr r1, [r6, r2]
    cmp r0, r1
    bne verify_failed
    adds r2, #4
    cmp r2, #64
    blo 1b
    adds r5, #64
    cmp r5, r6
    blo verify_next
    movs r2, #1
    bl readback
    cmp r0, #0
    bne verify_failed
    movs r6, #{SAVE_SAVED}
    b verify_close
verify_failed:
    movs r6, #{SAVE_FAILED}
verify_close:
    movs r0, r4
    ldr r3, =0x{CLOSE | 1:x}
    bl call_r3
    cmp r0, #0
    beq release
    movs r6, #{SAVE_FAILED}
release:
    ldr r3, =services
    ldr r3, [r3, #4]
    movs r0, r7
    bl call_r3
    b oc_set
oc_fail:
    movs r6, #{SAVE_FAILED}
oc_set:
    ldr r1, =0x{STATUS_BYTE:x}
    strb r6, [r1]
oc_out:
    add sp, #12
    pop {{r4, r5, r6, r7}}
    pop {{r3}}
    bx r3

readback:
    movs r0, r4
    movs r1, r6
    ldr r3, =services
    ldr r3, [r3, #16]
    bx r3
call_r4:
    bx r4
call_r3:
    bx r3
.ltorg
.p2align 2
services: .space 20
path: .asciz "{PATH_SAV}"
.p2align 2
"""


def make(opts):
    return Feature(
        name=NAME, version=VERSION, summary=SUMMARY, options={}, source=SRC, init="init", exports=["on_change"],
        checks=[Check(CREATE, fw.ram(CREATE, 4), "file create 0x55cf4 prologue"),
                Check(WRITE, fw.ram(WRITE, 4), "file write 0x560ec prologue"),
                Check(CLOSE, fw.ram(CLOSE, 4), "file close 0x55f0c prologue"),
                Check(IRQ_SET, fw.ram(IRQ_SET, 4), "irq_set 0x1c5b4 prologue (mrs r2, cpsr)")])
