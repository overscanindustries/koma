<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/koma-logo-dark.svg">
  <img src="docs/assets/koma-logo-light.svg" alt="Koma" width="320">
</picture>

[English](README.md) · [日本語](README.ja.md)

# Koma

Custom firmware and desktop app for the original **Ricoh GR DIGITAL (2005)**. Koma brings modern GR shooting controls, 21 film-style looks, faster RAW saving, large SD card support, and USB tethering and webcam tools to a 20-year-old camera.

[Install Koma 1.1](https://overscanindustries.github.io/koma/) · [User guide](docs/user-guide.md) · [What’s new](CHANGELOG.md)

<img src="docs/assets/screens/look-editor.png" alt="Look editor for SHINJUKU: curve, contrast, filter, toning, sharpness, and grain controls beside a preview" width="800">

## What Koma adds

### Shooting controls

- **Snap focus** at six distances (`1 m` to `∞`).
- **Full-press snap:** press the shutter straight down to fire at your snap distance without autofocus hunting; a half-press still autofocuses.
- **Auto-ISO ceiling** (`200`–`1600`) and **minimum shutter speed** (`1/250`–`1/2`) before Auto ISO rises.
- **Highlight alert** and **focus peaking** (`RED` or `YELLOW`) on the LCD.
- **Long exposures** up to 240 s.
- **Cleaner menu:** three tabs (`SHOOTING`, `CUSTOM`, `SETUP`) with Koma's controls beside Ricoh's and faster key response.

### 21 looks

- **17 built-in looks + 3 custom slots + `STANDARD`:** 10 black-and-white looks, 6 color looks, `SELECT` (keeps one chosen hue, turns the rest monochrome), `STANDARD`, and `CUSTOM 1`–`3` in `SHOOTING → IMAGE CONTROL`.
- Includes GR III-style Hard and Soft Monotone and GR DIGITAL IV-style Bleach Bypass.
- **On-camera look editor:** adjust tone curves, contrast, key, highlights, shadows, B&W filter, toning, saturation, warmth, tint, sharpness, grain, and vignette on every look except `STANDARD`.
- **Custom `ADJ.` dial list** and full **`MY SETTINGS`** recall.

### Fixes for the 2005 firmware

- **Remembers date and time** even after the battery has been out.
- **~3× faster RAW + JPEG saving:** 2–4 s per shot instead of 7–14 s (with byte-identical DNG output).
- **SDHC and SDXC cards up to 64 GB** (FAT32), instead of being limited to 2 GB.

### The Koma app

- **Tethered shooting** with live view and interval shooting.
- **Webcam** over USB via OBS Virtual Camera.
- **Photo import** from the camera card.
- **Live look editing** previewed on your last photo and sent to the camera.
- **Settings backup, restore, and body-to-body transfer** (preserving per-body calibration).

## Supported hardware

> [!WARNING]
> **Not for the Ricoh GR, GR II, GR III, or GR IV**, or the GR DIGITAL II–IV. Koma runs only on the original **2005 Ricoh GR DIGITAL**.

<img src="docs/assets/gr-digital.jpg" alt="The original Ricoh GR DIGITAL from the front, with the GR DIGITAL badge beside the lens" width="380">

<sub>Photo: [yoppy](https://commons.wikimedia.org/wiki/File:Ricoh_GR_Digital_-_128675954.jpg), CC BY 2.0</sub>

## Install

You need Ricoh's official 2.40 update file ([download from Ricoh](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html)), a card reader, a charged battery, and one empty **standard SD card (2 GB or less)**.

**[Install Koma in your browser](https://overscanindustries.github.io/koma/)** using desktop **Chrome** or **Edge**. Nothing is uploaded—Setup builds and verifies Koma locally in your browser. The same page removes Koma and restores stock Ricoh 2.40.

You can also download [`koma-setup.html`](tools/komaset/web/koma-setup.html) locally, or install from the Koma app below.

Updating from Koma 1.0? No firmware flash is needed—your looks and settings stay intact. [Install & update guide](docs/install.md) · [Limitations](docs/limitations.md)

> Flashing modified firmware carries risk; you do so at your own risk.

## The app

The desktop app adds tethered shooting, webcam support, photo import, and look editing over USB. Install it with [pipx](https://pipx.pypa.io):

```sh
pipx install "koma-gr[tray,webcam] @ https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl"
```

- **macOS:** run `brew install pipx libusb` first.
- **Linux & Windows:** one extra USB setup step is needed—see [docs/install.md](docs/install.md#the-app).

Run the app:

```sh
koma
```

On the camera, set **SETUP → USB CONNECTION = ORIGINAL**, turn the camera **on first**, then plug in USB. Use `koma --tray` for a menu bar / system tray icon and `koma doctor` to check USB setup.

## Screens

| | |
|---|---|
| <img src="docs/assets/screens/looks.png" alt="Looks: the 21 looks drawn on the last photo, with MONO selected" width="400"> | <img src="docs/assets/screens/overview-dark.png" alt="The Koma app overview: connected camera, current look (MONO), firmware and Koma versions, and last photo" width="400"> |
| Pick a look and preview it on your last photo. | See the connected camera, active look, and last shot. |
| <img src="docs/assets/screens/shoot.png" alt="Shoot: live view from the camera with exposure, ISO, white balance, shutter button, and session photos" width="400"> | <img src="docs/assets/screens/photos.png" alt="Photos: camera photos grouped by day, with an Import button" width="400"> |
| Shoot tethered with live view. | Import new photos from the card. |
| <img src="docs/assets/screens/settings.png" alt="Settings: camera menu rows with two pending changes and Review and Apply buttons" width="400"> | <img src="docs/assets/screens/webcam.png" alt="Webcam: camera picture shown as OBS Virtual Camera, with steps for the call app" width="400"> |
| Edit and back up camera settings. | Use the camera as a webcam. |

## Why "Koma"

コマ (*koma*) is Japanese for a single frame of film—one exposure, the smallest unit of a photograph. Ricoh's firmware counts every picture in koma (`f_cur_koma_no`, `f_dcim_new_koma`, `Rec Koma NO`). The name was already there.

## Documentation

[Install](docs/install.md) · [User guide](docs/user-guide.md) · [Limitations](docs/limitations.md) · [Host tools](docs/host-tools.md) · [How it works](docs/how-it-works.md) · [Building](docs/building.md) · [Versions](docs/versioning.md) · [Internals](docs/internals/README.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

## License

Koma is maintained by Overscan Industries under the [MIT license](LICENSE). Ricoh's firmware, update files, and software belong to Ricoh and are not included or covered by this license.

Koma is an independent project and is not affiliated with, endorsed by, or supported by Ricoh. Ricoh and GR are trademarks of Ricoh Imaging, used only to identify the camera.
