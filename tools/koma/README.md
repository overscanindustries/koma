# Koma module build system (`tools/koma/`)

Links modular Thumb features into a single `GRMOD.BIN` package with an embedded all-or-nothing installer, resident segment, and manifest. Runs on your computer only and never touches a camera, card, or USB.

For environment setup and build commands, see [docs/building.md](../../docs/building.md); for package layout and lint rules, see [docs/how-it-works.md](../../docs/how-it-works.md).

## Commands

Run from the repository root with `--firmware PATH` or `KOMA_FIRMWARE=PATH` pointing to your Ricoh 2.40 file (`qrflect3`, `gr-240.exe`, zip, or bare payload):

```sh
tools/koma/koma list
tools/koma/koma build --features koma11 -o koma11.grmod
tools/koma/koma inspect koma11.grmod
tools/koma/koma selfcheck koma11.grmod [--json report.json]
tools/koma/koma smoke koma11.grmod [--feature NAME] [--json report.json]
tools/koma/koma make-release -o dist-release --modules build
tools/koma/koma make-firmware /path/to/qrflect3 -o QRFLECT3
tools/koma/koma make-package /path/to/qrflect3 -o GRMOD.BIN
KOMA_FIRMWARE=/path/to/qrflect3 .venv/bin/python tools/koma/tests/run_tests.py [-k filter]
```

Additional subcommands: `package-delta` (encode a delta), `make-once` / `make-remove` (one-shot internal-memory installer/remover), `make-installer` (general card installer), and `make-loader` (card-loader firmware image).

- `--features` accepts feature names or named sets (`koma11` is the release set).
- `--opt FEATURE.OPTION=VALUE` sets feature options. Never enable `telemetry.cp15` on camera builds (`build` blocks it without `--emulator-only`).
- In a feature set, `widefs_init` must run before features that open card files (`clockkeep`, `settingsio`, `telemetry`), and `telemetry` runs last.

## Writing a feature

Add `features/<name>.py` exporting `NAME`, `SUMMARY`, `OPTIONS`, optional `ROWS`, and `make(opts) -> Feature`, then register it in `features/__init__.py`.

| Record kind | Field | Effect |
|---|---|---|
| Patch | `patches=[Patch(addr, before, after, why)]` | Overwrites `before` with `after` |
| Pointer | `pointers=[Pointer(addr, before, label, thumb, why)]` | Writes the resident address of `label` (+1 if `thumb`) |
| Redirect | `redirects=[Redirect(site, before, handler, why)]` | Exclusive `bl` rewrite at `site` |
| Hook | `hooks=[Hook(site, target, handler, next, why)]` | Chains on `bl target` in build order; original runs once |

Other `Feature` fields: `checks`, `source` (position-independent big-endian `arm7tdmi` Thumb in `llvm-mc` syntax), `init`, `blobs`, `settings`, `exports`, `requires`, `conflicts`, `transient=True`, and `smoke` (with optional `smoke_setup()`).

- Reach another feature's export as `$other.symbol` (list it in `requires`) and core symbols as `$koma.version`, `$koma.manifest`, `$koma.status`.
- Call firmware routines via `ldr r3, =0xADDR+1` then `bl call_r3` (never an absolute `bl`), and preserve `r4`–`r11`.
- Menu rows use bytes `0x1b8b5..0x1b8cf`, labels ≤ 16 chars (≤ 14 recommended), options ≤ 9 chars, stock-font glyphs only.
- Unit tests use `tools/koma/unitemu.py` (`Unit(link([...]).module)`) and live in `tools/koma/tests/test_<name>.py`.

## Layout

- `features/` — feature modules
- `vendor/` — assembler wrapper, module linker, menu builder
- `data/` — tone curves and look parameter tables
- `emu/` — Unicorn emulator harness for `smoke` and unit tests
- `tests/` — unit and release test suite
