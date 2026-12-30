# Koma

- Reproduce a regression before fixing it. Keep existing assertions and coverage. Explain any changed expectation.
- Preserve camera findings, older settings, user files and the route back to stock. Record unresolved assumptions and how to check them.
- Keep emulator evidence distinct from camera results. Obtain explicit approval before writing firmware to a physical camera.
- Rebuild generated files from source. Never patch release binaries or bundled payloads by hand. Keep Ricoh bytes, raw modules, personal files and local test records out of Git.
- Run the focused tests, then run `python tools/check_release.py` before handing off a release candidate.
