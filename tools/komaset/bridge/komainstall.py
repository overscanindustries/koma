"""Host-side glue for the Koma app's setup and Update Koma flows (tools/komaapp).

Nothing here adds a camera write. The card is written by the browser on the computer (a card reader), never over USB:
the bridge's USB write allowlist (komabridge.WRITE_ALLOWLIST) is untouched. What this module adds:

  GET  /komalog                 KOMALOG.TXT from the card root over USB (RETR, the same read path as GET /settings),
                                decoded: Koma's build id and boot stage; {"present": false} when the card has none
                                (a plain answer, not a 404: a camera without Koma has no log, and that is the result).
  GET  /install                 what this computer can put on a card: the Koma package (PACKAGE_* below: its release,
                                build id, the minimum Koma firmware generation it needs, the builds it is known to
                                replace, "ready" when it can be built now), and whether Ricoh's 2.40 update file is
                                here to build the Koma firmware and package from (tools/koma/loader.py).
  GET  /install/GRMOD.BIN       the package's bytes, rebuilt in memory from PACKAGE_DELTA and the stock file
                                (tools/koma/loader.apply_delta), refused unless they are the recorded build
                                (PACKAGE_SHA256); 409 no_stock without the stock file.
  GET  /install/KOMAINST.BIN    the installer for the camera's internal memory, rebuilt the same way. On a card of 2 GB or
                                less it runs once as GRMOD.BIN: it takes itself off the card, saves the previous copy as
                                KOMABAK.BIN, copies KOMAPKG.BIN to /IROM/GRMOD.BIN, checks it and writes IROMINST.TXT.
  GET  /install/QRFLECT3?image=koma|official
                                the update file for the card: the Koma 1.0 firmware (SD/SDHC/SDXC driver + /IROM fallback,
                                tag 240K1.0; built in memory from the stock file by tools/koma/loader.build_koma10, refused
                                unless its sha256 is loader.KOMA10_SHA256) or Ricoh's own 2.40 file (for Return to official
                                firmware). Never written to disk by the bridge.
  POST /install/stock           the user's own Ricoh 2.40 file (qrflect3, gr-240.exe or a zip holding qrflect3), checked by
                                sha256 and kept in memory for this run, when none was found on this computer.

Koma ships no Ricoh code: the package holds stock before-bytes, so it ships as a delta, and the stock file comes from
KOMA_FIRMWARE, the research checkout's copy (tools/koma/firmware.py DEFAULT_FIRMWARE) or the user. The flash itself
is Ricoh's own updater at a keyed power-on; the app walks the user through it (docs/install.md).
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent.parent
REPO = TOOLS.parent
KOMALOG = "/EXT0/KOMALOG.TXT"
# The release the app installs. dist-release/koma-<version>.json (`koma make-release`) describes its files: names, sizes,
# hashes, build id and PACKAGE_MIN_FIRMWARE, the internal minimum Koma firmware generation.
PACKAGE_VERSION = "1.1.0"
MANIFEST = REPO / "dist-release" / f"koma-{PACKAGE_VERSION}.json"
_release = json.loads(MANIFEST.read_text(encoding="utf-8"))
_package, _installer = _release["package"], _release["install"]
PACKAGE_NAME, PACKAGE_SHA256, PACKAGE_BYTES = _package["name"], _package["sha256"], _package["bytes"]
PACKAGE_BUILD, PACKAGE_MIN_FIRMWARE = _package["build_id"], _package["min_firmware_gen"]
PACKAGE_DELTA, PACKAGE_DELTA_SHA256 = MANIFEST.parent / _package["delta"]["file"], _package["delta"]["sha256"]
PACKAGE_ROUTE = "/install/GRMOD.BIN"
INSTALLER_NAME, INSTALLER_SHA256, INSTALLER_BYTES = _installer["name"], _installer["sha256"], _installer["bytes"]
INSTALLER_DELTA, INSTALLER_DELTA_SHA256 = MANIFEST.parent / _installer["delta"]["file"], _installer["delta"]["sha256"]
INSTALLER_ROUTE = "/install/KOMAINST.BIN"
# Builds this package is known to replace: pre-release packages (747F061F, 896AEBBC, 4113C2A7, D4208A4F, 64CE9496), an
# unreleased 1.0 candidate (898B5C3D) and 1.0.0 (094F6569). The app also treats a camera whose firmware tag names an
# earlier build (240K2, 240K2.x) or an older release as older (tools/komaapp/src/lib/onboard.svelte.js classify), and
# offers no update to any other build.
SUPERSEDES = ("747F061F", "896AEBBC", "4113C2A7", "D4208A4F", "64CE9496", "898B5C3D", "094F6569")
STOCK_MAX = 16 << 20          # gr-240.exe is 1.2 MB, qrflect3 2.1 MB; anything near this is not a Ricoh file
KOMA_TAG = "240K1.0"          # the Koma 1.0 firmware's MakerNote tag (tools/koma/loader.KOMA10_TAG); the package
                              # stamps its own photo tag at boot (tools/koma/features/fwtag.py)

_lock = threading.Lock()
_uploaded: dict = {"data": None}   # the stock qrflect3 bytes the user sent this run
_found: dict = {}                  # (path, size, mtime) -> verified stock bytes, so gr-240.exe is unpacked once
_built: dict = {}                  # (stock sha, delta sha, module sha) -> the rebuilt package or installer


class InstallError(Exception):
    def __init__(self, status: int, message: str, **extra):
        super().__init__(message)
        self.status, self.message, self.extra = status, message, extra


def _loader():
    import sys
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    from koma import loader  # noqa: WPS433  (tools/koma/loader.py: self-contained, needs no assembler)
    return loader


# ------------------------------------------------------------------------------------------------ KOMALOG.TXT

def decode_komalog(data: bytes) -> dict:
    """Build id and stage from the telemetry log (tools/koma/features/telemetry.py layout: 'KOMA TLM V1', one
    'NAME =XXXXXXXX' line per field, 'END'). Same reading as selftest.decode_komalog's fallback parser."""
    text = data.decode("ascii", "replace")
    fields = {}
    for line in text.splitlines():
        key = line[:5].strip()
        if len(line) >= 14 and line[5:6] == "=" and key.isalnum():
            value = line[6:14]
            try:
                fields[key] = None if value == "--------" else int(value, 16)
            except ValueError:
                fields[key] = None
    build = fields.get("BUILD")
    return {"bytes": len(data), "header_ok": text.startswith("KOMA TLM V1"),
            "build_id": None if build is None else f"{build:08X}", "stage": fields.get("STAGE")}


def get_komalog(link) -> dict:
    import komabridge as KB

    data = link.run(lambda s: KB.read_root_file(s, KOMALOG))
    if data is None:
        return {"name": "KOMALOG.TXT", "present": False, "build_id": None}
    return {"name": "KOMALOG.TXT", "present": True, **decode_komalog(data)}


# ------------------------------------------------------------------------------------------------ files for the card

def _stock() -> tuple[bytes | None, str | None]:
    """(verified stock qrflect3 bytes, where they came from) or (None, None)."""
    with _lock:
        if _uploaded["data"] is not None:
            return _uploaded["data"], "upload"
    loader = _loader()
    candidates = []
    env = os.environ.get("KOMA_FIRMWARE")
    if env:
        candidates.append((Path(env).expanduser(), "env"))
    candidates.append((REPO / "firmware" / "extracted" / "GR DIGITAL Update" / "Firmware rel 2.40" / "qrflect3", "repo"))
    for path, source in candidates:
        try:
            st = path.stat()
            if not path.is_file() or st.st_size > STOCK_MAX:
                continue
            key = (str(path), st.st_size, st.st_mtime_ns)
            with _lock:
                data = _found.get(key)
            if data is None:
                data = loader.read_stock(path)
                with _lock:
                    _found[key] = data
            return data, source
        except (OSError, loader.LoaderError):
            continue
    return None, None


def package_info() -> dict | None:
    """What the app needs to plan without the bytes. "delta_sha256" is the shipped delta as found here (the recorded
    one is "delta_published_sha256"); "ready" says whether the bytes can be built here now: the delta is the recorded
    one and Ricoh's 2.40 file is on this computer. A fresh install has no Ricoh file, so it is not ready until the user
    gives the app one."""
    if not PACKAGE_DELTA.is_file():
        return None
    delta_sha = hashlib.sha256(PACKAGE_DELTA.read_bytes()).hexdigest()
    stock, _ = _stock()
    return {"route": PACKAGE_ROUTE, "name": PACKAGE_NAME, "bytes": PACKAGE_BYTES, "published_sha256": PACKAGE_SHA256,
            "delta_sha256": delta_sha, "delta_published_sha256": PACKAGE_DELTA_SHA256,
            "build_id": PACKAGE_BUILD, "sum": _package["sum"], "ready": stock is not None and delta_sha == PACKAGE_DELTA_SHA256,
            "supersedes": list(SUPERSEDES), "version": PACKAGE_VERSION, "min_firmware_gen": PACKAGE_MIN_FIRMWARE}


def _rebuild(what: str, path: Path, delta_sha: str, sha: str) -> bytes:
    """A card file from its delta and the stock file, only when it is the recorded build. what: package | installer."""
    if not path.is_file():
        raise InstallError(404, f"This computer has no Koma {what}.", code=f"no_{what}")
    stock, _ = _stock()
    if stock is None:
        raise InstallError(409, "Ricoh's 2.40 update file is not on this computer.", code="no_stock")
    delta = path.read_bytes()
    key = (hashlib.sha256(stock).hexdigest(), hashlib.sha256(delta).hexdigest(), sha)
    changed = InstallError(409, f"The Koma {what} on this computer is not the recorded build.", code=f"{what}_changed")
    if key[1] != delta_sha:
        raise changed
    with _lock:
        data = _built.get(key)
    if data is None:
        loader = _loader()
        try:
            data = loader.apply_delta(stock, delta, sha)
        except loader.LoaderError:
            raise changed
        with _lock:
            _built[key] = data
    return data


def package_bytes() -> bytes:
    return _rebuild("package", PACKAGE_DELTA, PACKAGE_DELTA_SHA256, PACKAGE_SHA256)


def installer_bytes() -> bytes:
    return _rebuild("installer", INSTALLER_DELTA, INSTALLER_DELTA_SHA256, INSTALLER_SHA256)


def installer_info() -> dict | None:
    if not INSTALLER_DELTA.is_file():
        return None
    return {"route": INSTALLER_ROUTE, "name": INSTALLER_NAME, "bytes": INSTALLER_BYTES, "published_sha256": INSTALLER_SHA256,
            "delta_sha256": hashlib.sha256(INSTALLER_DELTA.read_bytes()).hexdigest(),
            "delta_published_sha256": INSTALLER_DELTA_SHA256,
            "previous_packages": _release["previous"],
            "previous": [p["sha256"] for p in _release["previous"]]}


def install_info() -> dict:
    stock, source = _stock()
    loader = _loader()
    return {"package": package_info(), "installer": installer_info(),
            "firmware": {"stock": stock is not None, "source": source, "koma_tag": KOMA_TAG,
                         "koma_sha256": loader.KOMA10_SHA256, "official_sha256": loader.STOCK_SHA256}}


def firmware_image(kind: str) -> bytes:
    if kind not in ("koma", "official"):
        raise InstallError(400, "GET /install/QRFLECT3?image=koma or ?image=official.")
    stock, _ = _stock()
    if stock is None:
        raise InstallError(409, "Ricoh's 2.40 update file is not on this computer.", code="no_stock")
    if kind == "official":
        return stock
    loader = _loader()
    try:
        return loader.build_koma10(stock)  # refuses unless the result is the pinned Koma 1.0 image (KOMA10_SHA256)
    except loader.LoaderError as error:
        raise InstallError(500, f"The Koma firmware could not be built: {error}")


def take_stock(body: bytes) -> dict:
    """Verify the user's Ricoh file with loader.read_stock (qrflect3, gr-240.exe through bsdtar, or a zip) and keep the
    qrflect3 bytes in memory for this run."""
    if not body:
        raise InstallError(400, "Send the file as the request body.")
    loader = _loader()
    fd, name = tempfile.mkstemp(prefix="koma-stock-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(body)
        try:
            data = loader.read_stock(Path(name))
        except loader.LoaderError:
            raise InstallError(422, "This is not Ricoh's GR DIGITAL 2.40 update file.", code="not_stock")
    finally:
        try:
            os.unlink(name)
        except OSError:
            pass
    with _lock:
        _uploaded["data"] = data
    return {"ok": True, "sha256": hashlib.sha256(data).hexdigest()}


def forget_upload() -> None:
    """Tests: drop the uploaded stock file."""
    with _lock:
        _uploaded["data"] = None
