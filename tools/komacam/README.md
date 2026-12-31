# `komacam` — GR DIGITAL as a webcam

Turns the GR DIGITAL's USB live view (via `komabridge`) into an MJPEG stream (`127.0.0.1:8770`), an OBS Browser Source, a virtual camera (`--vcam`), or a frame dump (`--dump`).

Full host tools guide: [docs/host-tools.md](../../docs/host-tools.md).

## Quickstart

Set **SETUP → USB CONNECTION = ORIGINAL**, turn the camera **on first**, plug in USB, and run:

```sh
.venv/bin/python tools/komacam/komacam.py --spawn real
.venv/bin/python tools/komacam/komacam.py --spawn real --lcd-off --focus 1
```

Open **http://127.0.0.1:8770/** (add `?mirror=1` to mirror or `?fill=1` to crop to 16:9). Press **Ctrl-C once** to exit cleanly and leave remote mode.

### Using with OBS & Zoom

1. Start `komacam` (or turn on **Webcam** in the Koma app).
2. In OBS, add a **Browser** source at `http://127.0.0.1:8770/` (`1280×720`, uncheck **Shutdown source when not visible**), right-click → **Transform → Fit to screen**, and click **Start Virtual Camera**.
3. In Zoom or Meet, pick **OBS Virtual Camera** as your camera and use your computer's microphone (the GR DIGITAL has no USB audio).

## Key options

| Option | Purpose |
|---|---|
| `--spawn mock\|mock-tether\|real\|emu` | Start and stop `komabridge` automatically |
| `--port 8770` | Local HTTP port (`127.0.0.1` only) |
| `--mode 1\|0\|3` | `1`: 320×240 JPEG (default), `0`: 160×120 grey, `3`: 640×240 stretched to 640×480 |
| `--size 1280x720`, `--fit letterbox\|crop\|stretch` | Output sizing for `/hd.mjpg` and `--vcam` |
| `--look none\|bw\|hicon\|film`, `--grain 0..1.5` | Host-side looks |
| `--mirror`, `--overlay` | Mirror output / draw status HUD |
| `--focus 1\|1.5\|2\|2.5\|5\|inf`, `--af-once` | Set snap focus distance (requires `FOCUS = SNAP`) or run single AF |
| `--lcd-off`, `--ev X`, `--img-set ...` | Control LCD off, EV, or camera B&W mode over USB |
| `--vcam` | Feed `pyvirtualcam` directly (requires `pyvirtualcam` + `numpy` + `Pillow`) |
| `--dump DIR` | Save frames and `index.csv` to disk |

## Endpoints (`127.0.0.1:8770`)

- `/` — auto-reconnecting fullscreen viewer (`?mirror=1`, `?fill=1`, `?src=hd`)
- `/stream.mjpg`, `/hd.mjpg`, `/raw.mjpg`, `/snapshot.jpg` — MJPEG streams and latest frame
- `POST /control` — runtime controls (`ev`, `img_set`, `te_tone`, `lcd`, `af`)
- `/status.json` — fps, state, and reconnect counters

## Tests

```sh
.venv/bin/python -m pytest -q tools/komacam/test_komacam.py
```
