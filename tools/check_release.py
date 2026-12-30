"""Offline release checks. Run from a checkout with requirements-release.txt and the app dependencies installed."""
import concurrent.futures
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WEB = Path("tools/komaset/web")
BRIDGE = Path("tools/komaset/bridge")
LAUNCHER = "tools/komalauncher/test_komalauncher.py"


def checks(tmp):
    from koma.linker import KOMA_VERSION
    from koma import release
    from komaset import build_settings_map as settings
    if settings.build() != json.loads(settings.OUT.read_text(encoding="utf-8")):
        raise SystemExit("Regenerate settings-map.json with tools/komaset/build_settings_map.py")
    dist = ROOT / "dist-release"
    package = json.loads((dist / f"koma-{KOMA_VERSION}.json").read_text())["package"]
    print("Checking", package["version_string"], package["sha256"], flush=True)
    module = tmp / package["name"]
    sums = dict(release.make(tmp / "dist", tmp))
    if sums[module.name] != package["sha256"]:
        raise SystemExit("The shipped package does not match the current source")
    for path in (tmp / "dist").glob("koma-*"):
        if path.read_bytes() != (dist / path.name).read_bytes():
            raise SystemExit(f"Stale release file: {path.name}")
    yield "site", [WEB / "bundle_install.py", "--site", tmp / "site"]
    pytest = ["-m", "pytest", "-q", "-rs", "--tb=short"]
    # The firmware suite compares every generated delta and hash and runs all interruption cases.
    fw = Path("tools/koma/tests")
    for case in ("installation", "upgrade", "restore"):
        yield case, [*pytest, "-s", fw / "test_once.py", "-k", "every_interruption and " + case]
    yield "card", [*pytest, fw / "test_once_card.py"]
    other = sorted(set(fw.glob("test_*.py")) - {fw / "test_once_card.py"})
    for i in range(2):
        yield f"firmware-{i}", [*pytest, *other[i::2], "-k", "not every_interruption"]
    yield "smoke", ["-m", "koma", "smoke", module]
    yield "emulator", [*pytest, BRIDGE / "test_emu_integration.py"]
    yield "bridge", [*pytest, BRIDGE, f"--ignore={BRIDGE}/test_emu_integration.py"]
    pages = sorted(WEB.glob("test_*.py"))
    for i in range(2):
        yield f"web-{i}", [*pytest, *pages[i::2]]
    yield "settings", [*pytest, *sorted(Path("tools/komaset").glob("test_*.py"))]
    yield "packaging", [*pytest, "packaging"]
    # Cocoa and Tk must not initialize in the same process.
    yield "launcher", [*pytest, LAUNCHER, "-k", "not StartupWindowMac"]
    if sys.platform == "darwin":
        yield "AppKit", [*pytest, LAUNCHER, "-k", "StartupWindowMac"]
    else:
        print("SKIP AppKit (macOS only)")


def run(job):
    name, args = job
    print(f"Starting {name}", flush=True)
    p = subprocess.run([sys.executable, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding="utf-8", errors="replace")
    failed = p.returncode or re.search(r"^SKIPPED ", p.stdout, re.M)
    print(f"\n{name} {'INCOMPLETE' if failed else 'OK'}\n{p.stdout}", flush=True)
    return name if failed else None


def main():
    os.chdir(ROOT)
    for key in ("KOMA_FIRMWARE", "KOMA_RICOH_EXE"):
        if not Path(os.environ.get(key, "")).is_file():
            raise SystemExit(f"Set {key} to the local Ricoh input file")
    os.environ.pop("EMU_MODULE", None)
    os.environ["KOMA_FULL_SWEEP"] = "1"
    os.environ["PYTHONPATH"] = os.pathsep.join([str(ROOT / "tools"), str(ROOT), os.getenv("PYTHONPATH", "")])
    with tempfile.TemporaryDirectory() as tmp, concurrent.futures.ThreadPoolExecutor(max_workers=min(7, os.cpu_count() or 2)) as pool:
        failed = list(filter(None, pool.map(run, checks(Path(tmp)))))
    if failed:
        raise SystemExit("Failed or skipped tests in " + ", ".join(failed))


if __name__ == "__main__":
    main()
