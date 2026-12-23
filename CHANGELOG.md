[日本語](docs/ja/changelog.md)

# Changelog

## [1.1.0]

Koma 1.1 has not been tested on a camera yet. Updating from 1.0 does not need a firmware flash.

### Added

- Faster RAW saving: RAW + JPEG takes about 2-4 s per shot instead of 7-14 s, measured on one camera. The RAW (DNG) file is unchanged, byte for byte. By @workfriend.
- Install, update and remove Koma from the browser, with no app to install.
- Install Koma in the camera with a backup of the previous copy, a check of the result, and an installer that runs only once.
- MY SETTINGS recalls looks.
- ADJ. LOOK LIST in the CUSTOM tab chooses the looks on the ADJ. dial.
- The look editor marks changed values and shows each default.
- COPY FROM starts a custom slot from any look.
- Tethered shots appear in the app as soon as they are saved.

### Changed

- One camera menu: SHOOTING, CUSTOM and SETUP. The KOMA tab and MENU LAYOUT are gone.
- IMG SET is now IMAGE CONTROL, with color looks first.
- The look editor opens on three main settings, with the rest under DETAILS.
- STANDARD is Ricoh's NORMAL and can no longer be edited.
- Clearer names: SNAP FOCUS DIST., FULL PRESS SNAP, MIN. SHUTTER, LONG EXP. LIMIT, HIGHLIGHT ALERT, FOCUS PEAKING, BACK UP TO SD.
- The app matches the menu of the connected camera, 1.0 or 1.1, and converts looks when copying from 1.0 to 1.1.

### Fixed

- BACK UP TO SD checks the file it wrote.
- The app no longer restarts the camera or sends settings during a shot, an interval or remote control.
- Stopping an interval cancels a shot that has not started.
- Backups made from a running camera could be refused when restored.
- Damaged backups, and settings with looks in an unknown format, are refused.

## [1.0.0]

### Added

- KOMA tab in the camera menu, with 5-tab, stock-plus-KOMA and GR II menu layouts.
- Snap focus distances from 1 m to infinity, and full-press snap.
- Auto-ISO ceiling and slowest-shutter limit.
- Highlight alert and focus peaking.
- Long exposures up to 240 s.
- 21 looks in IMG SET: ten black-and-white, six color, STANDARD, SELECT and three custom slots.
- Per-look editing: tone curve, contrast, key, shadow, highlight, filter, toning, saturation, warmth, tint, sharpness, grain and vignette.
- Looks on the ADJ lever, and look preview on the LCD.
- FAT32 SDHC and SDXC card support.
- Battery log.
- Koma app: setup, looks, camera settings, photo import, tethered shooting with live view, and webcam.
- Settings backup, restore and copying between cameras.
- Installation with Homebrew on macOS and pipx on Linux and Windows.

### Fixed

- The date and time are restored after the camera loses them with the battery out.
- The second tethered session no longer stalls for 10 to 20 seconds.
