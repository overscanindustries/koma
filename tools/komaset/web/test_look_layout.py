#!/usr/bin/env python3
"""The app's two look layouts (src/lib/lookLayout.js, looksStore.js, onboardLook.js) against komaset.py and the mock camera.

    python3 tools/komaset/web/test_look_layout.py
"""
import json
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "bridge")]
import komaset  # noqa: E402
import mockcard  # noqa: E402

LIB = HERE.parents[1] / "komaapp" / "src" / "lib"
DEMO = (HERE / "testdata" / "demo-main.cur").read_bytes()


def node(prog, data=None):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "run.mjs"
        f.write_text(f"""
globalThis.location = {{search: '', hash: ''}};
const LL = await import({json.dumps((LIB / 'lookLayout.js').as_uri())});
const LS = await import({json.dumps((LIB / 'looksStore.js').as_uri())});
const OL = await import({json.dumps((LIB / 'onboardLook.js').as_uri())});
const ME = await import({json.dumps((LIB / 'mergeEdits.js').as_uri())});
const E = await import({json.dumps((LIB.parent / 'engine/engine.js').as_uri())});
import {{readFileSync}} from 'node:fs';
const I = JSON.parse(readFileSync(0, 'utf8')), U = a => Uint8Array.from(a);
{prog}""")
        r = subprocess.run(["node", str(f)], input=json.dumps(data), capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def block(tag, seed=None):
    b = bytearray(mockcard.koma_cur(bytes(DEMO), tag=tag))
    if seed is not None:
        rnd = random.Random(seed)
        for i in range(1, 21):
            if rnd.random() < .5:
                b[0xA00 + i - 1] = 0x50 | rnd.randrange(16)
        mask = bytes(rnd.randrange(256) for _ in range(2)) + bytes([rnd.randrange(32)])
        b[0xA18:0xA1C] = mask + bytes([mask[0] ^ mask[1] ^ mask[2] ^ 0x5A])
        b[0xA38:0xA40] = bytes(rnd.randrange(256) for _ in range(8))
        b[0x8C0] = rnd.randrange(22 if tag == mockcard.MOCK_TAG_10 else 21)
    return b


@unittest.skipUnless(shutil.which("node"), "node not installed")
class LookLayout(unittest.TestCase):
    def test_layout_follows_the_release_tag(self):
        tags = [b"240K1.0", b"240K1.1", b"240K1.2", b"240K2.0", b"240K", b"Rev024M", b"Rev0240"]
        blocks = [block(t) for t in tags]
        broken = block(b"240K1.1")
        broken[0x907] = 13
        blocks.append(broken)
        got = node("console.log(JSON.stringify(I.map(b => LL.lookLayout(U(b)))));", [list(b) for b in blocks])
        self.assertEqual(got, [komaset.look_layout(b) for b in blocks])
        self.assertEqual(got[:2] + got[-1:], ["1.0", "1.1", None])

    def test_conversion_matches_komaset(self):
        a, b = mockcard.MOCK_TAG_10, mockcard.MOCK_TAG
        pairs = [(block(t, i), block(s, 100 + i)) for i in range(12) for t, s in ((a, b), (b, a), (a, a), (b, b))]
        got = node("console.log(JSON.stringify(I.map(([t, s]) => Array.from(LL.convertLooks(U(t), U(s))))));",
                   [[list(t), list(s)] for t, s in pairs])
        for (t, s), out in zip(pairs, got):
            want = komaset.convert_looks(t, s)
            self.assertEqual(bytearray(out), want)
            self.assertEqual(komaset.look_layout(bytearray(out)), komaset.look_layout(t))

    def test_picks_and_edits_match_the_camera(self):
        """What the app writes is what the 1.1 camera would hold: loading the look again changes nothing."""
        body = mockcard.MockBody(koma=True)
        base = bytes(body.ram)
        got = node("""
const out = [];
for (const id of [21, 1, 2, 12, 18]) {
  const b = U(I), st = LS.lookState(b, id);
  if (id !== 21) { st.p[1] = 7; st.g = 2; }
  st.adj = !st.adj;
  const w = LS.withLook(b, id, st, true);
  out.push([id, Array.from(w), LS.current(w), LS.lookState(w, id).adj === st.adj]);
}
console.log(JSON.stringify(out));""", list(base))
        for rid, b, cur, adj in got:
            self.assertEqual(cur, {"id": rid})
            self.assertTrue(adj)
            self.assertEqual((b[0x8C0], b[0x8CE] in (0, 1)), (rid % 21, True))
            body.ram = bytearray(b)
            body._look_sync(0x8C0)
            self.assertEqual([hex(i) for i in range(4096) if body.ram[i] != b[i] and i != 0x908], [], rid)

    def test_standard_has_no_values_on_11(self):
        b11, b10 = block(mockcard.MOCK_TAG), block(mockcard.MOCK_TAG_10)
        got = node("""
console.log(JSON.stringify(I.map(x => {
  const b = U(x), st = LS.lookState(b, 21);
  st.p[1] = 7; st.g = 2; st.adj = !st.adj;
  const w = LS.withLook(b, 21, st, true), ch = [];
  w.forEach((v, i) => { if (v !== b[i]) ch.push(i); });
  return [LS.hasStd(b), LS.hasAdj(b), LS.oneMenu(b), w[0x8c0], w[0x030], ch];
})));""", [list(b11), list(b10)])
        one, ten = got
        self.assertEqual(one[:5], [False, True, True, 0, 1])
        self.assertFalse([i for i in one[5] if 0xA14 <= i < 0xA18 or 0xA1C <= i < 0xA28])
        self.assertEqual(ten[:5], [True, True, False, 21, 1])
        self.assertIn(0xA1C + 10, ten[5])

    def test_apply_merges_units_and_rebases_late_edits(self):
        got = node("""
E.loadMap(I.map);
const base = U(I.bytes), conflicts = [];
for (const [a, b] of [[0xa18, 0xa19], [0x91c, 0xa01], [0xa38, 0xa3b], [0x110, 0xa38]]) {
  const draft = base.slice(), live = base.slice();
  draft[a] ^= 1; live[b] ^= 1;
  conflicts.push(!!ME.mergeEdits(base, draft, live).conflicts);
  conflicts.push(!ME.mergeEdits(base, draft, draft).conflicts);
  const rebased = ME.mergeEdits(base, draft, live, {keepDraft: true}).bytes;
  conflicts.push(rebased[a] === draft[a] && rebased[b] === draft[b]);
}
const draft = base.slice(), live = base.slice();
draft[0xa38] ^= 1; live[0xa3c] ^= 2; live[0x28] ^= 4;
const out = ME.mergeEdits(base, draft, live).bytes;
conflicts.push(out[0xa38] === draft[0xa38] && out[0xa3c] === live[0xa3c] && out[0x28] === live[0x28]);
const overridden = base.slice(); overridden[0x30] = 1;
const picked = ME.mergeEdits(overridden, LS.withLook(overridden, 1, null, true), overridden, {pick: 1}).bytes;
conflicts.push(picked[0x8c0] === 1 && picked[0x30] === 3);
console.log(JSON.stringify(conflicts));""", {"bytes": list(block(mockcard.MOCK_TAG)),
                                            "map": json.loads((HERE.parent / 'settings-map.json').read_text())})
        self.assertEqual(got, [True] * 14)

    def test_inactive_edit_after_camera_selects_another_look(self):
        got = node("""
console.log(JSON.stringify(I.map(data => {
  const base = U(data); LS.activate(base, 1);
  const st = LS.lookState(base, 1); st.p[1] = 6;
  const draft = LS.withLook(base, 1, st, false);
  const live = base.slice(); LS.activate(live, 3);
  const {bytes} = ME.mergeEdits(base, draft, live);
  return [LS.lookState(bytes, 1).p[1], bytes[0x8c0], bytes[0x8c2] === LS.lookState(bytes, 3).p[1]];
})));""", [list(block(t)) for t in (mockcard.MOCK_TAG, mockcard.MOCK_TAG_10)])
        self.assertEqual(got, [[6, 3, True], [6, 3, True]])

    def test_onboarding_checks_raw_id_and_img_set_on_11(self):
        got = node("""
const b = U(I), out = [];
for (const [id, raw, img] of [[1,1,1], [1,1,3], [21,1,1], [21,0,1]]) {
  b[0x8c0] = 1; b[0x30] = 1;
  const writes = [];
  globalThis.fetch = async (path, opts) => {
    let data;
    if (path.startsWith('/ram?')) {
      const q = new URL(path, 'http://localhost').searchParams, off = +q.get('off');
      data = Buffer.from(b.slice(off, off + Number(q.get('len')))).toString('base64');
    } else if (path === '/ram/batch') {
      writes.push(...JSON.parse(opts.body).writes);
      b[0x8c0] = raw; b[0x30] = img;
    }
    return {ok:true, json: async () => ({data})};
  };
  out.push([await OL.activate(id), writes.map(w => [w.off,w.val])]);
}
console.log(JSON.stringify(out));""", list(block(mockcard.MOCK_TAG)))
        for i, (ok, writes) in enumerate(got):
            self.assertEqual(ok, bool(i % 2))
            self.assertEqual(writes, [[0x8C0, 1]] if i < 2 else [[0x8C0, 0], [0x30, 1]])

    def test_onboarding_writes_only_the_id_on_11(self):
        got = node("console.log(JSON.stringify(I.map(b => [21, 12].map(id => OL.activation(U(b), id)))));",
                   [list(block(mockcard.MOCK_TAG)), list(block(mockcard.MOCK_TAG_10))])
        self.assertEqual(got[0], [[[0x8C0, 0], [0x030, 1]], [[0x8C0, 12]]])
        self.assertEqual([len(x) for x in got[1]], [13, 13])
        self.assertEqual(got[1][0][0], [0x8C0, 21])


if __name__ == "__main__":
    unittest.main()
