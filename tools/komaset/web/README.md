# Koma Setup page

`koma-setup.html` installs, updates and uninstalls Koma with a card reader, and edits a camera settings file. One file holds the page and Koma's files. It never sends anything to a server.

The page holds none of Ricoh's bytes. Each Koma file is a delta. The page rebuilds it from the user's own copy of Ricoh's 2.40 update and checks its SHA-256 before it writes to the card.

## Open it

- Hosted: https://overscanindustries.github.io/koma/. Tasks that need a USB connection are left out.
- As a file: open `koma-setup.html` in Chrome or Edge. Other browsers cannot write to a card.
- From the bridge: `python3 tools/komaset/bridge/komabridge.py --mock --mock-tether`, then http://localhost:8765/legacy.

## Files

| File | Contents |
|---|---|
| `flasher.json` | The release in the page and its firmware delta |
| `bundle_install.py` | Puts `dist-release/koma-<release>.json` and its deltas into the page; builds the hosted site |
| `firmware-1.0.delta` | Ricoh 2.40 to the Koma 1.0 firmware |
| `ricoh-blocks.bin` | Hashes that find Ricoh's bytes without Ricoh's file |

After a change to the release files:

```sh
python3 tools/komaset/web/bundle_install.py             # write the page
python3 tools/komaset/web/bundle_install.py --release   # check that it is complete
```

The page embeds a copy of `../settings-map.json` and of the app's `engine.js`; `test_web_parity.py` and `test_engine_module.py` fail when they differ.

## Publish

Run the "Installer page" workflow (`.github/workflows/pages.yml`) from the Actions tab. It checks the page, then deploys it. To see the same files locally:

```sh
python3 tools/komaset/web/bundle_install.py --site site/koma
python3 -m http.server -d site 8000                     # http://localhost:8000/koma/
```

## Test

```sh
export KOMA_FIRMWARE=/path/to/qrflect3
python3 tools/komaset/web/test_flasher_bundle.py        # no Ricoh bytes; files match the release
python3 tools/komaset/web/test_e2e_flasher.py           # install, update, uninstall, restore (needs playwright)
python3 tools/komaset/web/test_e2e_browser.py           # settings tasks (needs playwright)
```

These use a simulated card and camera reports.
