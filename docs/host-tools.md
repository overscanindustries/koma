[日本語](ja/host-tools.md)

# Host tools

Run `koma` to open the desktop app (`koma --tray` for the menu bar/system tray, `koma doctor` to check USB). See [docs/install.md](install.md#the-app).

> **Before connecting USB:** set **SETUP → USB CONNECTION = ORIGINAL**, turn the camera **on first**, then plug in the USB cable. USB does not power the camera; use a charged DB-60 battery or the AC-4c adapter for long sessions.

## Developer CLI tools

All commands below run from a checkout configured as described in [docs/building.md](building.md).

- **`komabridge`** — Local HTTP bridge (`127.0.0.1:8765`) serving the Koma app and talking to the camera over USB. See [tools/komaset/bridge/README.md](../tools/komaset/bridge/README.md).
  ```sh
  .venv/bin/python tools/komaset/bridge/komabridge.py --real
  .venv/bin/python tools/komaset/bridge/komabridge.py --mock --mock-tether --mock-hw
  ```
- **`komacam`** — Streams live view as MJPEG on `127.0.0.1:8770` for OBS Browser Source or `pyvirtualcam`. See [tools/komacam/README.md](../tools/komacam/README.md).
  ```sh
  .venv/bin/python tools/komacam/komacam.py --spawn real
  ```
- **`komaset`** — Converts 4 KB settings blocks (`PARAM.CUR`, `PARAM.SAV`, `PARAM.DAT`) to and from plain text, diffs, and merges between bodies. See [tools/komaset/README.md](../tools/komaset/README.md).
- **`grdusb`** — Low-level USB client for ORIGINAL mode. See [tools/grdusb/README.md](../tools/grdusb/README.md).
