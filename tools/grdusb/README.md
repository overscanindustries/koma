# `grdusb` — Low-level ORIGINAL-mode USB client

Minimal USB client for the original Ricoh GR DIGITAL (2005) in `ORIGINAL` USB mode, implementing the protocol documented in [docs/internals/07-usb-protocol.md](../../docs/internals/07-usb-protocol.md). Used as the transport layer underneath `komabridge`. Contains no Ricoh code or DLLs.

## Usage

Run from the repository root (requires `pyusb` and `libusb`). Every camera command requires `--live` (or `--mock` for simulation). `--dry-run` prints the planned USB requests without touching USB.

```sh
.venv/bin/python -m tools.grdusb list                                  # USB descriptors only
.venv/bin/python -m tools.grdusb --live ver                            # -VER
.venv/bin/python -m tools.grdusb --live info                           # -GCID, -GSID, -TIME, -DCAP /EXT0
.venv/bin/python -m tools.grdusb --live ls /EXT0/DCIM                  # -NLST /EXT0/DCIM
.venv/bin/python -m tools.grdusb --live get /EXT0/DCIM/100RICOH/RIMG0001.JPG photo.jpg
.venv/bin/python -m tools.grdusb --dry-run info
.venv/bin/python -m unittest tools.grdusb.test_grdusb -v
```

Every `--live` run writes a JSON-lines transfer log (`grdusb-<command>-<UTC>.jsonl`, override with `--transfer-log FILE`) and refuses to overwrite existing files.

## Safety gates

- **Device check:** refuses any device that does not match `05ca:2218`, vendor class, endpoints `0x81`/`0x02`/`0x83`, and expected descriptor strings.
- **Version & camera-ID gates:** `--require-version VV.VV` sends `-VER` first and exits 2 on mismatch; `--require-camera-id ID` verifies `-GCID` matches.
- **Internal memory (`/IROM`):** refused by default; requires `--allow-internal` and `--require-version` (or `--include-internal` on `info`).
- **Batch copy (`get-many`):** copies regular files in a remote directory, handles duplicate 8.3 names, and writes `grdusb-manifest.json` with SHA-256 hashes.
- **Error handling:** on any timeout, short write, or malformed frame, `grdusb` stops immediately, releases the interface, and instructs you to power-cycle the camera.

## Staging official updates (`stage-update`)

Copies a pinned official Ricoh update set to `/EXT0` over USB (with full `RETR` readback verification) without flashing—flashing still requires Ricoh's keyed power-on. Requires `--require-version`, `--require-camera-id`, and `--i-understand-this-writes-the-card`.
