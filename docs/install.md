[日本語](ja/install.md)

# Install

You can put Koma on the camera [from the browser](#in-the-browser), with [the app](#the-app) or [by hand](manual-install.md).

You need:

- an original GR DIGITAL (2005) with a fully charged battery
- a card reader and an empty, camera-formatted SD card of 2 GB or less for setup. Keep your photos on a separate card
- Ricoh's 2.40 update, [`gr-240.exe`](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/exe/gr-240.exe), from [Ricoh's GR DIGITAL firmware page](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html). Leave it unopened. The `qrflect3` file inside it also works

| File | SHA-256 |
|---|---|
| `gr-240.exe` | `e9257cbd89cd3f07163ef8700a9143121ecb69ecee94c1c935c7b7486fafa555` |
| `qrflect3` | `de00e03d563fd1bdd0a2a925761b1a029993425049841119e3e83eef990c783b` |

> Flashing modified firmware can make the camera unusable. Never cut power during an update or installation, and keep your backup and the setup card.

## In the browser

Open **[Koma Setup](https://overscanindustries.github.io/koma/)** in Chrome or Edge on a computer. Or download [`koma-setup.html`](../tools/komaset/web/koma-setup.html) and open it as a local file. The files you choose stay in the browser.

### First installation

1. Choose **Install Koma**, then **Get started**. Setup shows how to read the camera's firmware version.
2. Back up the card, then choose Ricoh's `gr-240.exe`. Setup builds Koma from it and writes the card.
3. Start the camera's update with the buttons shown. It takes about three minutes. Leave the camera on until playback returns, then turn it off with the card in.
4. Turn the camera on normally. Koma installs itself in the camera. There is no completion screen: wait at least a minute and until the card is idle, then turn it off.
5. Put the card back in the computer. Setup reads the camera's report and saves the backup.
6. Start the camera without a card and check SETUP > KOMA VERSION.

If the camera has firmware earlier than 2.40, choose **Earlier than 2.40**. Setup installs Ricoh's update first.

### Update from Koma 1.0

Choose **Install Koma**, then **I already use Koma**, and select a new, unedited photo from the camera. Setup still needs Ricoh's file, because it does not include Ricoh's code. The camera's firmware is not flashed again, and your looks and settings stay.

If the camera starts Koma from `GRMOD.BIN` on a card, that copy overrides the one in the camera. Remove it from the card after updating.

### If power is lost during installation

Keep the setup card and its files. If the camera is still writing, leave the power on. Once it is off, put the card in your computer and choose **The power went off** or **Finish an interrupted installation**. Save the report and any backup to your computer. If Setup cannot match the card to this session, keep the original unchanged and follow the prompts with a separate empty card.

A file named `KOMABAK.BIN` may be incomplete. Only use a backup that Setup verified. To start the previous version from that backup, copy it to a separate empty card of 2 GB or less as `GRMOD.BIN`. If Setup asks for a verified backup you don't have, stop and see [manual recovery](manual-install.md).

### Everyday cards

With Koma in the camera, cards need no Koma files. Cards over 2 GB must be FAT32 with 16 KB or 32 KB clusters; the camera refuses 4 KB and 8 KB. If a card does not work, back it up and use SETUP > FORMAT [CARD] in the camera. This erases the card.

### Keep Koma on the card instead

Under **Advanced options**, choose **Use an SD card**. Koma then runs only with that card, which must be 2 GB or less.

### Uninstall

Choose **Uninstall Koma**. Setup removes Koma from the camera, checks the report, then restores Ricoh's 2.40 firmware.

## The app

The app needs Python 3.10 or newer and libusb. Run `koma` to open it at `http://localhost:8765/`; press Ctrl-C to quit. Use `koma --tray` to run it in the menu bar or system tray.

For the tray icon and the webcam, use this on any system:

```
pipx install "koma-gr[tray,webcam] @ https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl"
```

To update an app you installed earlier, add `--force`. If you installed it with Homebrew, run `brew uninstall koma` first.

### macOS

```
brew install pipx libusb
pipx install https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl
```

### Linux

```
pipx install https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl
```

libusb is usually installed already; if `koma doctor` says it is not, install it (Debian and Ubuntu: `sudo apt install libusb-1.0-0`).

Run `koma --install-udev-rule` to install the required udev rule. It asks for an administrator password. To install it by hand, save this line as `/etc/udev/rules.d/70-koma-gr.rules`:

```
SUBSYSTEM=="usb", ATTR{idVendor}=="05ca", ATTR{idProduct}=="2218", TAG+="uaccess"
```

then run `sudo udevadm control --reload-rules && sudo udevadm trigger` and replug the camera.

### Windows

Install [pipx](https://pipx.pypa.io) (`py -m pip install --user pipx`, then `py -m pipx ensurepath` and open a new terminal), then:

```
pipx install https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl
```

libusb comes with the package.

Windows also needs the WinUSB driver for the camera, once per computer:

1. On the camera, set SETUP > USB CONNECTION to ORIGINAL. Turn the camera on, then plug in the USB cable.
2. Download Zadig from [zadig.akeo.ie](https://zadig.akeo.ie) and run it.
3. Choose Options > List All Devices, then pick the device whose USB ID reads `05CA 2218` (it may show as GR DIGITAL or with no name).
4. Set the driver to WinUSB and click Install Driver (or Replace Driver).
5. Run `koma doctor`. The `camera driver` line should read WinUSB.

To undo, uninstall the device in Device Manager and tick the box that deletes its driver.

### Check

Run `koma doctor` to check USB dependencies and drivers. The camera does not need to be plugged in.

### Set up the camera with the app

Open the app and follow setup. For a camera that already runs Koma 1.0, open Settings > Update Koma. The update needs no firmware flash.

<img src="assets/screens/setup-ricoh-file.png" alt="Setup step Prepare card: Choose Ricoh's file, with a link to Ricoh's download page" width="640">

Choose Ricoh's file when setup asks for it.

<img src="assets/screens/setup-card.png" alt="Setup step Prepare card: the card is written and read back, and the card is ready" width="640">

Setup writes the firmware to the card and reads it back.

<img src="assets/screens/setup-buttons.png" alt="Setup step Install Koma: a drawing of the camera's back with the three buttons to hold numbered" width="640">

Setup shows each button to press on the camera.

<img src="assets/screens/setup-writing.png" alt="Setup step Install Koma: the camera writes the Koma firmware, with a timer and a warning to keep the camera on" width="640">

Do not touch the camera or cut power while the lamp blinks.

Choose **On this card** to keep Koma on the setup card. Choose **In the camera** to use Koma with other cards, including FAT32 SDHC and SDXC cards. The camera's updater needs the small card for setup in either case.

<img src="assets/screens/setup-where.png" alt="Setup step Install Koma: choose where Koma goes, On this card or In the camera" width="640">
