# `komaset` — Settings CLI

Converts the GR DIGITAL's 4 KB settings block (`PARAM.CUR`, `PARAM.SAV`, `PARAM.DAT`) to and from named plain text, diffs two cameras, and merges one camera's settings onto another while preserving per-body calibration. Python 3 stdlib only.

Field definitions live in `settings-map.json` beside the script (override with `--map FILE`).

## Usage

```sh
python3 tools/komaset/komaset.py dump PARAM.CUR -o settings.txt
python3 tools/komaset/komaset.py apply settings.txt -o PARAM.DAT [--base PARAM.CUR] [--force]
python3 tools/komaset/komaset.py diff A.cur B.cur            # exits 1 if different
python3 tools/komaset/komaset.py merge --target spare.cur --source main.cur -o PARAM.DAT [--include-excluded] [--force]
python3 tools/komaset/komaset.py check PARAM.CUR             # exits non-zero on bad size/magic/checksum
python3 tools/komaset/komaset.py info                        # map coverage summary
```

## Text format

INI-like (`;` starts a comment):
- `[meta]` — informational header (firmware, magic, checksum, Koma version); ignored by `apply`.
- `[shooting]`, `[setup]`, … — named fields (`name = value`). Enums accept labels or `0x` hex; integers are range-checked; bitfields accept `FLAG_A|FLAG_B`, `NONE`, or a raw mask.
- `[raw]` — unmapped byte ranges (`0x1b3-0x1c2 = ff ff ...`), allowing byte-exact round trips.

`apply` recomputes the big-endian `u32` sum-of-`u16` checksum at `0xffc..0xfff`.

## Merging between bodies

`merge` copies all settings from `--source` onto `--target` except the magic, recomputed checksum, and `exclude_on_merge` calibration/counter ranges. It refuses mismatched Koma settings versions unless `--force` is passed.

To copy settings to another camera:
1. Run `komaset merge --target other.cur --source main.cur -o PARAM.DAT`.
2. Copy `PARAM.DAT` to the target camera's card root and power it on (never leave `PARAM.DAT` on the source card).
3. Power off and back on; the camera renames `PARAM.DAT` to `PARAM.OK` on success (or writes the reason to `PARAM.BAD`).

## Tests

```sh
python3 tools/komaset/test_komaset.py
python3 tools/komaset/test_verify_session.py
```
