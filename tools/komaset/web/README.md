# Koma Setup (browser installer)

`koma-setup.html` is a single-file browser installer that installs, updates, and uninstalls Koma using a card reader. Everything runs locally in your browser—nothing is uploaded.

The page contains no Ricoh bytes. Each Koma file is embedded as a delta and rebuilt locally from the user's own Ricoh 2.40 update (`gr-240.exe`), verified by SHA-256 before writing to the card.

## Open it

- **Hosted:** https://overscanindustries.github.io/koma/
- **Local:** open `koma-setup.html` in desktop Chrome or Edge (for in-camera installation) or any browser (for 2 GB SD-card download).

## Files

| File | Contents |
|---|---|
| `flasher.json` | Release version and firmware delta manifest |
| `bundle_install.py` | Embeds `dist-release/koma-<release>.json` and deltas into `koma-setup.html`; builds the hosted site |
| `firmware-1.0.delta` | Delta from stock Ricoh 2.40 to Koma 1.0 firmware |
| `ricoh-blocks.bin` | Block hashes used to verify no Ricoh bytes are embedded |

After updating release files:

```sh
python3 tools/komaset/web/bundle_install.py             # update koma-setup.html
python3 tools/komaset/web/bundle_install.py --release   # verify release completeness
```

## Publish & test

The **Installer page** workflow (`.github/workflows/pages.yml`) verifies and deploys the hosted page. To preview locally:

```sh
python3 tools/komaset/web/bundle_install.py --site site/koma
python3 -m http.server -d site 8000                     # http://localhost:8000/koma/
```

Run tests:

```sh
python3 tools/komaset/web/test_flasher_bundle.py        # bundle integrity & zero Ricoh bytes
python3 tools/komaset/web/test_e2e_flasher.py           # browser install/update/uninstall E2E (needs playwright)
python3 tools/komaset/web/test_engine_module.py         # settings engine parity with komaset.py
```
