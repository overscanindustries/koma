# Contributing

Create a Python environment and install dependencies:

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

The app needs Python 3.10 or newer. Node is needed to build its interface. Building firmware features needs the toolchain in [building](docs/building.md).

Run tests with:

```sh
python tools/check.py test
```

## Offline release check

Install `requirements-release.txt` in the virtual environment, run `npm ci` in `tools/komaapp`, and install Chrome or Chromium, Tk and the [firmware toolchain](docs/building.md). Set `KOMA_FIRMWARE` to the full stock 2.40 `qrflect3` file and `KOMA_RICOH_EXE` to the original `gr-240.exe`. Use absolute paths.

Run `python tools/check_release.py` from the checkout. It rebuilds in temporary storage, compares release files, runs the complete simulated interruption sweep and checks the app, setup page, bridge, launcher and packaging. The test summary flags skipped cases. Smoke output distinguishes installation checks from exercised hooks. On macOS the launcher runs Tk and AppKit in separate processes.

For Homebrew, run `python packaging/check_formula.py dist/koma_gr-1.1.0.tar.gz /path/to/Formula/koma.rb --render` with the final source archive and a new output path. Run it again without `--render` against the exact file to publish. Stop if verification fails. The repository template intentionally contains a placeholder.

When reporting a camera result, include the camera model, firmware tag from the menu, steps, expected result and actual result. Never commit camera serial numbers or personal data.

Koma is developed with AI assistance; every change is reviewed and hardware results are tested by the maintainer.
