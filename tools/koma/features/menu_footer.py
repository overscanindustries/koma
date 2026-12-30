"""Use native 2.40 footer tiles for Image Control only.

0x8e230 receives a one-based hint number. At +0x44 it forms a pointer
one past a 20-byte record. Select a different record for this draw only.
No global text/icon table writes, including while the overlay is open.
"""
from ..feature import Redirect

SITE = 0x8E274
RECORD = Redirect(SITE, bytes.fromhex("49550080"), "look_footer",
                  "Image Control list and direct adjustment key hints")

SOURCE = """
.p2align 2
look_footer:
    push {r2, r3, lr}
    ldr r1, =0x1f3458
    lsls r0, r0, #2
    cmp r7, #3
    beq footer_editor
    cmp r7, #4
    bne footer_end
    ldr r2, =$koma.ess
    ldrb r2, [r2]
    cmp r2, #1
    beq footer_end
    ldr r2, =0x1c23b8
    ldrb r3, [r2, #1]
    cmp r3, #1
    bne footer_end
    ldrb r2, [r2]
    cmp r2, #0
    beq footer_still
    cmp r2, #6
    beq footer_still
    cmp r2, #7
    bne footer_end
footer_still:
    lsls r2, r2, #2
    ldr r3, =0x1c23c0
    ldr r2, [r3, r2]
    cmp r2, #0
    beq footer_end
    ldr r3, =D_ROW
    ldrb r3, [r3]
    subs r3, #1
    cmp r3, #29
    bhi footer_end
    push {r0}
    movs r0, #12
    muls r3, r0, r3
    ldr r2, [r2, r3]
    ldr r3, =0x1c1f18
    ldr r3, [r3]
    pop {r0}
    cmp r2, r3
    bne footer_end
    ldr r2, =D_STATE
    ldrb r2, [r2]
    cmp r2, #3
    bne footer_end
    ldr r2, =D_ROW
    ldrb r2, [r2, #1]
    subs r2, #2
    cmp r2, #19
    bhi footer_end
    ldr r1, =hint_list_end
    b footer_use
footer_editor:
    ldr r2, =D_TAB
    ldrb r2, [r2]
    cmp r2, #2
    bne footer_end
    ldr r2, =D_STATE
    ldrb r2, [r2]
    cmp r2, #2
    bne footer_end
    ldr r2, =D_TBL
    ldr r2, [r2]
    ldr r3, =dial_table
    cmp r2, r3
    bne 8f
    ldr r1, =hint_edit_end
    b footer_use
8:  ldr r2, =draft
    ldrb r2, [r2, #16]
    cmp r2, #1
    bne footer_end
    ldr r2, =D_TBL
    ldr r2, [r2]
    ldr r3, =tblE
    cmp r2, r3
    bne 9f
    push {r0,r1,r4,r5,lr}
    bl contextual_hint
    movs r2, r0
    pop {r0,r1,r4,r5}
    pop {r3}
    mov lr, r3
    cmp r2, #0
    beq footer_adjust
    movs r1, r2
    b footer_use
9:  ldr r3, =std_editor
    cmp r2, r3
    bne footer_end
footer_adjust:
    ldr r1, =hint_edit_end
    ldr r2, =draft
    ldrb r3, [r2, #11]
    cmp r3, #1
    bne 1f
    ldr r1, =hint_reset_end
    b footer_use
1:  ldrb r3, [r2, #10]
    cmp r3, #0
    beq 2f
    ldr r1, =hint_copy_end
    b footer_use
2:  ldrb r3, [r2, #17]
    cmp r3, #0
    beq footer_use
    ldr r1, =hint_cancel_end
footer_use:
    movs r0, #0
footer_end:
    pop {r2, r3, pc}
.ltorg
.p2align 2
    .word 0x1f3446, hint_edit, 0x1f344a, hint_apply, 0
hint_list_end:
    .word hint_arrows, hint_adjust, 0x1f344a, hint_save, 0
hint_edit_end:
    .word hint_arrows, hint_adjust, 0x1f344a, hint_copy, 0
hint_copy_end:
    .word hint_arrows, hint_adjust, 0x1f344a, hint_reset, 0
hint_reset_end:
    .word hint_arrows, hint_adjust, 0x1f344a, hint_cancel, 0
hint_cancel_end:
hint_arrows:
    .byte 0x3e, 0x3d, 0, 0
"""


SOURCE += """
.p2align 2
    .word empty_icon, blank_hint, 0x1f344a, hint_open, 0
hint_open_end:
    .word empty_icon, blank_hint, 0x1f344a, hint_back, 0
hint_back_end:
    .word empty_icon, blank_hint, 0x1f344a, hint_save, 0
hint_save_only_end:
    .word empty_icon, hint_long, 0x1f344a, hint_save, 0
hint_long_end:
    .word empty_icon, hint_default, 0x1f344a, hint_save, 0
hint_default_end:
empty_icon: .word 0
blank_hint: .word empty_icon, empty_icon, empty_icon, empty_icon, empty_icon, empty_icon, empty_icon, empty_icon, empty_icon
contextual_hint:
    movs r0, #0
    ldr r1, =D_ROW
    ldrb r1, [r1]
    cmp r1, #1
    blo ch_done
    ldr r2, =view
    ldr r2, [r2]
    ldrb r3, [r2]
    cmp r1, r3
    bhi ch_done
    ldrb r1, [r2, r1]
    cmp r1, #21
    beq ch_from
    cmp r1, #22
    beq ch_back
    cmp r1, #20
    bhs ch_open
    cmp r1, #11
    beq ch_reset
    cmp r1, #10
    beq ch_save
    @ Numeric rows with a single option (TONE LEVEL while toning is OFF)
    @ have no adjustment. OK still saves the pending draft.
    ldr r3, =entry_ptrs
    lsls r2, r1, #2
    ldr r3, [r3, r2]
    ldrb r2, [r3, #8]
    cmp r2, #1
    bne 1f
    ldr r0, =hint_save_only_end
    bx lr
1:  ldr r2, =modified_fields
    ldr r2, [r2]
    lsrs r2, r2, r1
    movs r3, #1
    tst r2, r3
    beq ch_done
    ldr r2, =draft
    ldrb r2, [r2]
    subs r2, #1
    cmp r2, #17
    bhs ch_done
    movs r3, #14
    muls r2, r3, r2
    ldr r3, =factory_values
    adds r3, r3, r2
    ldrb r2, [r3, r1]
    ldr r3, =entry_ptrs
    lsls r1, r1, #2
    ldr r3, [r3, r1]
    ldrb r1, [r3, #8]
    cmp r2, r1
    bhs ch_done
    ldr r3, [r3, #4]
    lsls r2, r2, #2
    ldr r3, [r3, r2]
    ldr r3, [r3]
    @ The first footer field fits eleven glyphs. Use the full word for
    @ short values and the abbreviated label for e.g. YELLOW.
    movs r1, #0
3:  ldrh r4, [r3, r1]
    cmp r4, #0
    beq 4f
    adds r1, #2
    cmp r1, #6
    bls 3b
    ldr r5, =hint_default_end
    ldr r2, =hint_default
    ldr r2, [r2]
    adds r2, #8
    movs r1, #7
    b 1f
4:  ldr r5, =hint_long_end
    ldr r2, =hint_long
    ldr r2, [r2]
    adds r2, #16
    movs r1, #3
1:  ldrh r4, [r3]
    strh r4, [r2]
    cmp r4, #0
    beq 2f
    adds r2, #2
    adds r3, #2
    subs r1, #1
    bne 1b
    strh r1, [r2]
2:  movs r0, r5
ch_done:
    bx lr
ch_back:
    ldr r0, =hint_back_end
    bx lr
ch_open:
    ldr r0, =hint_open_end
    bx lr
ch_from:
    ldr r2, =from_pending
    ldrb r2, [r2]
    cmp r2, #0
    beq 1f
    ldr r2, =from_entry
    ldrb r2, [r2, #9]
    cmp r2, #1
    beq ch_cancel
1:  ldr r0, =hint_copy_end
    bx lr
ch_save:
    ldr r2, =draft
    ldrb r3, [r2, #10]
    cmp r3, #0
    bne ch_done
    ldrb r2, [r2, #17]
    cmp r2, #0
    bne ch_cancel
    ldr r0, =hint_copy_end
    bx lr
ch_reset:
    ldr r2, =draft
    ldrb r2, [r2, #11]
    cmp r2, #0
    bne ch_done
ch_cancel:
    ldr r0, =hint_cancel_end
    bx lr
.ltorg
"""
