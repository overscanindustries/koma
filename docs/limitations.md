[日本語](ja/limitations.md)

# Limitations

## Installing

- If the camera cannot boot after a firmware update, Setup may be unable to recover it.
- Koma supports only the original GR DIGITAL with Ricoh firmware 2.40.
- Setup needs an SD card of 2 GB or less.
- Installing in the camera replaces the previous copy in two steps. A power cut between them can leave Koma missing or damaged. Keep the setup card unchanged and follow the [recovery steps](install.md#if-power-is-lost-during-installation).
- The browser installer needs Chrome or Edge on a computer.

## Shooting

- Larger cards need Koma installed in the camera, and FAT32 with 16 KB or 32 KB clusters. Clusters of 4 KB or 8 KB and exFAT do not work.
- IMAGE CONTROL is not available in movie mode. The status icon shows the Ricoh setting under the look.
- The LCD preview omits the tone curve, warmth, grain, vignette and SELECT's kept color.
- The ADJ. dial can freeze the camera. This also happens on Ricoh's firmware on some cameras.

## The app

- Photos on the card cannot be read during remote control, because that interrupts live view.
- If a tethered shot cannot be confirmed, the app blocks card access and restarts until the camera reports it is idle.
- Changing a setting right after exposure compensation can report the camera as busy.
- Loading 1.0 settings on a 1.1 camera clears the looks stored in MY SETTINGS. Register them again.
