"""Run the actual installer, with both filesystems and injected failures in memory."""
from functools import lru_cache
from _util import fw  # noqa: F401 - initialize the test import path
from koma.irom import build
from koma.linker import grmod
from koma.unitemu import Unit
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2

installer = lru_cache(maxsize=1)(build)
SRC, DST, BACKUP = "/ATA1/KOMAPKG.BIN", "/IROM/GRMOD.BIN", "/ATA1/KOMABAK.BIN"
OLD = grmod.pack_module(b"abcd" * 140, 0)
NEW = grmod.pack_module(b"efgh" * 160, 0)


class Files(Unit):
    def __init__(self, files, faults=(), module=None):
        super().__init__(module or installer())
        self.files = dict(files)
        self.faults = list(faults)
        self.handles = {}
        self.uc.mem_write(0x1FB200, b"\x01")
        self.directory = None
        self.removed = []

    def fault(self, op, path):
        if self.faults and self.faults[0] == (op, path):
            self.faults.pop(0)
            return True
        return False

    def dir_size(self, path):
        return len(self.files[path])

    def _code(self, uc, a, size, data):
        if a == 0x563C0:
            assert self.directory is None
            root = self.read(uc.reg_read(UC_ARM_REG_R0), 64).split(b"\0")[0].decode()
            if self.fault("opendir", root):
                return self._ret(0)
            entries = []
            for path in self.files:
                volume, name = path.rsplit("/", 1)
                if volume == root:
                    stem, ext = name.split(".")
                    entries.append(stem.encode().ljust(8, b"\0") + ext.encode().ljust(20, b"\0")
                                   + self.dir_size(path).to_bytes(4, "big"))
            self.directory = (root, b"".join(entries) + bytes(32))
            return self._ret(0x81)
        if a == 0x5644C:
            root, entries = self.directory
            if not entries or self.fault("readdir", root):
                return self._ret(0)
            self.directory = (root, entries[512:])
            uc.mem_write(0x7F0400, entries[:512].ljust(512, b"\0"))
            return self._ret(0x7F0400)
        if a == 0x56528:
            root, _ = self.directory
            self.directory = None
            return self._ret(0xFFFFFFFF if self.fault("closedir", root) else 0)
        if a not in (0x55DC0, 0x55D80, 0x56024, 0x560EC, 0x55F0C):
            return super()._code(uc, a, size, data)
        fd, ptr, n = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        if a in (0x55DC0, 0x55D80):
            path = self.read(fd, 64).split(b"\0")[0].decode()
            if a == 0x55D80:
                if self.fault("remove", path):
                    return self._ret(0xFFFFFFFF)
                self.removed.append(path)
                self.files.pop(path, None)
                return self._ret(0)
            if self.fault("open", path) or (ptr == 0x200 and self.fault("create", path)):
                return self._ret(0xFFFFFFFF)
            if ptr == 0x200:
                self.files[path] = b""
            elif path not in self.files:
                return self._ret(0xFFFFFFFF)
            fd = max(self.handles, default=10) + 1
            self.handles[fd] = (path, 0, ptr == 0x200)
            return self._ret(fd)
        path, pos, writing = self.handles[fd]
        if a == 0x55F0C:
            del self.handles[fd]
            return self._ret(0xFFFFFFFF if writing and self.fault("close", path) else 0)
        if a == 0x56024:
            if n == 256 and self.fault("compare", path):
                return self._ret(0xFFFFFFFF)
            chunk = self.files[path][pos:pos+n]
            n = len(chunk)
            if chunk:
                uc.mem_write(ptr, chunk)
        else:
            if self.fault("short", path):
                n -= 1
            self.files[path] += self.read(ptr, n)
        self.handles[fd] = (path, pos+n, writing)
        return self._ret(n)

    def run(self, result):
        assert self.install() == 0 and self.callee_saved_ok
        log = self.files["/ATA1/IROMINST.TXT"].decode().splitlines()
        assert f"result={result}" in log and log[-1] == "end=1", log
        assert not self.faults and not self.handles and self.directory is None
        return self.files


def test_upgrade_preserves_the_previous_package():
    f = Files({SRC: NEW, DST: OLD}).run("installed")
    assert f[DST] == NEW and f[BACKUP] == OLD
    assert Files(f).run("same")[BACKUP] == OLD
    assert Files({SRC: NEW}).run("installed")[DST] == NEW
    assert Files({SRC: NEW[:-4], DST: OLD}).run("badsrc")[DST] == OLD


def test_backup_before_any_removal():
    for op in ("short", "close"):
        f = Files({SRC: NEW, DST: OLD}, [(op, BACKUP)]).run("backup_fail")
        assert f[DST] == OLD
    f = Files({SRC: NEW, DST: OLD, BACKUP: b"unrelated"}).run("backup_fail")
    assert f[DST] == OLD and f[BACKUP] == b"unrelated"
    assert Files({SRC: NEW, DST: OLD}, [("remove", DST)]).run("remove_fail")[DST] == OLD


def test_rollback_and_cleanup_failures():
    for op in ("short", "close"):
        f = Files({SRC: NEW, DST: OLD}, [(op, DST)]).run("restored")
        assert f[DST] == f[BACKUP] == OLD
    for op, result in (("remove", "cleanup_fail"), ("short", "restore_fail")):
        f = Files({SRC: NEW, DST: OLD}, [("short", DST), (op, DST)]).run(result)
        assert f[BACKUP] == OLD


def test_different_bytes_with_equal_container_checksums():
    # Compensating differences can cancel in GRMOD's rolling sum.
    variant = bytearray(OLD)
    variant[-5] += 1
    variant[-1] -= 2
    other = grmod.pack_module(bytes(variant[20:]), 0)
    assert other[:20] == OLD[:20] and other != OLD
    f = Files({SRC: other, DST: OLD}).run("verify_fail")
    assert f[DST] == OLD and BACKUP not in f
    f = Files({SRC: NEW, DST: OLD, BACKUP: other}).run("backup_fail")
    assert f[DST] == OLD and f[BACKUP] == other


def test_transient_card_lookup_and_comparison_faults():
    fs = {SRC: NEW, DST: OLD, BACKUP: b"unrelated"}
    f = Files(fs, [("open", BACKUP)]).run("backup_fail")
    assert f[DST] == OLD and f[BACKUP] == fs[BACKUP]
    for path in (SRC, DST):
        f = Files({SRC: OLD, DST: OLD}, [("compare", path)]).run("verify_fail")
        assert f[DST] == OLD and BACKUP not in f
    f = Files({SRC: NEW, DST: OLD}, [("compare", BACKUP)]).run("backup_fail")
    assert f[DST] == f[BACKUP] == OLD
    f = Files({SRC: NEW, DST: OLD}, [("compare", SRC)]).run("restored")
    assert f[DST] == f[BACKUP] == OLD


def test_marker_lookup_failure_never_changes_mode():
    ls, rm = "/ATA1/KOMALS.TXT", "/ATA1/KOMARM.TXT"
    fs = {SRC: NEW, DST: OLD}
    assert Files({**fs, ls: b"", rm: b""}).run("listed")[DST] == OLD
    assert Files({**fs, rm: b""}).run("mode_fail")[DST] == OLD
    assert Files({**fs, rm: b""}, [("open", SRC)]).run("mode_fail")[DST] == OLD
    assert Files({DST: OLD, rm: b"wrong"}).run("mode_fail")[DST] == OLD
    removed = Files({DST: OLD, rm: b""}).run("removed")
    assert DST not in removed and removed[BACKUP] == OLD
    for existing in ({BACKUP: NEW}, {DST: OLD[:-1]}):
        original = {DST: OLD, rm: b"", **existing}
        result = Files(original).run("backup_fail")
        assert all(result[k] == v for k, v in original.items())
    for markers, missing in [({ls: b""}, ls), ({ls: b"", rm: b""}, ls), ({rm: b""}, rm)]:
        f = Files({**fs, **markers}, [("open", missing)]).run("mode_fail")
        assert f[DST] == OLD and BACKUP not in f


def test_failed_lookups_need_directory_confirmation():
    entries = {f"/ATA1/A{i}.BIN": b"" for i in range(17)}
    fs = {SRC: NEW, DST: OLD, **entries, BACKUP: b"unrelated"}
    for path in (DST, BACKUP):
        f = Files(fs, [("open", path)] * 2).run("backup_fail")
        assert f[DST] == OLD and f[BACKUP] == fs[BACKUP]
    for op in ("opendir", "readdir", "closedir"):
        assert Files(fs, [(op, "/ATA1")]).run("mode_fail")[DST] == OLD
        assert DST not in Files({SRC: NEW}, [(op, "/IROM")]).run("backup_fail")


def test_failed_create_never_triggers_unlink():
    fs = Files({SRC: NEW}, [("create", DST)])
    assert DST not in fs.run("verify_fail")
    assert DST not in fs.removed
    f = Files({SRC: NEW, DST: OLD}, [("create", DST)]).run("restored")
    assert f[DST] == f[BACKUP] == OLD


def test_no_overwrite_when_verified_destination_stops_opening():
    class Disappears(Files):
        def fault(self, op, path):
            # The installer compares both streams to EOF before clearing DST.
            if op == "compare" and path == BACKUP:
                self.faults = [("open", DST)]
            return super().fault(op, path)

    fs = Disappears({SRC: NEW, DST: OLD})
    f = fs.run("remove_fail")
    assert f[DST] == f[BACKUP] == OLD
    assert DST not in fs.removed


def test_removal_requires_directory_evidence():
    rm = "/ATA1/KOMARM.TXT"
    assert DST not in Files({rm: b""}).run("absent")
    fs = Files({rm: b"", DST: OLD}, [("open", DST)])
    assert fs.run("remove_fail")[DST] == OLD and DST not in fs.removed
    fs = Files({rm: b"", DST: OLD}, [("readdir", "/IROM")])
    assert DST not in fs.run("remove_fail") and DST in fs.removed
