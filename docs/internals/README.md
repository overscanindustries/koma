# Internals

Technical reference chapters on the original Ricoh GR DIGITAL (2005), firmware 2.40, and its Monitor 1.00 bootloader: how the firmware works and the mechanisms Koma uses to extend it.

Addresses are firmware 2.40 runtime addresses unless a chapter says otherwise.

## Chapters

| # | Chapter | Covers |
|---|---|---|
| 01 | [Hardware and memory map](01-hardware-and-memory-map.md) | Processors, OneNAND layout, RAM, and peripheral map |
| 02 | [Boot chain and Monitor](02-boot-chain-and-monitor.md) | Reset, Monitor 1.00, header check, handoff, card RAM loader, console |
| 03 | [Firmware image and update format](03-firmware-image-and-update-format.md) | Reflector container, types, checksums, `qrflect3`/`qrflect7`, the SD updater |
| 04 | [Application architecture](04-application-architecture.md) | Tasks, queues, `MainCtrl`, CPU1, keys, UI, capture, and shutdown paths |
| 05 | [Settings and adjustment store](05-settings-and-adjustment-store.md) | User settings block, marker groups, factory calibration store |
| 06 | [Image pipeline and color](06-image-pipeline-and-color.md) | Tone tables, selectors, color registers, JPEG |
| 07 | [USB protocol](07-usb-protocol.md) | ORIGINAL-mode commands and replies, `-CCTL`, Koma verbs, CA-1 decoder |
| 08 | [Card scripts and service terminal](08-card-scripts-and-service-terminal.md) | `SCRIPT.MG1`, `adjcom`, the service engine, the dump script |
| 09 | [Recovery and failure modes](09-recovery-and-failure-modes.md) | Known failures, detection, and recovery |
| 10 | [Emulator and tooling](10-emulator-and-tooling.md) | The `koma` tool, checks, camera model, and research tools |
| 11 | [Modification playbook](11-modification-playbook.md) | Koma firmware, package and record model, hook points, platform rules |
| 12 | [Version history](12-version-history.md) | Official firmware releases 1.08–2.40 and the Ricoh ARM family |
| 13 | [Display, live view, and USB streaming](13-display-live-view-and-usb-streaming.md) | Frame ring, resize and JPEG engines, USB data path, tether, and `-LVFR` live view |

Also:

- [Address index](address-index.md) — every address referenced across the chapters, grouped by area.
- [Glossary](glossary.md) — terms and abbreviations.
- [Diagrams](diagrams/README.md) — boot chain, update state machine, flash layout, tone chain, CA-1 decoder, USB session, settings markers, version timeline, ARM family, module loader.

## Base firmware

- Application firmware 2.40 (official `qrflect3`, SHA-256 `de00e03d563fd1bdd0a2a925761b1a029993425049841119e3e83eef990c783b`), Monitor 1.00.
- No camera IDs, serial numbers, or Ricoh firmware bytes appear in this repository.
