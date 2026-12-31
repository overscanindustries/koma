[日本語](ja/install.md)

# Install

Install Koma [in your browser](#in-the-browser), with [the desktop app](#the-app), or [manually](manual-install.md).

## What you need

- An original **Ricoh GR DIGITAL (2005)** with a **fully charged battery**.
- A card reader and one empty, camera-formatted **standard SD card (2 GB or less)** for setup (keep your photos on a separate card).
- Ricoh's official 2.40 update, [`gr-240.exe`](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/exe/gr-240.exe), from [Ricoh's GR DIGITAL firmware page](https://www.ricoh-imaging.co.jp/english/r_dc/download/firmware/grd/win.html). Leave it unopened (even on macOS)—Setup reads it directly.

> [!IMPORTANT]
> Never cut power or open the battery door during a firmware update or installation, and keep your setup card and backup safe.

## In the browser (recommended)

Open **[Koma Setup](https://overscanindustries.github.io/koma/)** in desktop **Chrome** or **Edge** (or download [`koma-setup.html`](../tools/komaset/web/koma-setup.html) locally). Everything runs in your browser; nothing is uploaded.

### First-time installation

1. Click **Install Koma**, then **Get started**. Setup shows how to check your camera's firmware version.
2. Back up and format your 2 GB setup card in the camera, then select Ricoh's `gr-240.exe`. Setup builds and verifies Koma locally and writes the setup card.
3. Run the camera's firmware update using the button combination shown (**Movie** dial → hold **▲ Flash** + **Zoom +**, then **▶ Playback** → **RIGHT** → **MENU/OK**). Wait about 3 minutes until playback returns, then power off with the card still inside.
4. Turn the dial to a photo mode and power on normally. Koma installs itself into internal memory. There is no completion screen: wait at least a minute until card activity stops, then power off.
5. Put the card back in your computer. Setup verifies the installation report and saves your backup.
6. Power on the camera **without a card** and confirm **SETUP → KOMA VERSION** shows `2.40K1.1`.

If your camera is on firmware earlier than 2.40, choose **Earlier than 2.40**—Setup upgrades it to stock 2.40 first.

### Update from Koma 1.0

Click **Install Koma**, then **I already use Koma**, and choose a recent unedited photo from the camera. Setup still asks for Ricoh's `gr-240.exe` to build the package locally, skips the firmware flash, and keeps your looks and settings.

If you previously booted Koma from `GRMOD.BIN` on a shooting card, remove that file after updating—a card copy overrides the internal copy.

### Everyday cards (SD, SDHC, SDXC)

Once Koma is installed in the camera, shooting cards need no Koma files.

- Cards over 2 GB must be **FAT32 with 16 KB or 32 KB clusters** (exFAT and 4 KB / 8 KB clusters are not supported).
- If a card isn't recognized, back up its files first and format it in the camera using **SETUP → FORMAT [CARD]** (never choose internal memory).

### Keep Koma on a 2 GB SD card instead

Under **Advanced options**, choose **Use an SD card**. Koma then loads only when that card (2 GB or less) is inserted.

### If power is lost during installation

Keep the setup card and its files untouched. Once the camera is off, put the card back in your computer and click **The power went off** or **Finish an interrupted installation**. Setup saves the report and any verified backup, then resumes cleanly. Only use a `KOMABAK.BIN` verified by Setup; see [manual recovery](manual-install.md#recovering-from-a-power-cut) if needed.

### Uninstall and restore stock 2.40

Click **Uninstall Koma** in Koma Setup. Setup removes Koma from internal memory, checks the report, and restores stock Ricoh 2.40.

## The app

The Koma desktop app requires Python 3.10+ and `libusb`.

```sh
pipx install "koma-gr[tray,webcam] @ https://github.com/overscanindustries/koma/releases/download/v1.1.0/koma_gr-1.1.0-py3-none-any.whl"
```

Add `--force` when upgrading an earlier installation.

- **macOS:** run `brew install pipx libusb` first.
- **Linux:** install `libusb` if needed (Debian/Ubuntu: `sudo apt install libusb-1.0-0`), then run `koma --install-udev-rule` (or save `SUBSYSTEM=="usb", ATTR{idVendor}=="05ca", ATTR{idProduct}=="2218", TAG+="uaccess"` to `/etc/udev/rules.d/70-koma-gr.rules` and run `sudo udevadm control --reload-rules && sudo udevadm trigger`).
- **Windows:** install [pipx](https://pipx.pypa.io) (`py -m pip install --user pipx && py -m pipx ensurepath`, then open a new terminal). `libusb` is bundled. Install the WinUSB driver once per computer using [Zadig](https://zadig.akeo.ie):
  1. On the camera, set **SETUP → USB CONNECTION = ORIGINAL**, turn the camera **on**, then plug in USB.
  2. In Zadig, choose **Options → List All Devices**, select USB ID `05CA 2218`, set the driver to **WinUSB**, and click **Install Driver** (or **Replace Driver**).

### Run & check USB

```sh
koma doctor   # verify USB dependencies and drivers
koma          # open the app at http://localhost:8765/ (Ctrl-C quits)
koma --tray   # run in the menu bar / system tray
```

> [!TIP]
> Always set **SETUP → USB CONNECTION = ORIGINAL**, turn the camera **on first**, and then plug in the USB cable.

### Set up the camera from the app

Open `koma` and follow the guided setup (or open **Settings → Update Koma** to update from 1.0 without reflashing).

| | |
|---|---|
| <img src="assets/screens/setup-ricoh-file.png" alt="Choose Ricoh's 2.40 file" width="400"> | <img src="assets/screens/setup-card.png" alt="Card written and verified" width="400"> |
| Choose Ricoh's 2.40 file. | Setup writes and verifies the card. |
| <img src="assets/screens/setup-buttons.png" alt="Button combination on the back of the camera" width="400"> | <img src="assets/screens/setup-writing.png" alt="Camera writing firmware" width="400"> |
| Follow the on-camera button guide. | Leave the camera on while the lamp blinks. |

Choose **In the camera** to use Koma with any card (including FAT32 SDHC/SDXC), or **On this card** to keep Koma on the 2 GB setup card.
