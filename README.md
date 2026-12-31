<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/koma-logo-dark.svg">
  <img src="docs/assets/koma-logo-light.svg" alt="Koma" width="320">
</picture>

[English](README.md) · [日本語](README.ja.md)

# Koma

Koma gives the original Ricoh GR DIGITAL (2005) the shooting features of the GRs that came after it, fixes two problems it has had for 21 years, and connects it to a desktop app over USB. Shoot tethered with live view, or use it as the webcam on your next Zoom call.

[Install Koma 1.1](https://overscanindustries.github.io/koma/) · [User guide](docs/user-guide.md) · [What’s new](CHANGELOG.md)

<img src="docs/assets/screens/look-editor.png" alt="Look editor for SHINJUKU: curve, contrast, filter, toning, sharpness and grain controls beside a preview" width="800">

## What it does

### Shooting features from later GRs

- Snap focus at six distances, 1 m to infinity.
- Full-press snap: press the shutter straight down and the camera fires at the snap distance without hunting for focus.
- Auto-ISO ceiling and slowest-shutter limit.
- Highlight alert and focus peaking on the LCD.
- Long exposures up to 240 s.
- Three menu tabs, SHOOTING, CUSTOM and SETUP, with Koma's settings beside Ricoh's.

### 21 looks

- Ten black-and-white looks, six color looks, STANDARD, SELECT (one color kept, the rest mono) and three custom slots, all in SHOOTING > IMAGE CONTROL.
- Hard and Soft Monotone from the GR III. Bleach Bypass built from a GR DIGITAL IV's.
- Every look except STANDARD is editable: eight tone curves, contrast, key, shadow, highlight, B&W filter, toning, saturation, warmth, tint, sharpness, grain and vignette.
- Choose which looks the ADJ. dial steps through.
- MY SETTINGS recalls a look with the rest of your settings.

### Fixes for the 2005 firmware

- The camera remembers the date and time. A stock GR DIGITAL forgets them when the battery has been out too long; Koma puts them back.
- RAW + JPEG saves in about 2 to 4 s instead of 7 to 14 s, measured on one camera.
- Use FAT32-formatted SDHC and SDXC cards for shooting.
- A battery log is written to the card.

### The Koma app

- Tethered shooting with live view.
- Webcam, through OBS Virtual Camera.
- Photo import.
- Look editing on your last photo, sent to the camera.
- Backup and restore of every camera setting, and copying them to another GR DIGITAL.

## Why "Koma"

コマ (*koma*) is Japanese for a single frame of film: one exposure, the smallest unit of a photograph. Ricoh's firmware counts every picture in koma, in strings such as `f_cur_koma_no`, `f_dcim_new_koma` and `Rec Koma NO`. The name was already there.

## Supported hardware

**For the original Ricoh GR DIGITAL (2005) only.**

<img src="docs/assets/gr-digital.jpg" alt="The original Ricoh GR DIGITAL from the front, with the GR DIGITAL badge beside the lens" width="400">

<sub>Photo: [yoppy](https://commons.wikimedia.org/wiki/File:Ricoh_GR_Digital_-_128675954.jpg), CC BY 2.0</sub>

## Install

You need Ricoh's 2.40 update file ([download from Ricoh](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html)), a card reader and an SD card of 2 GB or less.

> Flashing modified firmware can make a camera unusable.

**[Install Koma in your browser](https://overscanindustries.github.io/koma/)** with Chrome or Edge on a computer. There is nothing to install, and the files you choose stay in the browser. The same page removes Koma and restores Ricoh's firmware.

Or:

- Download [`koma-setup.html`](tools/komaset/web/koma-setup.html) and open it as a local file.
- Use the Koma app below. It also handles setup.

Updating from 1.0? You can keep your existing firmware. [Update instructions](docs/install.md#update-from-koma-10) · [Limitations](docs/limitations.md)

## The app

The app adds tethered shooting, the webcam, photo import and look editing over USB. Install it with [pipx](https://pipx.pypa.io):

```sh
pipx install https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl
```

macOS needs `brew install pipx libusb` first. Linux and Windows need one extra USB step: see [installation](docs/install.md).

```sh
koma
```

Set the camera's USB CONNECTION to ORIGINAL, turn it on, then connect USB. `koma --tray` keeps a tray icon; `koma doctor` checks USB.

## Screens

| | |
|---|---|
| <img src="docs/assets/screens/looks.png" alt="Looks: the 21 looks drawn on the last photo, with MONO selected" width="400"> | <img src="docs/assets/screens/overview-dark.png" alt="The Koma app's overview: the connected camera, its current look (MONO), firmware and Koma versions, and the last photo" width="400"> |
| Pick a look. The camera shows it in IMAGE CONTROL. | See the camera, its current look and the last photo. |
| <img src="docs/assets/screens/shoot.png" alt="Shoot: live view from the camera with exposure, ISO and white balance, a shutter button and the photos taken this session" width="400"> | <img src="docs/assets/screens/photos.png" alt="Photos: the camera's photos grouped by day, with an Import button" width="400"> |
| Shoot tethered with live view. | Import new photos from the card. |
| <img src="docs/assets/screens/settings.png" alt="Settings: the camera's menu rows with two pending changes and Review and Apply buttons" width="400"> | <img src="docs/assets/screens/webcam.png" alt="Webcam: the camera's picture shown as OBS Virtual Camera, with steps for the call app" width="400"> |
| Change camera settings and back them up. | Use the camera as a webcam. |

## Documentation

[Install](docs/install.md) · [User guide](docs/user-guide.md) · [Limitations](docs/limitations.md) · [Host tools](docs/host-tools.md) · [How it works](docs/how-it-works.md) · [Building](docs/building.md) · [Versions](docs/versioning.md) · [Internals](docs/internals/README.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

## Credits

The reverse-engineering work is described in [how it works](docs/how-it-works.md).

Koma is not affiliated with Ricoh. Ricoh and GR are trademarks of Ricoh Imaging, used to identify the camera.

## Licence

Koma is maintained by Overscan Industries under the [MIT licence](LICENSE). Ricoh's firmware and software are not covered by it.
