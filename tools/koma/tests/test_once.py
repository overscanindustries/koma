"""The run-once installer and remover: the real programs under Unicorn, with both file systems and failures in memory."""
import hashlib
import os
from functools import lru_cache
from pathlib import Path

import pytest

from _util import fw
from test_irom import BACKUP, DST, SRC, Files
from koma import irom, loader
from koma.cli import _features, _set_resident
from koma.linker import grmod, link
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1

SELF, LOG, RM, LS = "/ATA1/GRMOD.BIN", "/ATA1/IROMINST.TXT", "/ATA1/KOMARM.TXT", "/ATA1/KOMALS.TXT"
DIST = Path(__file__).resolve().parents[3] / "dist-release"
OPEN, REMOVE, WRITE, CLOSE = 0x55DC0, 0x55D80, 0x560EC, 0x55F0C


@lru_cache(maxsize=1)
def linked():
    return link(_features("koma11", []), resident=_set_resident("koma11"))


def package():
    return linked().module


@lru_cache(maxsize=1)
def release_1_0():
    return loader.apply_delta(fw.stock(), (DIST / "koma-1.0.0.grmod.delta").read_bytes())


@lru_cache(maxsize=1)
def stand_in_0_4():
    """A package with 0.4's size and checksum, which is all the programs know about it: the last word sets the sum."""
    size, total, _ = irom.RELEASES["koma04w"]
    body = bytearray(size - 20)
    c = int.from_bytes(grmod.pack_module(bytes(body), 0)[16:20], "big")      # last word 0: sum is rol32(c, 1)
    body[-4:] = ((total - c) & 0xFFFFFFFF).to_bytes(4, "big")
    module = grmod.pack_module(bytes(body), 0)
    assert irom.identity(module) == (size, total)
    return module


image_words = lru_cache(maxsize=1)(lambda: irom.image_words(fw.stock()))
once = lru_cache(maxsize=1)(lambda: irom.build_once(package()))
remove = lru_cache(maxsize=1)(lambda: irom.build_remove(package()))
stranger = lru_cache(maxsize=1)(lambda: grmod.pack_module(b"abcd" * 140, 0))


class Camera(Files):
    """A camera running the Koma firmware `tag`. `states` records every file-visible state after a write-side call."""

    def __init__(self, module, files, faults=(), tag="240K1.0"):
        super().__init__({SELF: module, **files}, faults, module)
        self.states = []
        self.files = {k: v for k, v in self.files.items() if v is not None}
        for a, w in image_words().items():
            self.uc.mem_write(a, w)
        self.uc.mem_write(irom.TAG_WORD, tag.encode().ljust(8, b"\0")[4:])
        self.uc.mem_write(irom.DRIVER_STATE.start, b"\x55" * 4 * len(irom.DRIVER_STATE))

    def _code(self, uc, a, size, data):
        if a not in (OPEN, REMOVE, WRITE, CLOSE):
            return super()._code(uc, a, size, data)
        fd = uc.reg_read(UC_ARM_REG_R0)
        if a in (OPEN, REMOVE):
            path = self.read(fd, 64).split(b"\0")[0].decode()
            writing = a == REMOVE or uc.reg_read(UC_ARM_REG_R1) == 0x200
        else:
            path, _, writing = self.handles[fd]
        super()._code(uc, a, size, data)
        if writing:
            self.states.append((path, dict(self.files)))

    def refuses(self, result):
        """Run; everything that was there is still there, byte for byte, and was never written."""
        before = dict(self.files)
        out = self.run(result)
        assert {k: v for k, v in out.items() if k != LOG} == before
        assert {path for path, _ in self.states} <= {LOG, SELF}

    def nothing_happens(self):
        before = dict(self.files)
        assert self.install() == 0 and self.callee_saved_ok
        assert self.files == before and not self.states and not self.handles


def known():
    return {"0.4": stand_in_0_4(), "1.0": release_1_0(), "1.1": package()}


def check_order(cam, program, prior):
    """Whenever the internal file has been touched, this program is off the card and the backup is complete."""
    for path, files in cam.states:
        if path == DST:
            assert SELF not in files
            assert prior is None or files[BACKUP] == prior


@pytest.mark.parametrize("tag", sorted(irom.IMAGES))
def test_install_over_nothing_and_every_earlier_release(tag):
    for prior in (None, stand_in_0_4(), release_1_0()):
        cam = Camera(once(), {SRC: package(), DST: prior}, tag=tag)
        out = cam.run("installed")
        assert out[DST] == package() and out.get(BACKUP) == prior and SELF not in out and out[SRC] == package()
        assert out[LOG].startswith(b"koma=once\nversion=1\n") and b"mode=install\n" in out[LOG]
        check_order(cam, once(), prior)


def test_repeat_install_only_retires_the_card():
    cam = Camera(once(), {SRC: package(), DST: package()})
    out = cam.run("same")
    assert out[DST] == package() and SELF not in out and BACKUP not in out
    assert not any(path == DST for path, _ in cam.states)


@pytest.mark.parametrize("tag", sorted(irom.IMAGES))
def test_remove_every_known_release(tag):
    for prior in (*known().values(), None):
        cam = Camera(remove(), {RM: b"", DST: prior}, tag=tag)
        out = cam.run("removed" if prior else "absent")
        assert DST not in out and out.get(BACKUP) == prior and SELF not in out
        assert out[LOG].startswith(b"koma=remove\nversion=1\n")
        check_order(cam, remove(), prior)


REFUSALS = {
    "another package": (once, {SRC: release_1_0}, [], "badsrc"),
    "damaged package": (once, {SRC: lambda: package()[:-4]}, [], "badsrc"),
    "no package": (once, {SRC: lambda: None}, [], "nosrc"),
    "unknown internal file": (once, {DST: stranger}, [], "unknown_prior"),
    "partial internal file": (once, {DST: lambda: release_1_0()[:512]}, [], "unknown_prior"),
    "card start file is another program": (once, {SELF: package}, [], "retire_fail"),
    "remove marker": (once, {RM: bytes}, [], "mode_fail"),
    "remove marker, no package": (once, {RM: bytes, SRC: lambda: None}, [], "mode_fail"),
    "list marker": (once, {LS: bytes}, [], "mode_fail"),
    "unrelated backup": (once, {BACKUP: lambda: b"keep"}, [], "backup_fail"),
    "backup write fails": (once, {}, [("short", BACKUP)], "backup_fail"),
    "backup compare fails": (once, {}, [("compare", BACKUP)], "backup_fail"),
    "own file unreadable": (once, {}, [("open", SELF)], "retire_fail"),
    "own file locked": (once, {}, [("remove", SELF)], "retire_fail"),
    "remove: no marker": (remove, {RM: lambda: None}, [], "mode_fail"),
    "remove: marker not empty": (remove, {RM: lambda: b"x"}, [], "mode_fail"),
    "remove: package on the card": (remove, {SRC: package}, [], "mode_fail"),
    "remove: list marker": (remove, {LS: bytes}, [], "mode_fail"),
    "remove: unrelated backup": (remove, {BACKUP: package}, [], "backup_fail"),
    "remove: unknown internal file": (remove, {DST: stranger}, [], "unknown_prior"),
    "remove: backup write fails": (remove, {}, [("short", BACKUP)], "backup_fail"),
    "remove: own file locked": (remove, {}, [("remove", SELF)], "retire_fail"),
}


@pytest.mark.parametrize("case", sorted(REFUSALS))
def test_refusals_leave_the_internal_file_alone(case):
    program, changes, faults, result = REFUSALS[case]
    base = {DST: release_1_0(), **({SRC: package()} if program is once else {RM: b""})}
    cam = Camera(program(), {**base, **{k: v() for k, v in changes.items()}}, faults)
    before = dict(cam.files)
    out = cam.run(result)
    assert all(out[k] == v for k, v in before.items())              # this program included: it stays visible
    assert not any(path == DST for path, _ in cam.states)


@pytest.mark.parametrize("fault", [("short", DST), ("close", DST), ("create", DST), ("compare", SRC)])
def test_failed_copy_restores_the_previous_release(fault):
    cam = Camera(once(), {SRC: package(), DST: release_1_0()}, [fault])
    out = cam.run("restored")
    assert out[DST] == out[BACKUP] == release_1_0() and SELF not in out
    check_order(cam, once(), release_1_0())


def test_failed_removal_is_reported():
    out = Camera(remove(), {RM: b"", DST: release_1_0()}, [("remove", DST)]).run("remove_fail")
    assert out[DST] == out[BACKUP] == release_1_0() and SELF not in out


@pytest.mark.parametrize("program", ["once", "remove"])
def test_does_nothing_on_another_firmware_or_a_used_card(program):
    module = dict(once=once, remove=remove)[program]()
    files = {DST: release_1_0(), **({SRC: package()} if program == "once" else {RM: b""})}
    Camera(module, {**files, LOG: b"an earlier report"}).nothing_happens()
    words = image_words()
    for a in (*list(words)[::37], max(words), irom.TAG_WORD):
        cam = Camera(module, files)
        cam.uc.mem_write(a, bytes([cam.u8(a) ^ 1]))
        cam.nothing_happens()
    for tag in ("240K1.1", "240K3", "240K"):
        Camera(module, files, tag=tag).nothing_happens()
    stock = Camera(module, files)
    for a in (*words, irom.TAG_WORD):
        stock.uc.mem_write(a, fw.ram(a, 4))
    stock.nothing_happens()


def retried(files):
    """The card and the camera after a power cut, prepared for a retry on the same card: the documented steps of
    irom.build_once. A backup that is not a whole earlier release goes; that is only right with the inside untouched."""
    card = {k: v for k, v in files.items() if k not in (LOG, SELF)}
    if BACKUP in card and card[BACKUP] not in (release_1_0(), stand_in_0_4()):
        assert SELF in files and files.get(DST) in (release_1_0(), stand_in_0_4())
        del card[BACKUP]
    return card


def kind(files, old):
    inside = files.get(DST)
    return ("missing" if inside is None else "new" if inside == package() else "old" if inside == old else
            "empty" if not inside else "part")


def finish(card, old):
    """One retry. It must end with the whole new package and the backup still there."""
    cam = Camera(once(), card)
    want = {"new": "same", "old": "installed"}.get(kind(card, old), "recovered" if card.get(DST) is not None or
                                                  card.get(BACKUP) else "installed")
    out = cam.run(want)
    assert out[DST] == package() and SELF not in out
    if BACKUP in card:
        assert all(files[BACKUP] == card[BACKUP] for _, files in cam.states)        # never written, not even once
    else:
        assert out.get(BACKUP) == (old if kind(card, old) == "old" else None)       # a partial file is no backup
    return cam, want


SWEEPS = {
    "new installation": (None, []),
    "upgrade from 1.0": (release_1_0, []),
    "restore of 1.0": (release_1_0, [("close", DST)]),
}


@pytest.mark.parametrize("case", sorted(SWEEPS))
def test_every_interruption_can_be_finished(case):
    """Cut the power after every write-side call, retry, cut the retry likewise, and so on until no new state appears.
    Delayed writes and a damaged file system are outside this model. A retry takes a second, so partial files are sampled
    by size; KOMA_FULL_SWEEP=1 takes all of them (minutes)."""
    old, faults = SWEEPS[case]
    old = old and old()
    full = os.environ.get("KOMA_FULL_SWEEP") == "1"

    def sampled(size):
        return full or size % (512 * 24) == 0 or size in (512, len(package()) // 512 * 512)
    first = Camera(once(), {SRC: package(), DST: old}, faults)
    first.run("restored" if faults else "installed")
    done, todo = {}, []
    cuts, retry_cuts, skipped = {}, {}, set()

    def cut(files, count):
        assert not old or files.get(DST) == old or files[BACKUP] == old
        card = retried(files)
        what = kind(card, old)
        count[what] = count.get(what, 0) + 1
        inside = card.get(DST)
        state = (inside, card.get(BACKUP))
        if what == "part" and not sampled(len(inside)):
            skipped.add(state)
        elif state not in done:
            done[state] = None
            todo.append((state, card))
    for _, files in first.states:
        cut(files, cuts)
    while todo:
        state, card = todo.pop()
        cam, done[state] = finish(card, old)
        for _, files in cam.states:
            cut(files, retry_cuts)
    results = {r: sum(v == r for v in done.values()) for r in sorted(set(done.values()))}
    print(f"{case}: {sum(cuts.values())} cuts {cuts}; {sum(retry_cuts.values())} cuts of a retry {retry_cuts}; "
          f"{len(done)} distinct states retried {results}, 0 refused; {len(skipped)} not sampled")
    assert {"empty", "part"} <= set(cuts) and "recovered" in results and not (full and skipped)


def test_interrupted_file_on_another_card():
    """Without KOMABAK.BIN only the start of the new package is proof; with a copy of it, so is the start of the old one."""
    new, old = package(), release_1_0()
    for part in (b"", new[:4], new[:511], new[:512], new[:30_000], new[:-1]):
        out = Camera(once(), {SRC: new, DST: part}).run("recovered")
        assert out[DST] == new and BACKUP not in out
    for prior in (old, stand_in_0_4()):
        for part in (prior[:512], prior[:30_001], prior[:-4], prior[:-1]):
            Camera(once(), {SRC: new, DST: part}).refuses("unknown_prior")
            out = Camera(once(), {SRC: new, DST: part, BACKUP: prior}).run("recovered")
            assert out[DST] == new and out[BACKUP] == prior


def changed(data, at):
    return data[:at] + bytes([data[at] ^ 1]) + data[at + 1:]


NEAR_MISSES = {
    "first byte": lambda new, old: changed(new[:30_000], 0),
    "middle byte": lambda new, old: changed(new[:30_000], 15_001),
    "last byte": lambda new, old: changed(new[:30_000], 29_999),
    "last byte of an odd length": lambda new, old: changed(new[:30_001], 30_000),
    "backup's start, one byte": lambda new, old: changed(old[:30_000], 20_000),
    "whole size, wrong byte": lambda new, old: changed(new, 40_000),
    "previous size, wrong byte": lambda new, old: changed(old, 40_000),
    "longer than the package": lambda new, old: new + bytes(4),
    "longer than the package, odd": lambda new, old: new + b"x",
    "zeros": lambda new, old: bytes(4096),
    "another module": lambda new, old: stranger(),
}


@pytest.mark.parametrize("case", sorted(NEAR_MISSES))
def test_near_misses_are_refused_untouched(case):
    new, old = package(), release_1_0()
    for backup in ({}, {BACKUP: old}):
        Camera(once(), {SRC: new, DST: NEAR_MISSES[case](new, old), **backup}).refuses("unknown_prior")


@pytest.mark.parametrize("fault", [("open", DST), ("readdir", "/IROM"), ("compare", DST), ("compare", SRC)])
def test_an_unreadable_file_is_not_an_interrupted_one(fault):
    new = package()

    class Failing(Camera):
        def fault(self, op, path):
            return (op, path) == fault or super().fault(op, path)
    Failing(once(), {SRC: new, DST: new[:30_000]}).refuses("backup_fail" if fault[0] == "open" else "unknown_prior")


def test_a_file_that_reads_shorter_than_its_directory_entry_is_refused():
    class Truncated(Camera):
        def dir_size(self, path):
            return len(release_1_0()) if path == DST else super().dir_size(path)
    for part in (b"", package()[:30_000], release_1_0()[:30_000]):
        for backup in ({}, {BACKUP: release_1_0()}):
            Truncated(once(), {SRC: package(), DST: part, **backup}).refuses("unknown_prior")


def test_recovery_refuses_a_backup_it_cannot_vouch_for():
    new, old = package(), release_1_0()
    for backup in (b"", old[:-4], changed(old, 40_000), new, stranger()):
        for part in (b"", new[:30_000]):
            Camera(once(), {SRC: new, DST: part, BACKUP: backup}).refuses("backup_fail")
        Camera(once(), {SRC: new, DST: old[:30_000], BACKUP: backup}).refuses("unknown_prior")
    # the old conflicts still stop it, and it still takes itself off the card first
    for extra, result in (({RM: b""}, "mode_fail"), ({LS: b""}, "mode_fail"), ({SELF: new}, "retire_fail")):
        Camera(once(), {SRC: new, DST: new[:512], **extra}).refuses(result)
    Camera(once(), {SRC: new, DST: new[:512]}, [("remove", SELF)]).refuses("retire_fail")


def test_failed_recovery_restores_the_backup():
    new, old = package(), release_1_0()
    for part in (None, b"", new[:30_000], old[:30_000]):
        out = Camera(once(), {SRC: new, DST: part, BACKUP: old}, [("short", DST)]).run("restored")
        assert out[DST] == out[BACKUP] == old
    out = Camera(once(), {SRC: new, DST: new[:30_000]}, [("short", DST)]).run("verify_fail")
    assert DST not in out and BACKUP not in out


def test_remover_refuses_a_partial_file_and_can_be_repeated():
    old = release_1_0()
    for part in (b"", old[:30_000], package()[:30_000]):
        cam = Camera(remove(), {RM: b"", DST: part})
        cam.refuses("unknown_prior")
    cam = Camera(remove(), {RM: b"", DST: old})
    cam.run("removed")
    for _, files in cam.states:
        assert files.get(DST) == old or files[BACKUP] == old
        card = retried({SRC: package(), **files})
        del card[SRC]
        out = Camera(remove(), card).run("removed" if card.get(DST) else "absent")
        assert DST not in out and out[BACKUP] == old


def test_accepted_images_and_releases_are_the_published_ones():
    stock = fw.stock()
    image = loader.build_koma10(stock)
    assert hashlib.sha256(image).hexdigest() == irom.IMAGES["240K1.0"]
    at = irom.TAG_WORD - loader.LOAD + loader.HEADER_SIZE
    assert image[at:at + 4] == b"1.0\0"
    size, total, sha = irom.RELEASES["koma-1.0.0"]
    assert irom.identity(release_1_0()) == (size, total) and hashlib.sha256(release_1_0()).hexdigest() == sha


def test_pinned_package_follows_the_build():
    other = bytearray(package())
    other[-4:] = (int.from_bytes(other[-4:], "big") ^ 1).to_bytes(4, "big")
    other = grmod.pack_module(bytes(other[20:]), int.from_bytes(other[12:16], "big"))
    assert Camera(irom.build_once(other), {SRC: other}).run("installed")[DST] == other
    assert irom.build_once(other) != once() == irom.build_once(package())
    with pytest.raises(ValueError):
        irom.build_once(package()[:-4])
