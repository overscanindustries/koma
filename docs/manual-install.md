[日本語](ja/manual-install.md)

# Manual installation

For guided setup, see [docs/install.md](install.md). You need an original Ricoh GR DIGITAL (2005) on firmware 2.40, Ricoh's 2.40 update (`qrflect3` or `gr-240.exe` from [Ricoh](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html)), a charged battery, a card reader, an empty standard SD card (2 GB or less), and the build environment in [docs/building.md](building.md). Keep an untouched copy of Ricoh's update for restoration.

| File | SHA-256 |
|---|---|
| `gr-240.exe` | `e9257cbd89cd3f07163ef8700a9143121ecb69ecee94c1c935c7b7486fafa555` |
| `qrflect3` | `de00e03d563fd1bdd0a2a925761b1a029993425049841119e3e83eef990c783b` |

## 1. Build and flash the firmware

```sh
tools/koma/koma make-firmware /path/to/qrflect3 -o QRFLECT3
```

Reading `gr-240.exe` directly requires `bsdtar`.

1. Copy `QRFLECT3` to the root of the 2 GB card. Put no other update file there, and never copy `QRFLECT7`.
2. Set the mode dial to **Movie**. Hold **▲ Flash** and **Zoom +**, then hold **▶ Playback** for about 3 seconds until the LCD lights up. Release all three, wait about 5 seconds, press **RIGHT**, then **MENU/OK**.
3. Do not touch the camera or cut power while the lamp blinks green.
4. After restart, the service version screen still reads `02.40`. A new photo's MakerNote firmware tag reads `240K1.0` (`exiftool -n -FirmwareVersion R00nnnnn.JPG`).

## 2. Install Koma

Rebuild the Koma 1.1 package from Ricoh's file using the shipped delta (`dist-release/koma-1.1.0.grmod.delta`):

```sh
tools/koma/koma make-package /path/to/qrflect3 -o GRMOD.BIN
```

You can also build a custom package as described in [docs/building.md](building.md).

**Option A — Run from a 2 GB SD card:** copy `GRMOD.BIN` to the card root and turn the camera on. The menu tabs change to `SHOOTING`, `CUSTOM`, and `SETUP`.

**Option B — Install in internal memory (for any SD/SDHC/SDXC card):** build the package and the one-shot installer:

```sh
tools/koma/koma make-package /path/to/qrflect3 -o KOMAPKG.BIN
tools/koma/koma make-package /path/to/qrflect3 --delta dist-release/koma-1.1.0-install.grmod.delta -o GRMOD.BIN
```

1. Copy both files to the root of an empty standard SD card (2 GB or less).
2. Turn the camera on normally. Wait at least 60 seconds and until card activity stops, then turn it off. Do not cut power.
3. Check `IROMINST.TXT` on the card. Success is `result=installed` or `result=recovered` with `dst_valid=1` and `copy_rc=0` (or `result=same`), ending with `end=1`. With `unmounted` or `badsrc` nothing was written; with `restored`, the previous copy is back.
4. Save `KOMABAK.BIN` (your previous copy, if present) to your computer and confirm `GRMOD.BIN` was removed from the card (a `GRMOD.BIN` on a card overrides the internal copy).

### Recovering from a power cut

Finish the installation with the same card:

1. Copy `IROMINST.TXT` and `KOMABAK.BIN` to your computer, then delete `IROMINST.TXT` from the card (the installer skips running while it exists).
2. Keep `KOMABAK.BIN` on the card if its SHA-256 matches one of `previous` in `dist-release/koma-1.1.0.json`; otherwise remove it or replace it with a verified copy you saved earlier.
3. Keep `KOMAPKG.BIN`, copy the installer to the card as `GRMOD.BIN` last, and repeat steps 2–4 above. Success reports `result=recovered`.

On a different empty card, copy `KOMAPKG.BIN`, your verified `KOMABAK.BIN`, and then `GRMOD.BIN`.

| `result=` | What to do |
|---|---|
| `backup_fail` | Nothing in the camera changed. Move `KOMABAK.BIN` off the card and try again. |
| `unknown_prior` | Nothing in the camera changed. Add the `KOMABAK.BIN` you saved earlier and try again, or boot Koma from a 2 GB card as `GRMOD.BIN`. |
| `verify_fail` | No usable internal copy remains. Repeat the installer steps. |

## Update from Koma 1.0

Updating from Koma 1.0 replaces only the package—no firmware flash is needed. On a card, replace `GRMOD.BIN`. In internal memory, repeat Option B above.

## Remove or restore stock 2.40

- **From an SD card:** delete `GRMOD.BIN`.
- **From internal memory:** build the one-shot remover, copy it to an empty 2 GB card as `GRMOD.BIN` beside an empty file named `KOMARM.TXT`, power on normally for 60 seconds, and verify `IROMINST.TXT` shows `result=removed` and `end=1`:

  ```sh
  tools/koma/koma make-package /path/to/qrflect3 --delta dist-release/koma-1.1.0-remove.grmod.delta -o GRMOD.BIN
  ```

- **Restore stock Ricoh 2.40:** remove any internal copy first, then flash the untouched `qrflect3` as `QRFLECT3` using step 1.

## Troubleshooting

- **Menu unchanged:** verify the filename (`GRMOD.BIN`), card root placement, and firmware tag. SDHC/SDXC cards require Koma installed in internal memory.
- **Camera hangs:** remove the battery and the card.

Koma's settings remain in the camera after removal; stock Ricoh firmware ignores them.
