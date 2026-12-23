// Koma 1.0 and 1.1 store looks differently: the conversion between the two layouts, and the ADJ. dial list both share.
// Which one a block uses is engine.js lookLayout (the release tag the camera writes at every start);
// tools/komaset/komaset.py look_layout and convert_looks hold the same rules.
//
// Shared: the 'RCP6' store header 0x900, the 20 records from 0x910, their FX bytes 0xa00..0xa13, the active id 0x8c0 and
// the ADJ. dial list 0xa18 (21 bits, little-endian, bit id - 1 with STANDARD as 21; then m0 ^ m1 ^ m2 ^ 0x5a, and a bad
// check byte reads as the default list).
//   1.0  STANDARD is id 21, with an FX byte at 0xa14 and a record at 0xa1c..0xa27; the row 0x8ce is 0 ON, 1 OFF.
//   1.1  STANDARD is id 0 with IMG SET NORMAL and has no values (1.0's stay in place, unread); the row 0x8ce is 0 OFF,
//        1 ON; the looks saved with MY SETTINGS are at 0xa38..0xa3f.
import {lookLayout} from '../engine/engine.js';
import {LOOKS_DATA as D} from './looksData.js';

export {lookLayout};
export const LOOKS_10 = '1.0', LOOKS_11 = '1.1';
export const STD = 21;               // STANDARD everywhere in the app, whatever id the camera stores it under
const IMGSET = 0x030, ACT = 0x8c0, ADJ_ROW = 0x8ce, MASK = 0xa18;
const STD_10_BYTES = [[0xa14, 0xa18], [0xa1c, 0xa28]], MY_LOOKS = [0xa38, 0xa40], KSIO = [0x8d0, 0x900];

// The app knows this block's look store.
export function storeOk(b) {
  return lookLayout(b) !== null;
}

// The looks on the ADJ. dial, as a bit mask (bit id - 1).
export function adjMask(b) {
  const m = b[MASK] | (b[MASK + 1] << 8) | (b[MASK + 2] << 16);
  return (b[MASK] ^ b[MASK + 1] ^ b[MASK + 2] ^ 0x5a) === b[MASK + 3] ? m : D.adj;
}
export function putAdjMask(b, m) {
  b[MASK] = m & 255; b[MASK + 1] = (m >> 8) & 255; b[MASK + 2] = (m >> 16) & 255;
  b[MASK + 3] = b[MASK] ^ b[MASK + 1] ^ b[MASK + 2] ^ 0x5a;
}
export function adjOn(b, id) { return ((adjMask(b) >> (id - 1)) & 1) === 1; }
// The byte the row 0x8ce holds for a look that is on the dial, or not.
export function adjRow(layout, on) { return (layout === LOOKS_11) === !!on ? 1 : 0; }

// The source block with its looks in the target's layout; an unchanged copy when both use the same one. 1.0's STANDARD
// values mean nothing to 1.1, so the target keeps its bytes. The looks saved with MY SETTINGS exist only on 1.1: going
// there they are cleared, because the settings they belong to come from the source. The release tag follows the target.
export function convertLooks(target, source) {
  const out = source.slice(), to = lookLayout(target), from = lookLayout(source);
  if (!to || !from || to === from) return out;
  for (const [lo, hi] of [...STD_10_BYTES, MY_LOOKS, KSIO]) out.set(target.subarray(lo, hi), lo);
  if (to === LOOKS_11) {
    if (out[ACT] >= STD) { out[ACT] = 0; out[IMGSET] = 1; }
    out.fill(0, ...MY_LOOKS);
  }
  out[ADJ_ROW] = adjRow(to, adjOn(source, out[ACT] || STD));
  return out;
}
