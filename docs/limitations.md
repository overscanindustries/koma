[日本語](ja/limitations.md)

# Limitations

## Testing

- Koma 1.1's camera package, installer and remover have been tested in an emulator, not on a camera. The app has been tested with a simulated camera.
- The 1.0 firmware and package have run on cameras, including with 64 GB FAT32 cards.
- Recovery from a flash that does not boot has not been demonstrated. Restoring Ricoh's firmware over Koma and removing Koma from internal memory have not been tested on a camera.

## Installing

- Koma supports only the original GR DIGITAL with Ricoh firmware 2.40.
- Setup needs an SD card of 2 GB or less.
- Installing in the camera replaces the previous copy in two steps. A power cut between them can leave Koma missing or damaged. Running setup again finishes the installation, and you can [start Koma from `KOMABAK.BIN`](install.md#if-power-is-lost-during-installation) on the setup card.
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
