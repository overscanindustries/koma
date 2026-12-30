// Ordinary edits start with the live block. A record, its FX and its check byte travel together.
// Copy and Restore have their own explicitly reviewed scope and do not use this merge.
import * as E from '../engine/engine.js';
import * as LS from './looksStore.js';

const {AT} = LS;
const span = (off, size) => Array.from({length: size}, (_, i) => off + i);
export function compatible(base, b) {
  return !!b && b.length === E.BLOCK_SIZE && E.magicOk(b) && E.komaVersion(b) === E.komaVersion(base)
    && E.lookFormat(b) === E.lookFormat(base);
}

// keepDraft is only for an explicit reread or late edits after a successful Apply. Never send on conflict.
export function mergeEdits(base, draft, live, {keepDraft = false, pick = null} = {}) {
  if (!compatible(base, draft) || !compatible(base, live)) return {layout: true};
  const bytes = live.slice(), used = new Uint8Array(bytes.length);
  const conflicts = [];
  function unit(offsets, intended = false) {
    const group = offsets.filter(i => !used[i]);
    for (const i of group) used[i] = 1;
    if (!intended && !group.some(i => draft[i] !== base[i])) return;
    if (!keepDraft && group.some(i => live[i] !== base[i]) && group.some(i => live[i] !== draft[i]))
      conflicts.push(group[0]);
    for (const i of group) bytes[i] = draft[i];
  }
  const map = E.getMap();
  used.fill(1, map?.csOff ?? 0xffc);
  const slots = [span(0xa38, 4), span(0xa3c, 4)];
  const fields = map?.fields || [];
  for (const f of fields) {
    const slot = /^my([12])_/.exec(f.name);
    if (slot) slots[Number(slot[1]) - 1].push(...span(f.offset, f.size));
  }
  for (const slot of slots) unit(slot);
  for (let i = 0; i < 21; i++) unit([...span(i === 20 ? AT.std : AT.rec + i * 12, 12), AT.fx + i]);
  unit(span(0xa18, 4));
  unit([AT.act, AT.imgset], pick !== null);
  // The app mirrors the selected record into the editor. A change of selection on
  // the body must not transplant the old look's derived rows onto the new one.
  const old = base[AT.act] || LS.STD;
  if (LS.storeOk(base) && old <= LS.STD) {
    const rows = [...span(AT.rows, 9), AT.grain, AT.vig, AT.adjrow];
    if (pick !== null || draft[AT.act] !== base[AT.act] ||
        !LS.sameState(LS.lookState(base, old), LS.lookState(draft, old))) {
      for (const i of rows) used[i] = 1;
    } else if (base[AT.act] !== live[AT.act] && rows.some(i => draft[i] !== base[i])) {
      if (!keepDraft) conflicts.push(AT.act);
      else for (const i of [AT.act, AT.imgset, ...rows]) bytes[i] = draft[i];
    }
  }
  for (const f of fields) unit(span(f.offset, f.size));
  for (let i = 0; i < bytes.length; i++) if (!used[i]) unit([i]);
  if (conflicts.length) return {conflicts};
  // Rebuild a selection from the merged record (which may have changed on the camera).
  // An independent IMG SET edit is a stock override, and must survive an unrelated Apply.
  if (LS.storeOk(bytes)) {
    const id = bytes[AT.act] || LS.STD;
    if (pick !== null || draft[AT.act] !== base[AT.act]) {
      if (id > LS.STD || (bytes[AT.act] === LS.STD && !LS.hasStd(bytes))) return {layout: true};
      LS.activate(bytes, pick ?? id);
    } else if (id <= LS.STD && !LS.sameState(LS.lookState(live, id), LS.lookState(bytes, id))) {
      const img = bytes[AT.imgset];
      LS.activate(bytes, id);
      if (draft[AT.imgset] !== base[AT.imgset] || LS.current(live)?.id !== id) bytes[AT.imgset] = img;
    }
  }
  return {bytes};
}
