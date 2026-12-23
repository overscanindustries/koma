"""Feature registry. Each module here exposes NAME, SUMMARY, OPTIONS (name -> help) and make(opts) -> Feature."""
from __future__ import annotations

import importlib

REGISTRY = {"tone-r3": "tone_r3", "snap15": "snap15", "recipe-slots": "recipe_slots", "menu5": "menu5",
            "snapdist": "snapdist", "fullpress": "fullpress", "fastkeys": "fastkeys", "telemetry": "telemetry",
            "autoiso": "autoiso", "longexp": "longexp", "hlalert": "hlalert", "bwrecipes": "bwrecipes",
            "colourprobe": "colourprobe", "selcolour": "selcolour", "fx": "fx", "preview": "preview",
            "adjdiag": "adjdiag", "settingsio": "settingsio", "settingsio-menu": "settingsio_menu",
            "clockkeep": "clockkeep", "battlog": "battlog", "fwtag": "fwtag", "tether": "tether",
            "liveview": "liveview", "ksettings": "ksettings", "peaking": "peaking", "waitdiag": "waitdiag",
            "stallfix": "stallfix", "rootlist": "rootlist", "fastraw": "fastraw", "mysettings": "mysettings",
            "widefs": "widefs", "widefs_init": "widefs_init"}
DEFAULT = ["tone-r3", "snap15", "recipe-slots"]

# The release package. The list is also the init order, which the camera depends on:
#   widefs_init mounts an SDHC card, so it runs before everything that opens a card file (clockkeep, settingsio,
#   telemetry); fwtag writes the photo tag slot settingsio copies into PARAM.CUR; settingsio runs after every init
#   that changes a setting, so its export holds them; telemetry logs the result and stays last.
KOMA11 = ["menu5", "snapdist", "fullpress", "fastkeys", "autoiso", "longexp", "hlalert", "bwrecipes", "selcolour",
          "fx", "preview", "tether", "liveview", "ksettings", "peaking", "mysettings", "stallfix", "rootlist",
          "battlog", "fastraw", "widefs", "widefs_init", "settingsio-menu", "clockkeep", "fwtag", "settingsio",
          "telemetry"]
# Smaller sets, used by the tests and for bisecting. They have no settingsio-menu, so menu5 builds its five-tab menu.
KOMA01 = ["menu5", "snapdist", "fullpress", "fastkeys", "autoiso", "longexp", "hlalert", "bwrecipes", "telemetry"]
KOMA02 = KOMA01[:-1] + ["selcolour", "telemetry"]
KOMA03 = KOMA02[:-1] + ["fx", "preview", "telemetry"]
SETS = {"koma11": KOMA11, "koma01": KOMA01, "koma02": KOMA02, "koma03": KOMA03,
        "koma03lv": KOMA03[:-1] + ["tether", "liveview", "telemetry"],
        "probe": ["colourprobe", "telemetry"]}      # hardware probe, not a package
SETS["koma04"] = KOMA11     # former name of the full set
# Resident placement (`koma build --resident` overrides; unlisted sets: pool). A static block sits at a fixed low-RAM
# address, so only the module occupies the KernPool at install.
SET_RESIDENT = {"koma11": "static", "koma04": "static"}
# Options a named set implies ({feature: {option: value}}; --opt overrides).
SET_OPTIONS = {n: {"bwrecipes": {"picker": "unified"}} for n in ("koma11", "koma04")}


def module(name: str):
    if name not in REGISTRY:
        raise KeyError(f"unknown feature {name!r}; known: {', '.join(REGISTRY)}")
    return importlib.import_module(f"{__name__}.{REGISTRY[name]}")


def make(name: str, opts: dict | None = None):
    mod = module(name)
    opts = dict(opts or {})
    unknown = set(opts) - set(getattr(mod, "OPTIONS", {}))
    if unknown:
        raise KeyError(f"{name}: unknown option(s) {sorted(unknown)}; known: {sorted(getattr(mod, 'OPTIONS', {}))}")
    f = mod.make(opts)
    rows = getattr(mod, "ROWS", None)
    if rows and not f.rows:
        f.rows = [dict(r) for r in rows]
    return f

# Options every camera build must use (CP15 reads hang the real core). The default.
CAMERA_OPTS = {"telemetry.cp15": "off"}

# KOMA FEATURES = ESSENTIAL (row 0x1b8bc, settingsio-menu): at boot the installer skips the inits and records of every
# feature not listed here (linker.essential_split also keeps what these require or share a hook chain with). menu5
# stays so the mode row is reachable to switch back; widefs so a large card still mounts; mysettings so registering
# MY SETTINGS in this mode replaces a look association; fwtag so the photo tag names the running package.
ESSENTIAL = ["menu5", "settingsio", "settingsio-menu", "telemetry", "tether", "liveview", "stallfix", "rootlist",
             "fwtag", "mysettings", "widefs", "widefs_init"]
