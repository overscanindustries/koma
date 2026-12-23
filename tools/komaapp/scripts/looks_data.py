#!/usr/bin/env python3
"""Write tools/komaapp/src/lib/looksData.js: the numbers the Looks area's try-on and look store use, taken from the
Koma firmware sources so the app never keeps its own copy of a look.

Sources:
  tools/koma/features/bwrecipes.py   base tone curves, the on-camera tone map constants (fval), every look's default
                                     record, limits, B&W filter luma words and the RED WB tilt, toning (TE rows read
                                     from the 2.40 image), saturation steps, WARMTH step, the color looks' matrix words
                                     and the TINT taps
  tools/koma/features/lookpicker.py  the display order and the default ADJ. dial list
  tools/koma/vendor/colour/matrix_model.py  model v2 of the CC2 color stage, fitted to color probes from a camera
  tools/koma/features/selcolour.py   SELECT hue bands, chroma threshold and soft edge
  tools/koma/features/fx.py          GRAIN amplitudes and VIGNETTE k

    python3 tools/komaapp/scripts/looks_data.py          # rewrite the file
    python3 tools/komaapp/scripts/looks_data.py --check  # exit 1 when the file is out of date

tools/komaset/web/test_e2e_looks.py runs the --check comparison as a plain unit test.
"""
from __future__ import annotations

import base64
import inspect
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent
TOOLS = APP.parent
OUT = APP / "src" / "lib" / "looksData.js"

# The app's id for STANDARD, and Koma 1.0's own values for it, which a camera on 1.0 can change (p0..p8, kind).
STD = 21
STD_10 = [1, 4, 4, 4, 4, 3, 3, 3, 2, 33]
# lookpicker.ORDER and SHORTLIST with STANDARD as 21
ORDER = [STD, 12, 13, 16, 17, 15, 14, 1, 5, 10, 7, 6, 8, 4, 3, 9, 2, 11, 18, 19, 20]
ADJ_DEFAULT = [STD, 1, 4, 3, 2, 12, 18]


def select_defaults(sc) -> dict:
    """SELECT's chroma threshold and soft edge: the defaults the module is built with (selcolour.source), which its
    Python model (reference_lut) must share."""
    built, model = inspect.signature(sc.source).parameters, inspect.signature(sc.reference_lut).parameters
    out = {"thr": built["thr"].default, "soft": built["soft"].default}
    if out != {"thr": model["thr"].default, "soft": model["soft"].default}:
        raise SystemExit("selcolour: source() and reference_lut() defaults differ")
    return out


def grain_amplitudes(fx) -> list:
    """The noise each GRAIN step adds, in 8-bit levels: fx's own model of the kernel (reference_pass) run on a flat
    mid-grey plane, largest change seen (the noise is uniform odd values in -a..a)."""
    w, lines, flat = 256, 4, 128
    plane = bytes([flat]) * (w * lines)
    return [max(abs(v - flat) for v in fx.reference_pass(plane, w, w, lines, g, 0, 0x9E3779B9)) for g in range(4)]


def build() -> str:
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    from koma.features import bwrecipes as bw, selcolour as sc, fx
    from koma.vendor.colour import matrix_model as mm

    bases = [{"name": n, "blob": base64.b64encode(bw.encode(bw.base_table(i))).decode()}
             for i, (n, _, _) in enumerate(bw.BASES)]
    try:
        from koma.features import lookpicker
    except ImportError:
        lookpicker = None
    if lookpicker and ([i or STD for i in lookpicker.ORDER], sorted(i or STD for i in lookpicker.SHORTLIST)) \
            != (ORDER, sorted(ADJ_DEFAULT)):
        raise SystemExit("lookpicker: the display order or the ADJ. dial list changed; update ORDER and ADJ_DEFAULT here")
    looks = bw.RECIPES[:STD - 1]
    names = [r["name"] for r in looks] + ["STANDARD"]        # by id - 1
    defaults = [list(r["params"]) + [r["type"]] for r in looks] + [STD_10]

    def weights(word):
        r, b = (word >> 8) & 0xFF, word & 0xFF
        return [r, 512 - r - b, b]
    stock_word = 0x4008993A                                  # the stock luma word 0x92050 writes (0x080113f8 default)
    # FTAB: (luma word, WB R, WB G, WB B) per filter 1..4; the WB words are Q16 multipliers on the shot's own AWB
    # values, against the stock head's R x 16/25, G x 1, B x 16/25 (bwrecipes WB0 = 41943)
    filters = [{"name": "OFF", "w": weights(stock_word), "wb": [1, 1, 1]}]
    for name, (word, r, g, b) in zip(bw.FILTERS[1:], bw.FTAB):
        tilt = [round(r / bw.WB0, 4), round(g / 65536, 4), round(b / bw.WB0, 4)] if r else [1, 1, 1]
        filters.append({"name": name, "w": weights(word), "wb": tilt})

    data = {
        "bases": bases,
        "fval": {"lo": bw.LO, "hi": bw.HI, "pivot": bw.PIVOT, "key": bw.KEY_SH, "con": bw.CON_SH, "shd": bw.SHD_SH,
                 "hil": bw.HIL_SH},
        "names": names,
        "defaults": defaults,
        "std": STD,
        "order": ORDER,
        "adj": sum(1 << (i - 1) for i in ADJ_DEFAULT),
        "limits": [bw.LIMITS[t] for t in (bw.TYPE_BW, bw.TYPE_COLOR, bw.TYPE_SEL)],
        "rows": {r["id"]: {"label": r["label"], "options": r["options"]} for r in bw.ROWS
                 if r["id"] in ("rp_curve", "rp_contrast", "rp_sharp", "rp_grain", "rp_vig")},
        # p5..p7 by look type (0 B&W, 1 color, 2 SELECT): [label, options], as menu5's row variants show them
        "slots": [[list(row["variants"]["alts"][t]) for row in (next(r for r in bw.ROWS if r["id"] == pid)
                                                                  for pid in ("rp_p5", "rp_p6", "rp_p7"))]
                  for t in range(3)],
        "filters": filters,
        "tones": [[list(cc) for cc in row] for row in bw.tone_table()],          # SEPIA, SELENIUM, BLUE, GREEN x 1..5
        "te": {str(t): [list(cc) for cc in bw.te_row(t)] for t in range(1, 7)},  # stock B&W (TE) tints, for ghosts
        "sat": bw.SAT_STEPS,
        "warm": round(bw.WK / bw.WB0, 4),
        "matrix": [list(m) for m in bw.LOOK_MATRIX],
        "tintTaps": list(bw.TINT_TAPS),
        "model": {"J": mm.J.round(4).tolist(), "scale": [mm.BYTE_SCALE[b] for b in (0, 1, 2, 3)],
                  "col": [mm.BYTE_COL[b] for b in (0, 1, 2, 3)], "lambda": mm.LAMBDA, "clip": list(mm.ROW_CLIP)},
        "bands": {str(k): list(v) for k, v in sc.BANDS.items()},
        "select": select_defaults(sc),
        "grain": grain_amplitudes(fx),
        "vignette": [k / 256 for k in fx.KQ8],
    }
    body = json.dumps(data, separators=(",", ":"))
    return ("// Generated by tools/komaapp/scripts/looks_data.py from tools/koma. Do not edit: run the script.\n"
            "export const LOOKS_DATA = " + body + ";\n")


def main():
    text = build()
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text() == text
        print("looksData.js is up to date" if ok else "looksData.js is out of date: run tools/komaapp/scripts/looks_data.py")
        sys.exit(0 if ok else 1)
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(TOOLS.parent)} ({len(text)} bytes)")


if __name__ == "__main__":
    main()
