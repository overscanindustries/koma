# Contributing

## Development setup

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

- **Desktop app UI:** requires Node (`cd tools/komaapp && npm ci && npm run build`).
- **Firmware packages:** requires LLVM 20 and your own copy of Ricoh's 2.40 firmware (see [docs/building.md](docs/building.md)).

## Running tests

```sh
.venv/bin/python tools/check.py test       # fast offline suite
.venv/bin/python tools/check.py links      # verify no broken markdown links
```

For a full release check (including rebuilding release deltas, browser installer checks, and packaging), install `requirements-release.txt`, set `KOMA_FIRMWARE` (path to `qrflect3`) and `KOMA_RICOH_EXE` (path to `gr-240.exe`), and run:

```sh
.venv/bin/python tools/check_release.py
```

## Reporting issues

When reporting a camera issue, include the camera model, Koma version from **SETUP → KOMA VERSION**, steps to reproduce, expected behavior, and actual behavior. Never commit camera serial numbers, personal data, or Ricoh firmware bytes.

Koma is developed with AI assistance; every change is reviewed by the maintainer.
