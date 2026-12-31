[日本語](ja/building.md)

# Building

Everything here runs on your computer and never touches a camera, card, or USB device.

## Setup

- **Python 3.10+** (3.12 recommended)
- **LLVM 20** (`llvm-mc` assembler for package builds), discovered in order: `$KOMA_LLVM`, Homebrew `llvm@20`, `/usr/lib/llvm-20/bin`, or `PATH`
- **`bsdtar`** (only needed to read Ricoh's `gr-240.exe` directly; preinstalled on macOS, `libarchive-tools` on Linux)

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Optional extras: `pytest`, `pyvirtualcam` (`komacam --vcam`), Playwright with Chrome (browser E2E tests), `exiftool`, and `libusb` for live USB modes.

## Firmware input

Koma's repository contains no Ricoh bytes. Build commands read your copy of Ricoh's 2.40 firmware via `--firmware PATH` or `KOMA_FIRMWARE=PATH`. `PATH` can be `qrflect3`, `gr-240.exe`, a zip containing `qrflect3`, or the bare payload (`qrflect3` without its 512-byte header). Every input is verified by SHA-256 (`koma smoke` requires the full `qrflect3`).

## Building a package & release

`tools/koma/koma` runs `python -m koma` from `.venv` (distinct from the installed `koma` desktop app).

```sh
tools/koma/koma list
tools/koma/koma build --firmware /path/to/qrflect3 --features koma11 -o koma11.grmod
tools/koma/koma inspect koma11.grmod
tools/koma/koma selfcheck koma11.grmod
tools/koma/koma smoke koma11.grmod
```

Rebuild all release deltas and refresh the browser installer:

```sh
KOMA_FIRMWARE=/path/to/qrflect3 tools/koma/koma make-release -o dist-release --modules build
python3 tools/komaset/web/bundle_install.py
```

| Command | Purpose |
|---|---|
| `koma list` | List all features, options, and named sets (`koma11` is the release set) |
| `koma build --features SET -o OUT` | Link a package and write `OUT.json` |
| `koma inspect OUT` | Decode a package and verify every before-byte against stock 2.40 |
| `koma selfcheck OUT` | Static (Capstone) and unit-emulator install, hook, and negative checks |
| `koma smoke OUT` | Boot the loader image in Unicorn, take one shot, verify every feature's hooks |
| `koma make-release` | Build all release packages and deltas in `dist-release/` |
| `koma make-firmware STOCK -o QRFLECT3` | Build the Koma 1.0 firmware image from stock 2.40 |
| `koma make-package STOCK -o GRMOD.BIN` | Rebuild a package from its shipped delta and stock 2.40 |

Never enable `telemetry.cp15` on a camera build—CP15 reads hang the camera core at boot (`build` refuses it without `--emulator-only`).

For package architecture, linker lint rules, and writing new features, see [docs/how-it-works.md](how-it-works.md) and [tools/koma/README.md](../tools/koma/README.md).

## Running tests

```sh
.venv/bin/python tools/check.py test       # fast offline suite
.venv/bin/python tools/check.py test-all   # full suite (includes Koma unit tests & komacam)
.venv/bin/python tools/check.py links      # check for broken markdown links
.venv/bin/python tools/check.py list       # list all discovered test modules
```

Run the Koma firmware test suite directly:

```sh
KOMA_FIRMWARE=/path/to/qrflect3 .venv/bin/python tools/koma/tests/run_tests.py [-k filter]
```

To build the desktop app UI (`tools/komaapp/dist/`), install Node and run `cd tools/komaapp && npm ci && npm run build`.
