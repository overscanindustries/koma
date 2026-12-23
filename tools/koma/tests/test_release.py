"""Test the actual CLI presets, including feature combinations missed by unit fixtures."""
from functools import lru_cache

import pytest
from _util import fw  # imports the test environment
from koma import cli
from koma.features import ksettings
from koma.inspector import describe
from koma.linker import KOMA_VERSION, link
from koma.selfcheck import selfcheck
from test_menu5_modes import boot


def test_camera_target_and_sidecar_independent_rejection(tmp_path):
    path = tmp_path / "diagnostic.grmod"
    args = ["build", "--features", "telemetry", "--opt", "telemetry.cp15=on", "-o", str(path)]
    with pytest.raises(SystemExit, match="CP15"):
        cli.main(args)
    assert not path.exists()
    assert cli.main([*args, "--emulator-only"]) == 0
    data = path.read_bytes()
    assert "EMULATOR ONLY" in describe(data)
    assert not selfcheck(data, verbose=False)["ok"]


@lru_cache(maxsize=1)
def release():
    return link(cli._features("koma11", []), resident=cli._set_resident("koma11"))


def test_release_set():
    features = cli._features("koma11", [])
    by = {f.name: f for f in features}
    names = list(by)
    assert by["bwrecipes"].options["picker"] == "unified" and by["telemetry"].options["cp15"] == "off"
    assert not any(p.addr == ksettings.REC_PEEK for p in by["ksettings"].pointers)          # -PEEK is opt-in
    # the card is mounted before anything opens a file on it; settingsio exports what the inits before it set
    mounted = names.index("widefs_init")
    assert all(mounted < names.index(n) for n in ("settingsio-menu", "clockkeep", "settingsio", "telemetry"))
    assert names[-3:] == ["fwtag", "settingsio", "telemetry"]
    r = release()
    m = r.manifest
    assert (m["koma_version"], m["photo_tag"], m["menu_version"]) == ("1.1.0", "240K1.1", "2.40K1.1")
    assert m["layout"]["resident_mode"] == "static" and len(r.body) <= fw.MAXLEN - 1024
    assert {"widefs", "widefs_init", "rootlist", "tether", "fwtag", "mysettings"}.isdisjoint(m["essentials"]["gated"])
    assert not m["essentials"]["dangling"]
    for mode in (0, 1):
        u = boot(r, feat=mode)
        assert u.u8(0x1B8BC) == mode
        assert u.read(0x1B8CA, 2) == bytes(2)


def test_no_feature_writes_what_another_reads_or_writes():
    recs = sorted((int(x["addr"], 16), int(x["addr"], 16) + x["len"], x["kind"], x["owner"])
                  for x in release().manifest["records"])
    clash = [(a, b) for i, a in enumerate(recs) for b in recs[i + 1:] if b[0] < a[1] and a[3] != b[3]
             and (a[2], b[2]) != ("check", "check")]
    assert not clash


def test_dist_release_is_this_source(tmp_path):
    """dist-release/ holds what `koma make-release` builds now: no stale package, pin or hash."""
    import hashlib
    import json
    from pathlib import Path
    from koma import loader
    from koma.release import make, names
    dist = Path(__file__).resolve().parents[3] / "dist-release"
    make(tmp_path, tmp_path / "modules")
    fresh = {p.name: p.read_bytes() for p in tmp_path.iterdir() if p.is_file()}
    modules = {k: (tmp_path / "modules" / n).read_bytes() for k, n in names().items()}
    fresh.pop("SHA256SUMS")
    listed = {ln.split()[1]: ln.split()[0] for ln in (dist / "SHA256SUMS").read_text().splitlines()}
    assert listed == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in dist.iterdir() if p.name[0] != "." and p.name != "SHA256SUMS"}
    for name, data in fresh.items():
        assert (dist / name).read_bytes() == data, name
    info = json.loads(fresh[f"koma-{KOMA_VERSION}.json"])
    for kind, module in modules.items():
        assert loader.apply_delta(fw.stock(), fresh[info[kind]["delta"]["file"]], info[kind]["sha256"]) == module
        assert info[kind]["bytes"] == len(module) and int(info[kind]["sum"], 16) == int.from_bytes(module[16:20], "big")


def test_two_builds_are_identical():
    again = link(cli._features("koma11", []), resident=cli._set_resident("koma11"))
    assert again.module == release().module and selfcheck(again.module, again.manifest, verbose=False)["ok"]
