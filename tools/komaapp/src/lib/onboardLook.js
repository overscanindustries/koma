// Pick a look (setup step 6): make one look active on the camera over USB. Bridge calls: GET /ram (-KGET) and
// POST /ram/batch (-KSET); on Koma 1.1 also /tether/start and /tether/stop, because that camera changes looks only while it
// is idle in remote control. The camera keeps its RAM when it is switched off normally with its power button.
import {bridgeJson, postJson, b64decode} from './bridge.js';
import * as LS from './looksStore.js';
import {lookLayout, LOOKS_11, adjRow} from './lookLayout.js';

const LO = 0x8b0, HI = 0xa28;                // the Koma header up to the end of 1.0's STANDARD record
const {AT} = LS;

// The bytes that make `id` the active look, in order.
//   1.0: the id, then the look's own rows. Koma copies the rows into the active record whenever they differ from it, so
//        they must be the new look's values, right after the id.
//   1.1: the id alone; the camera loads the rows and IMG SET itself. STANDARD has no look id, so IMG SET follows.
export function activation(b, id) {
  if (lookLayout(b) === LOOKS_11) return id === LS.STD ? [[AT.act, 0], [AT.imgset, 1]] : [[AT.act, id]];
  const st = LS.lookState(b, id), want = [[AT.act, id]];
  st.p.forEach((x, i) => want.push([AT.rows + i, x]));
  want.push([AT.grain, st.g], [AT.vig, st.v]);
  if (LS.hasAdj(b)) want.push([AT.adjrow, adjRow(lookLayout(b), st.adj)]);
  return want;
}

async function ram(off, len) {
  const bytes = b64decode((await bridgeJson('/ram?off=' + off + '&len=' + len, {timeout: 15000})).data);
  if (bytes.length !== len) throw new Error('Incomplete look read');
  return bytes;
}

// The camera's look store, as a 4096-byte block with only those bytes and IMG SET filled.
export async function readStore() {
  const b = new Uint8Array(4096);
  b.set(await ram(LO, HI - LO), LO);
  b.set(await ram(AT.imgset, 1), AT.imgset);
  return b;
}

export function activeId(b) { const c = LS.current(b); return c && c.id ? c.id : null; }

// Make `id` the active look, then read it back. Resolves to true when the camera holds it.
export async function activate(id) {
  const b = await readStore();
  if (!LS.storeOk(b)) return false;
  const want = activation(b, id), idle = lookLayout(b) === LOOKS_11;
  if (idle) await postJson('/tether/start', undefined, {timeout: 45000});
  try {
    const writes = want.filter(([o, v]) => idle || b[o] !== v || o === AT.act).map(([off, val]) => ({off, val}));
    await postJson('/ram/batch', {writes}, {timeout: 30000});
    const now = await readStore();
    if (lookLayout(now) !== lookLayout(b) || !want.every(([o, v]) => now[o] === v)) return false;
    if (!idle) return true;
    const expected = LS.withLook(b, id, null, true);
    return now[AT.imgset] === expected[AT.imgset] && activeId(now) === id;
  } finally {
    if (idle) await postJson('/tether/stop', undefined, {timeout: 15000}).catch(() => {});
  }
}
