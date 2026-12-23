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
KSIO = range(0x8D0, 0x900)


def node(prog, data=None):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "run.mjs"
        f.write_text(f"""
globalThis.location = {{search: '', hash: ''}};
const LL = await import({json.dumps((LIB / 'lookLayout.js').as_uri())});
const LS = await import({json.dumps((LIB / 'looksStore.js').as_uri())});
const OL = await import({json.dumps((LIB / 'onboardLook.js').as_uri())});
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
            for i in range(4096):
                if i not in KSIO:
                    self.assertEqual(out[i], want[i], hex(i))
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

    def test_onboarding_writes_only_the_id_on_11(self):
        got = node("console.log(JSON.stringify(I.map(b => [21, 12].map(id => OL.activation(U(b), id)))));",
                   [list(block(mockcard.MOCK_TAG)), list(block(mockcard.MOCK_TAG_10))])
        self.assertEqual(got[0], [[[0x8C0, 0], [0x030, 1]], [[0x8C0, 12]]])
        self.assertEqual([len(x) for x in got[1]], [13, 13])
        self.assertEqual(got[1][0][0], [0x8C0, 21])


if __name__ == "__main__":
    unittest.main()
