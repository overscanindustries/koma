[日本語](ja/limitations.md)

# Limitations

Hardware constraints and known quirks on the original Ricoh GR DIGITAL (2005).

## Hardware & installing

- **2005 GR DIGITAL only:** Koma supports only the original Ricoh GR DIGITAL (2005) on firmware 2.40—not the GR DIGITAL II–IV or the Ricoh GR / GR II / GR III / GR IV.
- **2 GB card required for setup:** Ricoh's built-in updater cannot read SDHC or SDXC cards, so installing or restoring firmware requires a standard SD card of 2 GB or less.
- **Power loss during updates:** Always use a fully charged battery. Recovery from a failed flash that cannot enter the updater is not available. If power is lost during an internal Koma install, leave the setup card unchanged and follow the [recovery steps](install.md#if-power-is-lost-during-installation).
- **In-camera browser install:** Saving Koma directly to internal memory from the browser requires desktop Chrome or Edge. Other browsers can still use the SD-card install path or manual installation.

## Shooting

- **Large cards (SDHC / SDXC):** Cards over 2 GB require Koma installed in internal memory and **FAT32 with 16 KB or 32 KB clusters**. Clusters of 4 KB or 8 KB and exFAT are not supported.
- **One tone curve across all channels:** Per-channel tone curves (such as cross-processing) are not supported by the camera's image processor.
- **LCD preview:** Live view previews saturation, tint, filter, and toning, but omits the tone curve, warmth, grain, vignette, and `SELECT`'s kept color. The saved photo gets everything.
- **Movie mode & status icon:** `IMAGE CONTROL` is not available in Movie mode, and the shooting screen's status icon shows the underlying stock mode (`NORMAL`, `B&W`, or `B&W(TE)`).
- **ADJ. dial freeze:** Some GR DIGITAL bodies have a known hardware contact issue on the `ADJ.` dial that can freeze the camera on stock firmware as well.

## The app & USB

- **USB prerequisites:** Requires `SETUP → USB CONNECTION = ORIGINAL`, powering the camera **on before plugging in USB**, and a charged battery (USB does not power the camera; continuous live view drains a battery in about 2.5 hours).
- **No card reads during remote control:** Reading photos from the card interrupts live view, so photo browsing is paused while live view, webcam, or remote control is active.
- **EV write busy window:** Changing another setting immediately after exposure compensation can briefly report the camera as busy; the app retries automatically.
- **Loading 1.0 settings on 1.1:** Importing a Koma 1.0 settings file onto a 1.1 camera clears the looks saved in `MY SETTINGS`; register them again on the camera.
