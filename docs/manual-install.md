[日本語](ja/manual-install.md)

# Manual installation

For guided setup, see [installation](install.md). You need a GR DIGITAL on firmware 2.40, Ricoh's 2.40 update file (`qrflect3` or `gr-240.exe`, from [Ricoh](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html); hashes in [installation](install.md)), a charged battery, a card reader, an SD card of 2 GB or less and the tools in [building](building.md). Keep an untouched copy of Ricoh's update for restoration.

## Build and flash the firmware

```sh
tools/koma/koma make-firmware /path/to/qrflect3 -o QRFLECT3
```

Reading `gr-240.exe` needs `bsdtar`.

1. Copy `QRFLECT3` to the root of the small card. Put no other update file there; never copy `QRFLECT7`.
2. Set the dial to Movie. Hold UP and TELE, then hold PLAY for about 3 seconds until the LCD lights. Release, wait about 5 seconds, press RIGHT, then MENU/OK.
3. Do not cut power while the lamp blinks green.
4. After restart, the service version screen still reads `02.40`. A new photo's MakerNote firmware tag reads `240K1.0`; check with `exiftool -n -FirmwareVersion R00nnnnn.JPG`.

## Install Koma

Rebuild the package from Ricoh's file. The release ships it as `dist-release/koma-1.1.0.grmod.delta`, without Ricoh's bytes.

```sh
tools/koma/koma make-package /path/to/qrflect3 -o GRMOD.BIN
```

You can also build your own package as described in [building](building.md).

**On a card of 2 GB or less:** copy the package to the card root as `GRMOD.BIN` and turn the camera on. The menu tabs read SHOOTING, CUSTOM and SETUP.

**In the camera, for any card:** use the installer. It replaces only an earlier Koma release or an empty slot, and runs once.

```sh
tools/koma/koma make-package /path/to/qrflect3 -o KOMAPKG.BIN
tools/koma/koma make-package /path/to/qrflect3 --delta dist-release/koma-1.1.0-install.grmod.delta -o GRMOD.BIN
```

1. Copy both files to the root of an empty card of 2 GB or less.
2. Turn the camera on. Wait at least 60 seconds and until the card is idle, then turn it off. Do not cut power: the old copy is deleted before the new one is written.
3. Read `IROMINST.TXT` on the card. Success is `result=installed` or `result=recovered` with `dst_valid=1` and `copy_rc=0`, or `result=same`, and a last line `end=1`. With `unmounted` or `badsrc` nothing was written. With `restored`, the previous copy is back.
4. Keep `KOMABAK.BIN`, the previous copy, on your computer. Check that `GRMOD.BIN` is gone from the card: a copy on a card overrides the one in the camera.

If power was lost, finish the installation with the same card:

1. Copy `IROMINST.TXT` and `KOMABAK.BIN` to your computer, then remove `IROMINST.TXT` from the card. The installer does nothing while it is there.
2. Leave `KOMABAK.BIN` on the card if its SHA-256 is one of `previous` in `dist-release/koma-1.1.0.json`. Otherwise remove it, or replace it with a good copy you saved before.
3. Keep `KOMAPKG.BIN`. Copy the installer to the card as `GRMOD.BIN` last, then repeat steps 2 to 4 above. The result is `recovered`.

On another card, copy `KOMAPKG.BIN`, your good `KOMABAK.BIN` and then `GRMOD.BIN`.

| `result=` | What to do |
|---|---|
| `backup_fail` | Nothing in the camera changed. Move `KOMABAK.BIN` off the card and try again. |
| `unknown_prior` | Nothing in the camera changed. Add the `KOMABAK.BIN` you saved and try again. Without one, start Koma from a small card with the package as `GRMOD.BIN`. |
| `verify_fail` | There is no usable copy in the camera. Try again. |

## Update

Updating from Koma 1.0 needs only the package. On a card, replace `GRMOD.BIN`. In the camera, repeat the installer steps. No firmware flash is needed.

## Remove or restore

- On a card, delete `GRMOD.BIN`.
- In the camera, put the remover on an empty small card as `GRMOD.BIN` beside an empty file named `KOMARM.TXT`, start the camera as in step 2, and check `IROMINST.TXT` for `result=removed` and `end=1`:

  ```sh
  tools/koma/koma make-package /path/to/qrflect3 --delta dist-release/koma-1.1.0-remove.grmod.delta -o GRMOD.BIN
  ```

- To restore Ricoh's firmware, remove the internal copy first, then flash the untouched `qrflect3` as `QRFLECT3` with the steps above.

The 1.1 installer and remover have not been tested on a camera. See [limitations](limitations.md).

## If something goes wrong

- The menu is unchanged: check the file name, the card root and the firmware tag. SDHC and SDXC cards need Koma in the camera.
- The camera hangs: remove the battery and the card.

Koma's settings stay in the camera after removal. Ricoh's firmware ignores them.
