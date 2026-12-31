[日本語](ja/how-it-works.md)

# How it works

Addresses below are Ricoh GR DIGITAL 2.40 runtime addresses. Deep reverse-engineering notes live in [docs/internals/](internals/README.md).

## Loader and package

Flashing firmware is the only step that writes to flash memory, so Koma flashes only a small loader, SDHC/SDXC driver support, and internal-memory fallback. Everything else lives in a single package file (`GRMOD.BIN`) loaded into RAM at boot.

## Boot and the loader hook

The Monitor bootloader copies the application from flash to RAM and jumps to `0x1c000` ([internals 02](internals/02-boot-chain-and-monitor.md)). The application starts its tasks, checks for an update file, probes the SD card, and reaches `bl 0x282cc` at `0x281ee`. Koma firmware changes that single call to `bl 0x57f78`, a loader placed in unused self-test code (`0x57f74..0x580cc`). The loader calls the original `0x282cc` first, then loads the package.

Load order: the loader tries `/ATA1/GRMOD.BIN` (the SD card, `/EXT0` over USB) first. If that open fails, it mounts `/IROM` and opens `/IROM/GRMOD.BIN`. A card package always takes priority.

The loader checks package length (at most 64 KiB), header, and checksum, allocates memory from the kernel pool, and runs the embedded installer. If no file is present or checks fail, boot continues as stock. Nothing before `0x281ee` is modified, so the stock updater and card probe always run unchanged. The loader cannot write flash, and packages never call flash routines.

The firmware image also rewrites the MakerNote version format at `0x112578` from `Rev%4.4x` to a fixed tag so every JPEG records the firmware that shot it, while keeping `0240` in the firmware header so the stock updater still accepts the camera.

For SDHC/SDXC cards, the Koma firmware driver initializes SD 2.0 cards (`CMD8`, `ACMD41` with HCS, CSD v2) with block addressing, and the `widefs` package feature converts the FAT layer to sector numbers. Because SDHC/SDXC cards are not mounted when the loader runs, large cards require `GRMOD.BIN` installed in `/IROM`.

## `GRMOD.BIN`

```
header     'KMOD': offsets of records, init table, resident segment, relocations
installer  Thumb code                                          (transient)
records    each carrying expected before-bytes                 (transient)
inits      init table                                          (transient)
resident   manifest ('KOMA', build id, status, version), feature code, tables
relocs     relocation table                                    (transient)
```

Features declare four record kinds, each carrying expected before-bytes:

- **Patch:** overwrites code or data bytes.
- **Pointer:** sets a 4-aligned word to a resident label address.
- **Redirect:** exclusively repoints one `bl` instruction.
- **Hook:** wraps a `bl` so multiple features can chain cleanly and the original runs once.

The installer verifies every before-byte first, places the resident block (at `0x3dae00` with a 16-byte canary), range-checks branches, relocates resident code, runs feature inits, and applies all records atomically with interrupts masked. Any earlier failure writes nothing. Afterwards, the transient section is freed. In `ESSENTIAL` mode, the installer skips features outside the essential set.

## Build-time lint

`koma build` (`tools/koma/linker.py`) refuses any package that:

1. References or calls any flash, adjustment-store, or updater routine in `FORBIDDEN_CALLS`.
2. Writes a stock settings byte without declaring its allowed values (except `settingsio` bulk import).
3. Patches, hooks, or redirects any 32-byte instruction-cache line executed before `0x281ee`.
4. Has before-byte mismatches, overlapping writes, out-of-range branches, or invalid menu rows.

## Settings storage

The camera keeps a 4,096-byte user-settings block at `0x1b000..0x1bfff` and saves it to flash at power-off ([internals 05](internals/05-settings-and-adjustment-store.md)). Koma stores its state in unused bytes:

| Address | Contents |
|---|---|
| `0x1b8b0` | Magic `KOMA` and settings version byte (`0x1b8b4`) |
| `0x1b8b5..0x1b8cf` | Menu row option indices |
| `0x1b8d0` | `KSIO` header: version, 7-byte firmware tag, last import status |
| `0x1b900` | Look store (`RCP6`): header + 12-byte record per look from `0x1b910` |
| `0x1ba00` | Per-look `GRAIN` / `VIGNETTE` byte |

Koma never calls the flash save routine; stock power-off persistence saves these bytes automatically. Stock `IMG SET` always holds a stock value (`NORMAL`, `B&W`, or `B&W(TE)`), so booting without Koma leaves the camera in a valid stock state. `settingsio` exports `PARAM.CUR` on every boot and imports a validated `PARAM.DAT` once while skipping per-body calibration bytes.

## The image pipeline

Stills are processed in two develop passes; Koma hooks the mono writer in both pass 1 (`0x96436`) and pass 2 (`0xafd3e`).

- **Monochrome looks** upload a generated tone curve, set filter luma weights and toning, invalidate the selector cache, and hook the sharpness getter (which also feeds EXIF).
- **Color looks** write the ISP chroma gain (`0x12018004`), 3×3 color matrix (`0x12018104`–`0x1201810c`), and white-balance multipliers (`0x12018110`–`0x12018114`).
- **`SELECT`, `GRAIN`, and `VIGNETTE`** run as pixel passes on the master YUV buffer at `0x117382` before JPEG encoding.

One tone curve serves all channels, so per-channel curves (like cross-processing) are not possible in hardware. See [internals 06](internals/06-image-pipeline-and-color.md).

## The menu

Koma redirects the tab table, header renderer, and row tables to present `SHOOTING`, `CUSTOM`, and `SETUP` using the camera's own list renderer and glyph set. Rows are declarative data laid out by the linker into pages.

## USB extensions

In `ORIGINAL` USB mode ([internals 07](internals/07-usb-protocol.md)), Koma repoints unused command-table entries at `0x1fb400`:

- **`-LVFR <mode>,<seq>`** (replaces `-FDWL`): returns a live-view frame (mode 0: 160×120 grey, mode 1: 320×240 JPEG, mode 2: 360×240 4-bpp OSD layer, mode 3: 640×240 JPEG).
- **`-KSET` / `-KGET`** (replace `-SDIS` / `-GDIS`): live RAM read/write within the allowlisted settings window.
- **`-KSTA`** (replaces `-FUPL`): returns a camera state snapshot.
- **`-PEEK`** (replaces `-PWOF`): read-only RAM inspection in `0x1a8000..0x3e5000`.
- **Tether & stall fix:** redirects the app-state resolver at `0x4fe44` so remote keys and shutter release work after `-CCTL remtin`, and fixes an LCD mutex leak that previously caused a 10–20 s stall on second remote sessions ([internals 13](internals/13-display-live-view-and-usb-streaming.md)).

## The emulator

Development tests packages under Unicorn (`tools/koma/emu/`) with modeled peripherals and a virtual card. `koma selfcheck` runs fast static + unit-emulator checks; `koma smoke` boots the loader image with a package, takes a shot, and verifies every feature's hooks. See [internals 10](internals/10-emulator-and-tooling.md).
