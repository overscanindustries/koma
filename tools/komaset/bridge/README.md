# `komabridge` — Local USB bridge for the Koma app

Small local HTTP server (`127.0.0.1:8765`) built on `tools/grdusb` that serves the [Koma app](../../komaapp/README.md) and connects it to a Ricoh GR DIGITAL in `ORIGINAL` USB mode.

User guide and USB prerequisites: [docs/host-tools.md](../../../docs/host-tools.md).

## Quickstart

```sh
.venv/bin/python tools/komaset/bridge/komabridge.py --real                          # real camera (power ON before USB)
.venv/bin/python tools/komaset/bridge/komabridge.py --mock --mock-tether --mock-hw  # simulated camera
.venv/bin/python tools/komaset/bridge/komabridge.py --emu                           # Unicorn emulator (needs KOMA_FIRMWARE)
```

Then open **http://localhost:8765/**.

- **Phone mode (`--lan` or Settings → Use on your phone):** Adds a LAN listener with a one-time QR pairing code and per-phone token (`?token=` or `X-Koma-Token`). Use only on a trusted network.
- **Hardware self-test (`--selftest`):** Runs a one-shot USB diagnostic and writes `report.md`, `report.json`, and captured files to `--out` (default `~/koma-session`).

## HTTP endpoints

| Endpoint | Purpose |
|---|---|
| `GET /`, `/settings-map.json`, `/api` | Serves the Koma app, settings map, and endpoint list |
| `GET /status` | Connection state, firmware version, USB mode, live/OSD/interval/webcam counters |
| `GET /settings`, `POST /settings` | Read `PARAM.CUR` / write validated `PARAM.DAT` with readback check |
| `GET /photos`, `GET /photos/<dir>/<file>[?thumb=1]` | List and download card JPEGs |
| `GET /photos/import`, `POST /photos/import`, `POST /photos/folder` | Background photo import with SHA-256 verification and folder configuration |
| `POST /tether/start`, `/tether/stop`, `/tether/focus`, `/tether/shoot[?fetch=1]` | Remote mode and tethered capture |
| `POST/GET/DELETE /tether/interval` | Interval shooting schedule |
| `GET /live?mode=0\|1\|2`, `/live/frame`, `/live/status`, `POST /live/stop` | MJPEG/PNG live view (0: grey, 1: 320×240 JPEG, 2: OSD overlay) |
| `GET /keys`, `POST /keys`, `POST /keys/tap`, `POST /dial` | Remote button and mode-dial control |
| `GET /ram`, `POST /ram`, `POST /ram/batch` | Live settings RAM reads/writes (`-KGET`/`-KSET`, allowlisted ranges only) |
| `GET /webcam`, `POST /webcam/start`, `POST /webcam/stop`, `GET /webcam/preview` | Built-in `komacam` webcam lifecycle and preview |
| `GET /phone`, `POST /phone/on`, `/phone/off`, `/phone/revoke`, `/phone/pair` | Runtime phone pairing over local Wi-Fi |
| `POST /reboot` | Sends `-CCTL poff,5` when idle |

## Safety & write allowlist

All write commands go through `WRITE_ALLOWLIST` and `-KSET` range/value validation (`WriteRefused` with no override):
- Only `/EXT0/PARAM.DAT` (4,096 B, valid `MG1H` magic and checksum) can be written with `-STOR`.
- Power, USB, and PTP-switch key codes (`6`, `7`, `8`, `9`, `24`, `36`) are blocked.
- Internal memory (`/IROM`) is never read or written by the bridge.

## Tests

```sh
python3 tools/komaset/bridge/test_komabridge.py
python3 tools/komaset/bridge/test_selftest.py
```
