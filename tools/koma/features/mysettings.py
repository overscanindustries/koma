"""mysettings: each of the two MY SETTINGS slots also remembers the selected look.

REG. MY SETTINGS (0x2978c, called from 0x6d5aa / 0x6d5b4 for slot 0 / 1) stores a 4-byte record next to the stock slot:
id, ~id, the IMG SET value it was registered with, tag 0x4b. The firmware applies START SETTINGS at power-off, just
before it writes the 4 KiB block to flash (0x29910, called from 0x32bf0); the hook there selects the slot's look, or none
when the record is untagged or no longer matches the slot's IMG SET, so a stock registration always wins.
The hooks stay in ESSENTIAL mode, where registering stores "no look" and so replaces an earlier association.
"""
from ..feature import Check, Feature, Hook

NAME = "mysettings"
VERSION = "1.0"
SUMMARY = "Remember the selected look separately for each MY SETTINGS slot"
OPTIONS = {}
SLOTS = 0x1BA38            # in the look store, two 4-byte records

SRC = f"""
.equ slots, {SLOTS}
.equ active, 0x1b8c0
.equ image_mode, 0x1b030

save1:
    push {{r4, lr}}
    ldr r3, =next1
    b save
save2:
    push {{r4, lr}}
    ldr r3, =next2
save:
    movs r4, r0
    bl call
    push {{r0, r1, r2, r3}}
    cmp r4, #1
    bhi done
    lsls r4, r4, #2
    ldr r1, =slots
    adds r4, r4, r1
    movs r0, #0
    ldr r1, =$koma.ess
    ldr r1, [r1]
    cmp r1, #0
    bne write_slot
    ldr r1, =active
    ldrb r0, [r1]
    cmp r0, #20
    bls write_slot
    movs r0, #0
write_slot:
    strb r0, [r4]
    mvns r0, r0
    strb r0, [r4, #1]
    ldr r1, =image_mode
    ldrb r0, [r1]
    strb r0, [r4, #2]
    movs r0, #0x4b
    strb r0, [r4, #3]
    b done

recall:
    push {{r4, lr}}
    ldr r3, =next_recall
    bl call
    push {{r0, r1, r2, r3}}
    ldr r1, =0x1b0d4
    ldrb r1, [r1]
    cmp r1, #1
    bhi done                         @ START SETTINGS off
    lsls r1, r1, #2
    ldr r4, =slots
    adds r4, r4, r1
    movs r0, #0                      @ untagged / incompatible: stock wins
    ldrb r1, [r4, #3]
    cmp r1, #0x4b
    bne apply
    ldrb r1, [r4, #2]
    ldr r2, =image_mode
    ldrb r2, [r2]
    cmp r1, r2
    bne apply
    ldrb r1, [r4]
    cmp r1, #20
    bhi apply
    ldrb r2, [r4, #1]
    adds r2, r2, r1
    cmp r2, #255
    bne apply
    movs r0, r1
    beq apply
    @ A registered look may have gained toning or changed CUSTOM type.
    @ Reload its current base at the next FULL boot, even when the id is unchanged.
    ldr r1, =0x1b906
    movs r2, #255
    strb r2, [r1]
apply:
    ldr r1, =active
    strb r0, [r1]                    @ normal boot sync loads rows for changed ID
done:
    pop {{r0, r1, r2, r3}}
    pop {{r4}}
    pop {{r3}}
call:
    bx r3
.ltorg
"""


def make(opts):
    return Feature(name=NAME, version=VERSION, summary=SUMMARY, options={}, source=SRC,
                   checks=[Check(0x299F6, bytes.fromhex("798b4945700b"), "MY SETTINGS restores IMG SET"),
                           Check(0x29B0C, bytes.fromhex("0001b1500001b030"), "slot and live IMG SET bases")],
                   hooks=[Hook(site, target, name, nxt, SUMMARY, smoke_reachable=False)
                          for site, target, name, nxt in [(0x6D5AA, 0x2978C, "save1", "next1"),
                                                          (0x6D5B4, 0x2978C, "save2", "next2"),
                                                          (0x32BF0, 0x29910, "recall", "next_recall")]])
