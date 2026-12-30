"""The IMAGE CONTROL picker, look editor and ADJ. DIAL list (assembly pieces for bwrecipes and menu5).

IMAGE CONTROL replaces IMG SET: one list with STANDARD and the 20 looks. RIGHT on an entry opens its editor, which works
on a private draft; OK saves it and selects the look, LEFT past the first tab or MENU drops it. Display positions are
independent of the stored look ids.

The ADJ. DIAL shortlist is Koma 1.0's ADJ LEVER mask, unchanged, so the two
releases share one store: 0x1ba18..1a = bits 0..20 little-endian (id - 1; bit 20
= STANDARD, id 0 here and 21 in 1.0), 0x1ba1b = xor of the three ^ 0x5a. A bad
check reads as SHORTLIST. 1.0 also kept an editable STANDARD at 0x1ba14 (FX) and
0x1ba1c..27 (record). Here STANDARD is plain NORMAL: those bytes are never read
or written, so a return to 1.0 finds them.
"""

# The menu lists color first; the dial has its own cycle. Neither order changes a stored id.
ORDER = (0, 12, 13, 16, 17, 15, 14, 1, 5, 10, 7, 6, 8, 4, 3, 9, 2, 11, 18, 19, 20)
DIAL_ORDER = (0, 1, 5, 4, 3, 2, 6, 7, 8, 9, 10, 11, 12, 13, 17, 16, 14, 15, 18, 19, 20)
SHORTLIST = (0, 1, 4, 3, 2, 12, 18)
MASK = 0x1BA18


def mask_bytes(ids):
    """The four stored bytes for a set of look ids (0 = STANDARD)."""
    m = sum(1 << ((i - 1) % 21) for i in ids).to_bytes(3, "little")
    return m + bytes([m[0] ^ m[1] ^ m[2] ^ 0x5A])


def mask_ids(raw):
    """Look ids in four stored bytes; a bad check reads as SHORTLIST."""
    if raw[0] ^ raw[1] ^ raw[2] ^ raw[3] != 0x5A:
        return set(SHORTLIST)
    m = int.from_bytes(raw[:3], "little")
    return {i for i in range(21) if m >> ((i - 1) % 21) & 1}


ROW = 0x1B8CE


def rows(original):
    result = [dict(r) for r in original]
    result[0].update(label="IMAGE CONTROL", options=["STANDARD", *original[0]["options"][1:]])
    for r in result:
        if r["id"] == "rp_reset":
            r["label"] = "RESET TO DEFAULT"
    result.append(
        dict(
            id="rp_adj",
            label="ADJ. DIAL",
            options=["OFF", "ON"],
            byte=ROW,
            default=1,
            group="recipe-edit",
            order=ROW - 6,
        )
    )
    return result


def tables(stock, label_src):
    # Entry 22 is a ghost, shown only while a stock IMG SET value outside the list is active.
    assert sorted(ORDER) == sorted(DIAL_ORDER) == list(range(21))
    # Index by the previous one-based menu cursor. The ghost
    # cursor (22) steps into the first/last real item, never into itself.
    def dial_step(delta):
        ids = [DIAL_ORDER[(DIAL_ORDER.index(i) + delta) % len(ORDER)] for i in ORDER]
        ids.append(DIAL_ORDER[0 if delta > 0 else -1])
        return "    .byte " + ", ".join(str(ORDER.index(i) + 1) for i in ids)

    out = [".p2align 2", "imgopts:", "    .word standard"]
    out.extend(f"    .word rname{i - 1}" for i in ORDER[1:])
    out.extend(
        [
            "    .word standard",
            "stocklabels:",
            "    .word " + ", ".join(map(hex, stock)),
            "display_ids:",
            "    .byte " + ", ".join(map(str, ORDER)),
            "id_cursors:",
            "    .byte "
            + ", ".join(str(ORDER.index(i) + 1) for i in range(len(ORDER))),
            "dial_forward:", dial_step(1),
            "dial_reverse:", dial_step(-1),
            "adj_prev: .byte 1",
            label_src("standard", "STANDARD"),
        ]
    )
    from . import bwrecipes as B
    # Stock option column holds nine glyphs. Compact only the three long
    # names when marked. Keep both strings immutable and swap pointers.
    out += [".p2align 2", "look_names:"]
    for i in range(len(ORDER) - 1):
        out.append(f"    .word rname{i}, marked{i}")
    for i, recipe in enumerate(B.RECIPES):
        name = recipe["name"]
        if len(name) == 9:
            name = name.replace(" ", "")
        assert len(name) <= 8
        out.append(label_src(f"marked{i}", name + "*"))
    return out


HELPERS = f"""
.equ MASK, 0x{MASK:x}
.equ ADJ_ROW, 0x{ROW:x}
@ -> r0 = the stored mask word (big-endian load: the check is its low byte), or the
@ default when the check fails. r1-r2 scratch.
adj_word:
    ldr r0, =MASK
    ldr r0, [r0]
    lsrs r1, r0, #16
    eors r1, r0
    lsrs r2, r1, #8
    eors r1, r2
    lsls r1, r1, #24
    lsrs r1, r1, #24
    cmp r1, #0x5a
    beq 1f
    ldr r0, =0x{int.from_bytes(mask_bytes(SHORTLIST), "big"):x}
1:  bx lr
@ r0 = id -> r0 = its bit's position in that word: STANDARD is bit 20 of the mask, and
@ byte n of the mask sits at bits 24 - 8n. r1 scratch.
adj_bit:
    subs r0, #1
    bpl 1f
    movs r0, #20
1:  movs r1, #0x18
    eors r0, r1
    bx lr
@ r0 = id -> r0 = 1 if the dial includes it, else 0. r1-r2 scratch, r3 kept.
adj_enabled:
    push {{r3, r4, lr}}
    bl adj_bit
    movs r4, r0
    bl adj_word
    lsrs r0, r4
    movs r1, #1
    ands r0, r1
    pop {{r3, r4, pc}}
@ r0 = id, r1 = 0 off / 1 on. One word store, so no reader sees a half-written mask.
adj_put:
    push {{r4, r5, lr}}
    movs r5, r1
    bl adj_bit
    movs r4, #1
    lsls r4, r0
    bl adj_word
    bics r0, r4
    cmp r5, #0
    beq 1f
    orrs r0, r4
1:  lsrs r0, r0, #8
    lsrs r1, r0, #16
    eors r1, r0
    lsrs r2, r0, #8
    eors r1, r2
    movs r2, #0x5a
    eors r1, r2
    lsls r1, r1, #24
    lsrs r1, r1, #24
    lsls r0, r0, #8
    orrs r0, r1
    ldr r1, =MASK
    str r0, [r1]
    pop {{r4, r5, pc}}
.ltorg
@ r0 = 1-based display cursor -> r0 = stock cursor, updates active id
choose:
    push {{r4, lr}}
    subs r0, #1
    cmp r0, #20
    bhi choose_ghost
    ldr r1, =display_ids
    ldrb r4, [r1, r0]
    ldr r1, =ACT
    strb r4, [r1]
    bl sync
    cmp r4, #0
    beq choose_std
    bl basecur
    b choose_end
choose_std:
    movs r0, #2
    b choose_end
choose_ghost:
    ldr r1, =IMGSET
    ldrb r0, [r1]
    bl curof
choose_end:
    pop {{r4}}
    pop {{r3}}
    bx r3
.ltorg
@ r0 = id -> display cursor (hidden stock values use the last slot)
cursor_for:
    cmp r0, #0
    bne 1f
    ldr r1, =IMGSET
    ldrb r0, [r1]
    cmp r0, #1
    beq 2f
    cmp r0, #6
    bhi 2f
    push {{r4, lr}}
    bl curof
    subs r0, #1
    lsls r0, r0, #2
    ldr r1, =stocklabels
    ldr r0, [r1, r0]
    ldr r1, =imgopts
    str r0, [r1, #84]
    movs r0, #22
    pop {{r4}}
    pop {{r3}}
    bx r3
2:  movs r0, #0
1:  ldr r1, =id_cursors
    ldrb r0, [r1, r0]
    bx lr
.ltorg
"""

COMMIT = """
    ldrb r7, [r6, #9]
    movs r0, r7
    bl choose
    strb r0, [r6, #9]
    movs r0, r4
    movs r3, r5
    bl call_r3
    strb r7, [r6, #9]
    cmp r7, #21
    bhi mc_out
    movs r1, #21
    strb r1, [r6, #8]
    b mc_out
"""

LOAD = """
    bl refresh_names
    bl getcur
    cmp r0, #0
    bne 1f
    ldr r1, =ACT
    strb r0, [r1]
    bl sync
    movs r0, #0
1:  bl cursor_for
    strb r0, [r5, #9]
    cmp r0, #22
    beq 2f
    movs r0, #21
2:  strb r0, [r5, #8]
9:
"""

OPEN = """
    push {r0, r1}
    bl refresh_names
    pop {r0, r1}
    bl cursor_for
    ldr r1, =adj_prev
    strb r0, [r1]
    ldr r1, =ADJD
    strb r0, [r1, #8]
    strb r0, [r1, #9]
    cmp r0, #22
    beq 2f
    movs r0, #21
2:  ldr r1, =0x1c2454
    strb r0, [r1]
"""

STEP = """
    ldrb r7, [r6, #9]
    ldr r1, =adj_prev
    ldrb r2, [r1]
    cmp r7, r2
    beq adj_pick
    @ Infer direction from the stock one-step movement, including wrap.
    ldr r3, =dial_forward - 1
    movs r0, r2
    adds r0, #1
    cmp r0, r7
    beq adj_scan
    cmp r7, #1
    bne adj_left
    cmp r2, #21
    bhs adj_scan
adj_left:
    ldr r3, =dial_reverse - 1
adj_scan:
    cmp r2, #1
    blo adj_out
    cmp r2, #22
    bhi adj_out
    push {r4, r5}
    movs r4, #21
    movs r5, r2
    movs r7, r2
adj_loop:
    ldrb r7, [r3, r7]
    ldr r0, =display_ids - 1
    ldrb r0, [r0, r7]
    bl adj_enabled
    cmp r0, #1
    beq adj_found
    subs r4, #1
    bne adj_loop
    movs r7, r5
adj_found:
    pop {r4, r5}
adj_pick:
    ldr r1, =adj_prev
    strb r7, [r1]
    movs r0, r7
    bl choose
    strb r0, [r6, #9]
    movs r0, r4
    movs r3, r5
    bl call_r3
    strb r7, [r6, #9]
    b adj_out
"""


def source(engine, menu, adj):
    engine = engine.replace(
        "10: bl publish",
        """10: movs r0, r4
    bl adj_enabled
    ldr r1, =ADJ_ROW
    strb r0, [r1]
    bl publish""",
    )
    engine = engine.replace(
        "on_change:\n    push {r4, lr}\n",
        """on_change:
    ldr r2, =ADJ_ROW
    cmp r1, r2
    bne 1f
    ldr r2, =ACT
    ldrb r2, [r2]
    cmp r2, #20
    bhi 1f
    push {r4, lr}
    movs r1, r0
    movs r0, r2
    bl adj_put
    b 2f
1:  push {r4, lr}
2:
""",
    )
    menu = (
        menu[: menu.index("    ldrb r7, [r6, #9]")]
        + COMMIT
        + menu[menu.index("mc_plain:") :]
    )
    menu = (
        menu[: menu.index("    ldr r1, =ACT", menu.index("ml_common:"))]
        + LOAD
        + menu[menu.index("    pop {r4, r5, r6}", menu.index("ml_common:")) :]
    )
    if adj:
        adj = (
            adj[: adj.index("    cmp r0, #0")]
            + OPEN
            + adj[adj.index("1:  movs r0, r4") :]
        )
        adj = (
            adj[: adj.index("    ldrb r7, [r6, #9]")]
            + STEP
            + adj[adj.index("adj_plain:") :]
        )
    return engine + HELPERS + DRAFT_ENGINE + menu + adj


# The mode-app descriptor keeps the highlighted option at D_ROW+1 while
# D_STATE=3. Handle only the IMG SET list on a still page. Save the row
# and option before entering SETUP, which reuses the same descriptor.
RIGHT = """
kright:
    push {r4, r5, r6, r7, lr}
    movs r4, r0
    movs r5, r1
    movs r6, r2
    ldr r0, =$koma.ess
    ldrb r0, [r0]
    cmp r0, #1
    beq kq_stock
    ldr r0, =D_STATE
    ldrb r0, [r0]
    cmp r0, #3
    bne kq_stock
    ldr r0, =0x1c23b8
    ldrb r1, [r0, #1]
    cmp r1, #1
    bne kq_stock
    ldrb r7, [r0]
    cmp r7, #0
    beq 1f
    cmp r7, #6
    beq 1f
    cmp r7, #7
    bne kq_stock
1:  lsls r7, r7, #2
    ldr r1, =0x1c23c0
    ldr r0, [r1, r7]
    cmp r0, #0
    beq kq_stock
    ldr r1, =D_ROW
    ldrb r7, [r1]
    cmp r7, #0
    beq kq_stock
    cmp r7, #30
    bhi kq_stock
    subs r2, r7, #1
    movs r3, #12
    muls r2, r3, r2
    adds r0, r0, r2
    ldr r2, [r0, #0]
    ldr r3, =0x1c1f18              @ live AUTO label shared across still tables
    ldr r3, [r3]
    cmp r2, r3
    bne kq_stock
    ldrb r2, [r1, #1]
    cmp r2, #1
    bls kq_uneditable
    cmp r2, #22
    bhi kq_uneditable
    ldr r3, =saved_row
    str r0, [r3]
    ldr r0, =kmv
    strb r2, [r0, #3]
    b kq_open
kq_uneditable:
    movs r0, #0
    b kq_out
kq_open:
    ldr r0, =0x1befe2                   @ 0x6f3a8(0): close option mode before header RIGHT
    movs r1, #0
    strb r1, [r0]
"""

# Reuse the normal band and draw-element descriptor. Only slot zero is
# drawn while editing, so even a nine-glyph look never overlaps a tab.
BAND = """
    ldr r0, =D_TAB                     @ SETUP keeps D_TBL after LEFT returns to STILL
    ldrb r0, [r0]
    cmp r0, #2
    bne look_normal_strip
    ldr r0, =D_TBL
    ldr r0, [r0]
    ldr r1, =tblE
    cmp r0, r1
    bne look_normal_strip
    movs r4, #0
    movs r6, #0
    ldr r5, =editor_header
    ldr r0, =ket_entry
    ldrb r1, [r0, #9]
    subs r1, #1
    cmp r1, #20
    bhi look_normal_strip
    lsls r1, r1, #2
    ldr r0, [r0, #4]
    ldr r0, [r0, r1]
    ldr r0, [r0]
    str r0, [r5, #4]
    b st_nobox
look_normal_strip:
"""


def draft_menu(rows, ids, engine):
    callback, adj_enabled = engine + "edit_record", engine + "adj_enabled"
    from . import bwrecipes as B
    # Derive display indices from the actual editor including optional FX rows.
    offsets = [r["byte"] - B.ACT for r in rows]
    sources = ", ".join(f"plain_look_{rid}" for rid in ORDER[1:] if rid <= B.NCUR)
    details = [2, 3, 5, 4, 9] + [i for i in (12, 13) if i in offsets] + [10, 22]
    entries = dict(zip(offsets, (f"kr_e_{ids[r['id']]}" for r in rows)))
    entries.update({20:"detail_entry", 21:"from_entry", 22:"back_entry", 23:"adjust_entry"})
    pointers = ", ".join(entries.get(i, "0") for i in range(24))
    defaults = "\n".join("    .byte 0," + ",".join(map(str,r["params"])) + ",0,0,0,0" for r in B.CURATED)
    assert len(details) + 1 <= len(rows)
    assert all(1 <= x <= 14 for x in offsets)
    return f"""
.p2align 2
editor_header:
    .hword 20, 140
    .word 0
@ Project only the current screen into Ricoh's native 12-byte descriptors.
@ The canonical rows retain their variant pointers and draft cursors.
tblE: .space {12*len(rows)}
entry_ptrs: .word {pointers}
detail_entry: .word detail_label, open_options
    .byte 1,1,0,0
adjust_entry: .word adjust_label, open_options
    .byte 1,1,0,0
back_entry: .word back_label, back_options
    .byte 1,1,0,0
from_entry: .word from_label, from_opts
    .byte {B.NCUR+1},1,0,0
open_options: .word open_label
back_options: .word back_value
from_opts: .word source_off, {sources}
named_view: .byte 5,6,7,8,20,11
custom_view: .byte 3,21,23,11
custom_adjust: .byte 5,6,7,8,20,22
detail_view: .byte {len(details)}, {", ".join(map(str, details))}
curve_view: .byte {len(details)+1}, {", ".join(map(str, details[:-1]))},1,22
.p2align 2
modified_fields: .word 0
view: .word named_view
from_pending: .byte 0
.p2align 2
copy_buffer: .space 20
draft: .space 20
original_record: .space 13
original_pref: .byte 0
draft_dirty: .byte 0
factory_values:
{defaults}
draft_offsets: .byte {', '.join(map(str, offsets))}
.p2align 2
prompt_labels: .word ask1, ask2, ask3
prompt_options: .word ask_no, ask_yes
@ Result labels replace the idle option only for this row until movement.
@ Never mutate the shared NO/YES table used by SAVE SETTINGS.
reset_result: .word reset_done, ask_yes

@ r0 = settings address -> effective displayed value
draft_value:
    ldr r1, =draft
    ldrb r2, [r1, #16]
    cmp r2, #1
    bne 2f
    ldr r2, ={B.SELB}
    cmp r0, r2
    bne 1f
    ldrb r0, [r1, #15]
    bx lr
1:  ldr r2, ={B.ACT}
    subs r2, r0, r2
    cmp r2, #14
    bhi 2f
    ldrb r0, [r1, r2]
    bx lr
2:  ldrb r0, [r0]
    bx lr

draft_call:
    ldr r0, =draft
    ldr r3, ={callback} + 1
    bx r3
draft_begin:
    push {{r4, lr}}
    ldr r4, =draft
    movs r0, #0
    str r0, [r4]
    str r0, [r4, #4]
    str r0, [r4, #8]
    str r0, [r4, #12]
    str r0, [r4, #16]
    ldr r1, =draft_dirty
    strb r0, [r1]
    ldr r1, =kmv
    ldrb r2, [r1, #3]
    cmp r2, #22
    beq 1f
    ldr r0, =picker_ids - 1
    ldrb r0, [r0, r2]
    strb r0, [r4]
    ldr r0, ={B.ACT}
    ldrb r0, [r0]
    strb r0, [r4, #19]
    movs r1, #0
    bl draft_call
    movs r0, #1
    bl draft_guard
1:  movs r0, #1
    strb r0, [r4, #16]
    bl ksync_load
    ldr r0, =named_view
    ldr r1, =view
    str r0, [r1]
    bl mark_editor
    ldr r0, =named_view
    ldrb r1, [r4]
    cmp r1, #{B.NCUR}
    bls 2f
    ldr r0, =custom_view
2:  ldr r1, =view
    str r0, [r1]
    bl cancel_copy
    pop {{r4}}
    pop {{r3}}
    bx r3

@ Append or clear one glyph in private, padded, page-1 label strings.
@ r0 = label table, r1 = nonzero to mark. Stop at the first star or NUL.
mark_label:
    ldr r0, [r0]
    ldr r2, =0x0131
1:  ldrh r3, [r0]
    cmp r3, #0
    beq 2f
    cmp r3, r2
    beq 2f
    adds r0, #2
    b 1b
2:  cmp r1, #0
    bne 3f
    movs r2, #0
3:  strh r2, [r0]
    bx lr

mark_editor:
    push {{r4, r5, r6, r7, lr}}
    ldr r4, =draft
    ldrb r0, [r4]
    cmp r0, #0
    beq marked_done
    movs r1, #4
    bl draft_call
    movs r5, r0
    ldrb r1, [r4]
    cmp r1, #{B.NCUR}
    bls 8f
    @ Custom slots have no photographic baseline. Reset also clears an
    @ occupied copy of MONO with identical values.
    movs r5, #0
    ldr r2, =original_record
    ldrb r2, [r2, #10]
    cmp r2, #{B.VALID}
    bne 8f
    movs r0, #1
8:  ldr r1, =draft_dirty
    cmp r0, #0
    beq 1f
    movs r0, #1
1:  strb r0, [r1]
    @ In monochrome only, hide the inoperative strength until toned.
    ldrb r0, [r4, #15]
    cmp r0, #0
    bne level_ready
    ldr r0, =kr_e_{ids['rp_p7']}
    ldrb r1, [r4, #7]
    cmp r1, #0
    bne 4f
    @ A single option disables both the adjustment keys and footer.
    @ Hide the star without dropping the stored level from the draft.
    movs r1, #1
    lsls r1, r1, #8
    bics r5, r1
    ldr r1, =level_off
    movs r2, #1
    movs r3, #1
    b 5f
4:  ldr r1, =kv_opts_{ids['rp_p7']}_0
    movs r2, #{len(B.DENS)}
    ldrb r3, [r4, #8]
    adds r3, #1
5:  str r1, [r0, #4]
    strb r2, [r0, #8]
    strb r3, [r0, #9]
level_ready:
    ldr r0, =modified_fields
    str r5, [r0]
    @ Surface adjustments inside DETAILS without scrolling into it.
    ldr r0, =detail_label
    ldr r1, =0x323e
    ands r1, r5
    bl mark_label
    ldr r0, =ket_entry
    ldr r0, [r0, #4]
    ldrb r1, [r4]
    lsls r1, r1, #2
    ldr r0, [r0, r1]
    movs r1, r5
    bl mark_label
    ldr r6, =editor_rows
    movs r7, #0
2:  ldr r0, =draft_offsets
    ldrb r2, [r0, r7]
    cmp r2, #10
    beq 3f
    cmp r2, #11
    beq 3f
    cmp r2, #14
    beq 3f
    movs r1, #1
    lsls r1, r1, r2
    ands r1, r5
    ldr r0, [r6]
    bl mark_label
3:  adds r6, #12
    adds r7, #1
    cmp r7, #ECOUNT
    blo 2b
marked_done:
    pop {{r4, r5, r6, r7}}
    pop {{r3}}
    bx r3
.ltorg
.p2align 2
level_off: .word level_disabled

@ Snapshot (r0=1) or verify (r0=0) the source including its tagged FX.
@ A host change to the same look must not be lost to a stale draft.
draft_guard:
    push {{r4, r5, lr}}
    ldr r1, =draft
    ldrb r1, [r1]
    cmp r1, #{B.N}
    bhi 5f
    @ Include STANDARD, which has a dial preference but no record.
    push {{r0, r1}}
    movs r0, r1
    bl {adj_enabled}
    movs r2, r0
    pop {{r0, r1}}
    ldr r4, =original_pref
    cmp r0, #0
    beq 6f
    strb r2, [r4]
    b 7f
6:  ldrb r5, [r4]
    cmp r2, r5
    bne 5f
7:  ldr r4, =original_record
    b guard_record

@ SAVE TO CUSTOM shares scratch with the mutually exclusive COPY FROM.
@ r1 is the one-based destination slot. Include its independent FX byte.
destination_guard:
    push {{r4,r5,lr}}
    ldr r4, =copy_buffer
    adds r1, #{B.NCUR}
guard_record:
    subs r1, #1
    cmp r1, #{B.N}
    bhs 4f
    ldr r2, ={B.REC + B.N * B.RECLEN}
    ldrb r2, [r2, r1]
    movs r3, #12
    muls r1, r3, r1
    ldr r5, ={B.REC}
    adds r1, r5, r1
1:  cmp r0, #0
    beq 2f
    strb r2, [r4, r3]
    b 3f
2:  ldrb r5, [r4, r3]
    cmp r2, r5
    bne 5f
3:  subs r3, #1
    bmi 4f
    ldrb r2, [r1, r3]
    b 1b
4:  movs r0, #1
5:  pop {{r4, r5}}
    pop {{r3}}
    bx r3

@ Return r0=visible table and r1=count. No writes to settings.
project_rows:
    push {{r4,r5,r6,r7,lr}}
    ldr r4, =view
    ldr r4, [r4]
    ldrb r5, [r4]
    ldr r6, =tblE
    ldr r7, =entry_ptrs
1:  adds r4, #1
    ldrb r0, [r4]
    lsls r0, r0, #2
    ldr r0, [r7, r0]
    ldmia r0!, {{r1,r2,r3}}
    stmia r6!, {{r1,r2,r3}}
    subs r5, #1
    bne 1b
    ldr r0, =tblE
    ldr r1, =view
    ldr r1, [r1]
    ldrb r1, [r1]
    pop {{r4,r5,r6,r7}}
    pop {{r3}}
    bx r3

cancel_copy:
    ldr r0, =from_pending
    movs r1, #0
    strb r1, [r0]
    ldr r0, =from_entry
    ldr r1, =from_label
    str r1, [r0]
    ldr r1, =from_opts
    str r1, [r0, #4]
    movs r1, #{B.NCUR+1}
    strb r1, [r0, #8]
    movs r1, #1
    strb r1, [r0, #9]
    ldr r0, =draft
    movs r1, #0
    strb r1, [r0, #17]
    strb r1, [r0, #10]
    strb r1, [r0, #11]
    ldr r0, =kr_e_{ids['rp_save']}
    ldr r1, =kr_lab_{ids['rp_save']}
    str r1, [r0]
    ldr r1, =kr_opts_{ids['rp_save']}
    str r1, [r0, #4]
    movs r1, #4
    strb r1, [r0, #8]
    movs r1, #1
    strb r1, [r0, #9]
    ldr r0, =kr_e_{ids['rp_reset']}
    strb r1, [r0, #9]
    ldr r1, =kr_opts_{ids['rp_reset']}
    str r1, [r0, #4]
    bx lr
.ltorg

@ Local numerical edits never go through the SETUP list/commit path.
@ r0 key, r1 table -> r0 = 1 to finish, 0 to stay.
draft_key:
    push {{r4, r5, r6, r7, lr}}
    movs r7, r0
    ldr r4, =draft
    ldr r0, =ghost_editor
    cmp r0, r1
    bne 1f
    b dk_leave
1:  movs r6, #14
    ldr r0, =std_editor
    cmp r0, r1
    beq 2f
    ldr r0, =D_ROW
    ldrb r0, [r0]
    ldr r2, =view
    ldr r2, [r2]
    ldrb r3, [r2]
    cmp r0, #1
    blo 9f
    cmp r0, r3
    bls 8f
9:  b dk_leave
8:  ldrb r6, [r2, r0]
    ldr r1, =entry_ptrs
    lsls r0, r6, #2
    ldr r1, [r1, r0]
    cmp r6, #20
    blo 2f
    b dk_action
2:  movs r5, r1
    cmp r7, #0x50
    beq dk_ok
    ldrb r0, [r5, #9]                @ single-option rows clamp at 1 in both directions
    cmp r6, #10
    bne 5f
    ldrb r1, [r4, #17]
    cmp r1, #0
    bne 5f
    @ Skip the source itself when stepping between copy destinations.
    ldrb r1, [r4]
    subs r1, #{B.NCUR - 1}
    cmp r1, #2
    blo 5f
    cmp r7, #0x20
    blo 6f
    adds r2, r0, #1
    cmp r2, r1
    bne 5f
    adds r0, #1
    b 5f
6:  subs r2, r0, #1
    cmp r2, r1
    bne 5f
    subs r0, #1
5:  cmp r7, #0x20
    beq 3f
    cmp r7, #0x22
    beq 3f
    cmp r0, #1
    bhi 7f
    b dk_stay
7:
    subs r0, #1
    b 4f
3:  cmp r6, #11
    bne 7f
    @ Offer reset only when effective values differ from defaults.
    ldr r1, =draft_dirty
    ldrb r2, [r1]
    cmp r2, #0
    bne 7f
    b dk_stay
7:  ldrb r1, [r5, #8]
    cmp r0, r1
    bhs dk_stay
    adds r0, #1
4:  strb r0, [r5, #9]
8:  cmp r6, #11
    bne 9f
    ldr r1, =kr_opts_{ids['rp_reset']}
    str r1, [r5, #4]
9:  subs r0, #1
    strb r0, [r4, r6]
    cmp r6, #10
    beq dk_draw
    cmp r6, #11
    beq dk_draw
    cmp r6, #14
    beq dk_draw
    bl mark_editor
    b dk_draw
dk_ok:
    ldr r0, ={B.ACT}
    ldrb r0, [r0]
    ldrb r1, [r4, #19]
    cmp r0, r1
    bne dk_leave
    movs r0, #0
    bl draft_guard
    cmp r0, #0
    beq dk_leave
    cmp r6, #10
    beq dk_copy
    cmp r6, #11
    beq dk_reset
    movs r1, #1
    bl draft_call
    cmp r0, #1
    bne dk_leave
dk_apply:
    movs r1, #5
    bl draft_call
    ldr r1, =kmv
    strb r0, [r1, #3]
    movs r0, #2
    b dk_done
dk_leave:
    movs r0, #1
    b dk_done
dk_reset:
    ldrb r0, [r4, #11]
    cmp r0, #1
    beq 1f
    b dk_cancel
1:  movs r1, #3
    bl draft_call
    bl cancel_copy
    bl draft_begin
    ldr r0, =reset_result
    str r0, [r5, #4]
    b dk_draw
dk_copy:
    ldrb r0, [r4, #10]
    cmp r0, #0
    bne 3f
    b dk_cancel
3:  ldrb r1, [r4, #17]
    cmp r1, #0
    beq 1f
    cmp r0, #1
    bne dk_cancel
    strb r1, [r4, #10]
    movs r0, #0
    bl destination_guard
    cmp r0, #1
    bne dk_cancel
    b dk_write
1:  cmp r0, #3
    bhi dk_cancel
    subs r2, r0, #1
    movs r1, #12
    muls r1, r2, r1
    ldr r3, ={B.REC + B.NCUR * B.RECLEN + 10}
    ldrb r1, [r3, r1]
    cmp r1, #{B.VALID}
    beq 2f
    ldr r3, ={B.REC + B.N * B.RECLEN + B.NCUR}
    ldrb r1, [r3, r2]
    movs r3, #15
    tst r1, r3
    beq dk_write
2:  strb r0, [r4, #17]
    movs r1, r0
    movs r0, #1
    bl destination_guard
    ldrb r2, [r4, #17]
    subs r2, #1
    movs r1, #0
    strb r1, [r4, #10]
    lsls r2, r2, #2
    ldr r0, =prompt_labels
    ldr r0, [r0, r2]
    str r0, [r5]
    ldr r0, =prompt_options
    str r0, [r5, #4]
    movs r0, #2
    strb r0, [r5, #8]
    movs r0, #1
    strb r0, [r5, #9]
    b dk_draw
dk_write:
    movs r1, #2
    bl draft_call
    cmp r0, #1
    bne dk_cancel
    ldrb r0, [r4, #10]
    adds r0, #{B.NCUR}
    strb r0, [r4]
    b dk_apply
dk_cancel:
    bl cancel_copy
dk_draw:
    bl project_rows
    bl redraw
dk_stay:
    movs r0, #0
dk_done:
    pop {{r4, r5, r6, r7}}
    pop {{r3}}
    bx r3
.ltorg

dk_action:
    movs r5, r1
    cmp r6, #21
    beq dk_from
    cmp r7, #0x50
    beq 1f
    cmp r7, #0x20
    beq 1f
    b dk_stay
1:  movs r2, #0
    cmp r6, #23
    beq dk_adjust
    cmp r6, #22
    beq dk_back
    ldr r0, =modified_fields
    ldr r0, [r0]
    movs r1, #2
    tst r0, r1
    bne 1f
    ldrb r0, [r4]
    cmp r0, #{B.NCUR}
    bhi 1f
    ldr r0, =detail_view
    b dk_switch
1:  ldr r0, =curve_view
    b dk_switch
dk_back:
    ldr r0, =view
    ldr r0, [r0]
    ldr r1, =custom_adjust
    cmp r0, r1
    bne 1f
    ldr r0, =custom_view
    movs r2, #1
    b dk_switch
1:  movs r2, #3
    ldrb r0, [r4]
    cmp r0, #{B.NCUR}
    bhi dk_adjust
    ldr r0, =named_view
    b dk_switch
dk_adjust:
    ldr r0, =custom_adjust
dk_switch:
    ldr r1, =view
    str r0, [r1]
    push {{r2}}
    bl cancel_copy
    bl project_rows
    pop {{r2}}
    bl kshow
    b dk_stay

@ COPY FROM uses picker order, excluding STANDARD and the custom slots.
@ Confirm before replacing any destination. Revalidate the destination
@ and read the source into independent scratch only at confirmation.
dk_from:
    ldrb r0, [r5, #9]
    cmp r7, #0x50
    beq 3f
    cmp r7, #0x20
    bhs 1f
    cmp r0, #1
    bls 2f
    subs r0, #1
    b 2f
1:  ldrb r1, [r5, #8]
    cmp r0, r1
    bhs 2f
    adds r0, #1
2:  strb r0, [r5, #9]
    b dk_draw
3:  ldr r1, =from_pending
    ldrb r6, [r1]
    cmp r6, #0
    bne dk_from_confirm
    cmp r0, #1
    bhi 4f
    b dk_stay
4:  subs r0, #1
    ldr r2, =picker_ids
    ldrb r0, [r2, r0]
    strb r0, [r1]
    ldrb r0, [r4]
    subs r0, #{B.NCUR+1}
    lsls r0, r0, #2
    ldr r1, =prompt_labels
    ldr r0, [r1, r0]
    str r0, [r5]
    ldr r0, =prompt_options
    str r0, [r5, #4]
    movs r0, #2
    strb r0, [r5, #8]
    movs r0, #1
    strb r0, [r5, #9]
    b dk_draw
dk_from_confirm:
    cmp r0, #2
    beq 1f
    b dk_cancel
1:  movs r0, #0
    bl draft_guard
    cmp r0, #1
    beq 2f
    b dk_leave
2:  ldr r0, ={B.ACT}
    ldrb r0, [r0]
    ldrb r1, [r4, #19]
    cmp r0, r1
    beq 3f
    b dk_leave
3:  ldr r5, =copy_buffer
    strb r6, [r5]
    movs r0, r5
    movs r1, #0
    ldr r3, ={callback} + 1
    bl call_r3
    ldrb r0, [r4]
    subs r0, #{B.NCUR}
    strb r0, [r5, #10]
    movs r0, r5
    movs r1, #2
    ldr r3, ={callback} + 1
    bl call_r3
    cmp r0, #1
    beq 4f
    b dk_cancel
4:  bl draft_begin
    movs r2, #0
    b dk_adjust
.ltorg
"""


EDIT_KEYS = """
    ldr r1, =tbl1
    cmp r5, r1
    beq k_plain
    cmp r4, #0x10
    beq 1f
    cmp r4, #0x12
    beq 1f
    cmp r4, #0x20
    beq 1f
    cmp r4, #0x22
    beq 1f
    cmp r4, #0x50
    bne k_plain
1:  movs r0, r4
    movs r1, r5
    bl draft_key
    cmp r0, #0
    beq k_done
    ldr r1, =saved_exit
    strb r0, [r1]
    bl cancel_copy
G2_BACK
"""


def restart_labels(mode):
    """Compare requested mode with the boot mode, including after import."""
    return f"""
.p2align 2
latched: .word 0
remember_modes:
    ldr r0, =0x1b8bc
    ldr r1, =latched
    ldrb r2, [r0]
    strb r2, [r1]
    bx lr
restart_labels:
    ldr r0, =latched
    ldr r1, =0x1b8bc
    ldrb r2, [r1]
    ldrb r3, [r0]
    cmp r2, r3
    ldr r2, =kr_lab_{mode}
    beq 2f
    ldr r2, =mode_restart
2:  ldr r3, =kt_{mode}
    ldr r3, [r3, #8]
    str r2, [r3]
    bx lr
.ltorg
"""

# menu5 passes a private working copy. The first 15 bytes follow ACT..ADJ_ROW,
# then type, open, pending copy destination, kind, and original active ID.
# No temporary change to the shooting look, even during initialisation.
DRAFT_ENGINE = """
@ r0 = draft, r1 = 0 read / 1 save / 2 copy / 3 reset / 4 mask / 5 apply
edit_record:
    cmp r1, #4
    beq look_mask
    cmp r1, #5
    beq activate
    b edit_start

@ r0 = draft. Bits correspond to offsets in the draft, never to display
@ order. Bit zero covers a different underlying type (e.g. custom color).
look_mask:
    push {r4, r5, r6, lr}
    movs r4, r0
    movs r0, #0
    ldrb r1, [r4]
    subs r1, #1
    cmp r1, #N
    bhs mask_end
    cmp r1, #NCUR
    blo 1f
    movs r1, #CUSTOM_SRC - 1
1:  movs r2, #DEFLEN
    muls r1, r2, r1
    ldr r2, =deftab
    adds r1, r2, r1
    ldrb r2, [r1, #9]
    ldrb r3, [r4, #18]
    cmp r2, r3
    beq 2f
    movs r0, #1
2:  subs r1, #1
    movs r5, #1
    movs r6, #2
3:  ldrb r2, [r1, r5]
    ldrb r3, [r4, r5]
    cmp r2, r3
    beq 4f
    orrs r0, r6
4:  lsls r6, r6, #1
    adds r5, #1
    cmp r5, #10
    blo 3b
    lsls r6, r6, #2
    ldrb r2, [r4, #12]
    cmp r2, #0
    beq 5f
    orrs r0, r6
5:  lsls r6, r6, #1
    ldrb r2, [r4, #13]
    cmp r2, #0
    beq mask_end
    orrs r0, r6
mask_end:
    pop {r4, r5, r6}
    pop {r3}
    bx r3

@ Confirmed editor save/copy. Return the corresponding list cursor.
activate:
    push {r4, lr}
    ldrb r4, [r0]
    cmp r4, #N
    bhi 2f
    cmp r4, #0
    bne 1f
    ldr r0, =IMGSET
    movs r1, #1
    strb r1, [r0]
1:  ldr r0, =id_cursors
    ldrb r4, [r0, r4]
    movs r0, r4
    bl choose
    bl refresh_names
2:  movs r0, r4
    pop {r4}
    pop {r3}
    bx r3
.ltorg

@ Menu/ADJ entry only. Reuse validation and fallback from the editor.
refresh_names:
    push {r4, r5, r6, lr}
    sub sp, #20
    mov r4, sp
    movs r5, #1
    ldr r6, =look_names
1:  strb r5, [r4]
    movs r0, r4
    movs r1, #0
    bl edit_start
    cmp r5, #NCUR
    bhi 2f
    movs r0, r4
    bl look_mask
    cmp r0, #0
    beq 2f
    ldr r0, [r6, #4]
    b 3f
2:  ldr r0, [r6]
3:  ldr r1, =id_cursors
    ldrb r1, [r1, r5]
    lsls r1, r1, #2
    ldr r2, =imgopts - 4
    str r0, [r2, r1]
    adds r6, #8
    adds r5, #1
    cmp r5, #N
    bls 1b
    add sp, #20
    pop {r4, r5, r6}
    pop {r3}
    bx r3
.ltorg
edit_start:
    push {r4, r5, r6, r7, lr}
    movs r4, r0
    movs r6, r1
    ldrb r5, [r4]
    cmp r5, #N
    bhi de_out
    cmp r6, #0
    beq de_load
    cmp r5, #0
    beq de_pref
    cmp r6, #3
    bne de_check
    movs r0, r5
    bl recaddr
    movs r1, #0
    strb r1, [r0, #10]
    ldr r0, =FXT - 1
    strb r1, [r0, r5]
    @ Reset stays in the editor. Remove the list marker immediately,
    @ even if the user never activates this look before returning.
    bl refresh_names
    b de_refresh
de_check:
    movs r0, r5
    ldr r1, =tmp
    bl eff
    movs r7, r0
    ldrb r1, [r4, #18]
    cmp r7, r1
    bne de_out
    adds r0, r4, #1
    movs r1, #3
    ands r1, r7
    bl pok
    cmp r0, #0
    beq de_out
    cmp r6, #2
    bne de_diff
    ldrb r5, [r4, #10]
    subs r5, #1
    cmp r5, #NCUSTOM
    bhs de_out
    adds r5, #NCUR + 1
    ldrb r0, [r4]
    cmp r0, r5
    beq de_out
    b de_write
de_diff:
    @ Do not mark a pristine slot occupied just because OK was pressed.
    movs r0, r5
    bl fxget
    ldrb r1, [r4, #13]
    lsls r1, r1, #2
    ldrb r2, [r4, #12]
    orrs r1, r2
    cmp r0, r1
    bne de_write
    ldr r1, =tmp
    adds r2, r4, #1
    movs r0, #9
1:  subs r0, #1
    ldrb r3, [r1, r0]
    ldrb r6, [r2, r0]
    cmp r3, r6
    bne de_changed
    cmp r0, #0
    bne 1b
    b de_pref
de_changed:
    movs r6, #1
de_write:
    ldrb r0, [r4, #12]
    ldrb r1, [r4, #13]
    cmp r0, #3
    bhi de_out
    cmp r1, #3
    bhi de_out
    lsls r1, r1, #2
    orrs r0, r1
    adds r0, #0x50
    ldr r1, =FXT - 1
    strb r0, [r1, r5]
    movs r0, r5
    adds r1, r4, #1
    movs r2, r7
    bl wrec
de_refresh:
    ldr r0, =ACT
    ldrb r0, [r0]
    cmp r0, r5
    bne de_clean
    ldr r1, =ST
    movs r0, #255
    strb r0, [r1, #6]
    strb r0, [r1, #13]
    bl sync
de_clean:
    cmp r6, #1
    beq de_pref
    movs r0, #1                      @ completed copy or reset
    b de_return
de_pref:
    movs r0, r5
    bl adj_enabled
    ldrb r1, [r4, #14]
    cmp r1, #1
    bhi de_out
    cmp r0, r1
    beq de_saved
    movs r0, r5
    bl adj_put
    ldr r0, =ACT
    ldrb r0, [r0]
    cmp r0, r5
    bne de_saved
    ldr r0, =ADJ_ROW
    ldrb r1, [r4, #14]
    strb r1, [r0]
de_saved:
    movs r0, #1
    b de_return
de_out:
    movs r0, #0
de_return:
    pop {r4, r5, r6, r7}
    pop {r3}
    bx r3
.ltorg
de_load:
    movs r0, r5
    bl adj_enabled
    strb r0, [r4, #14]
    cmp r5, #0
    beq de_out
    movs r0, r5
    adds r1, r4, #1
    bl eff
    strb r0, [r4, #18]
    movs r1, #3
    ands r0, r1
    strb r0, [r4, #15]
    movs r0, r5
    bl fxget
    movs r1, #3
    ands r1, r0
    strb r1, [r4, #12]
    lsrs r0, r0, #2
    strb r0, [r4, #13]
    b de_out
.ltorg
"""

def dial_menu(ids, row, engine):
    """A private CUSTOM list. Only OK commits, and only changed preferences."""
    adj_enabled, adj_put = engine + "adj_enabled", engine + "adj_put"
    rows = "\n".join(f"    .word plain_look_{rid}, kr_opts_{ids['rp_adj']}\n    .byte 2,1,0,0"
                     for rid in ORDER)
    return f"""
.p2align 2
dial_table:
{rows}
dial_skip: .space {len(ORDER)}
dial_snapshot: .space {len(ORDER)}
.p2align 2
dial_key:
    push {{r4,r5,r6,r7,lr}}
    ldr r0, =dial_table
    cmp r5, r0
    beq dial_active
    ldr r0, =tblG1
    cmp r5, r0
    bne dial_pass
    ldr r0, =D_STATE
    ldrb r0, [r0]
    cmp r0, #2
    bne dial_pass
    ldr r0, =D_ROW
    ldrb r0, [r0]
    cmp r0, #{row}
    bne dial_pass
    cmp r4, #0x20
    beq 1f
    cmp r4, #0x22
    beq dial_done
    cmp r4, #0x50
    bne dial_pass
1:  ldr r0, =$koma.ess
    ldrb r0, [r0]
    cmp r0, #1
    beq dial_done
    ldr r5, =dial_table
    movs r6, #0
    ldr r7, =dial_snapshot
2:  ldr r0, =picker_ids
    ldrb r0, [r0, r6]
    bl {adj_enabled}
    adds r0, #1
    strb r0, [r7, r6]
    strb r0, [r5, #9]
    adds r5, #12
    adds r6, #1
    cmp r6, #{len(ORDER)}
    blo 2b
    ldr r0, =dial_table
    movs r1, #{len(ORDER)}
    movs r2, #0
    bl kshow
    b dial_done
dial_pass:
    movs r0, #0
    b dial_out
dial_active:
    ldr r1, =D_ROW
    ldrb r1, [r1]
    cmp r1, #1
    blo dial_done
    cmp r1, #{len(ORDER)}
    bhi dial_done
    bl kdir
    cmp r0, #0
    beq 1f
    adds r2, r0, r1
    cmp r2, #0
    beq dial_done
    cmp r2, #{len(ORDER)}
    bhi dial_done
    bl kmove
    b dial_done
1:  cmp r4, #0x50
    beq dial_commit
    movs r0, #1
    cmp r4, #0x10
    beq 2f
    cmp r4, #0x12
    beq 2f
    movs r0, #2
    cmp r4, #0x20
    beq 2f
    cmp r4, #0x22
    bne dial_pass
2:  subs r1, #1
    movs r2, #12
    muls r1, r2, r1
    adds r5, r5, r1
    strb r0, [r5, #9]
    bl redraw
    b dial_done
dial_commit:
    movs r6, #0
    ldr r7, =dial_snapshot
1:  ldrb r0, [r5, #9]
    ldrb r1, [r7, r6]
    cmp r0, r1
    beq 2f
    subs r1, r0, #1
    ldr r0, =picker_ids
    ldrb r0, [r0, r6]
    push {{r0, r1}}
    bl {adj_put}
    pop {{r1}}
    pop {{r0}}
    ldr r2, ={ROW-14}
    ldrb r2, [r2]
    cmp r1, r2
    bne 2f
    ldr r2, ={ROW}
    strb r0, [r2]
    ldr r2, =std_editor
    adds r0, #1
    strb r0, [r2, #9]
2:  adds r5, #12
    adds r6, #1
    cmp r6, #{len(ORDER)}
    blo 1b
    ldr r0, =tblG1
    movs r1, #{row}
    movs r2, #{row-1}
    bl kshow
dial_done:
    movs r0, #1
dial_out:
    pop {{r4,r5,r6,r7}}
    pop {{r3}}
    bx r3
.ltorg
"""
