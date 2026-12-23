"""Whole-card boots for the tests: the firmware's own FAT layer and SD driver run under grdemu against a card model
(emu/grdemu/sdhost.py) and an internal memory the firmware formatted itself. Simulated, not hardware evidence."""
import struct
from functools import lru_cache

from _util import fw
from koma import loader
from koma.emu.grdemu.boot import Emu, Scenario
from koma.emu.grdemu.periph import OneNand
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

HOOK_PRE, HOOK_POST = 0x281EE, 0x281F2      # MainCtrl: the loader call and the instruction after it
OPEN, WRITE, CLOSE, OPENDIR, READDIR, CLOSEDIR = 0x55DC0, 0x560EC, 0x55F0C, 0x563C0, 0x5644C, 0x56528
FORMAT_DRIVE, MOUNT_DRIVE = 0x4941E, 0x49384
ALLOC, POOL = 0x15F024, 0x2BF81C
IROM = slice(0x54 * OneNand.SECTORS_PER_BLOCK, 0x200 * OneNand.SECTORS_PER_BLOCK)


class Card:
    """A sparse card image: one partition at LBA 2048, FAT32 or FAT16 with 32 KB clusters, `files` {name: bytes} in the root
    plus DCIM/TEST.BIN."""

    def __init__(self, path, sectors, spc, files, fat16=False):
        self.path, part, res = path, 2048, 32
        width, count, rootsec = (2 if fat16 else 4), sectors - part, (32 if fat16 else 0)
        fatsz = 1
        while ((count - res - rootsec - 2 * fatsz) // spc + 2) * width > fatsz * 512:
            fatsz = ((count - res - rootsec - 2 * fatsz) // spc + 2) * width // 512 + 1
        clusters = (count - res - rootsec - 2 * fatsz) // spc
        end, chain, blobs = (0xFFFF if fat16 else 0x0FFFFFFF), [], []

        def store(data):                                # -> first cluster
            first, n = 2 + len(chain), max(1, -(-len(data) // (spc * 512)))
            chain.extend([*range(first + 1, first + n), end])
            blobs.append((first, data))
            return first

        def entry(name, attr=0x20, cluster=0, size=0):
            stem, _, ext = name.partition(".")
            return (stem.ljust(8) + ext.ljust(3)).encode() + struct.pack("<B8xH4xHI", attr, cluster >> 16,
                                                                         cluster & 0xFFFF, size)
        if not fat16:
            store(b"")                                  # the root directory, one cluster
            assert 32 * (len(files) + 4) <= spc * 512
        dcim = store(b"")
        sub = entry(".", 0x10, dcim) + entry("..", 0x10) + entry("TEST.BIN", cluster=store(b"T" * 512), size=512)
        root = entry("KOMA", 8) + b"\xe5" + bytes(31)               # label, deleted entry
        root += b"\x41" + bytes(10) + b"\x0f" + bytes(20)           # long-name slot
        root += entry("DCIM", 0x10, dcim)
        root += b"".join(entry(n, cluster=store(d) if d else 0, size=len(d)) for n, d in files.items())
        mbr, boot, info = bytearray(512), bytearray(512), bytearray(512)
        mbr[446:462] = struct.pack("<B3sB3sII", 0, b"\xfe\xff\xff", 6 if fat16 else 0x0B, b"\xfe\xff\xff", part, count)
        boot[:11] = b"\xeb\x58\x90BSD  4.4"
        struct.pack_into("<HBHBHHBHHHII", boot, 11, 512, spc, res, 2, 16 * rootsec, 0, 0xF8, fatsz if fat16 else 0, 32,
                         255, part, count)
        ext = struct.pack("<BBBI11s8s", 0x80, 0, 0x29, 1, b"KOMA       ", b"FAT16   " if fat16 else b"FAT32   ")
        if fat16:
            boot[36:36 + len(ext)] = ext
        else:
            struct.pack_into("<IHHIHH", boot, 36, fatsz, 0, 0, 2, 1, 6)
            boot[64:64 + len(ext)] = ext
        struct.pack_into("<I", info, 0, 0x41615252)
        struct.pack_into("<III", info, 484, 0x61417272, clusters - len(chain), 2 + len(chain))
        struct.pack_into("<I", info, 508, 0xAA550000)
        mbr[510:] = boot[510:] = b"\x55\xaa"
        media = 0xFFF8 if fat16 else 0x0FFFFFF8
        fat = struct.pack(f"<{2 + len(chain)}{'H' if fat16 else 'I'}", media, end, *chain)
        rootpos = part + res + 2 * fatsz
        self.data, self.rootpos, self.fatpos, self.spc, self.fat16 = rootpos + rootsec, rootpos, part + res, spc, fat16
        out = [(0, mbr), (part, boot), (part + res, fat), (part + res + fatsz, fat), (rootpos, root),
               (self.data + (dcim - 2) * spc, sub)]
        out += [(self.data + (c - 2) * spc, d) for c, d in blobs if d]
        if not fat16:
            out += [(part + 1, info), (part + 6, boot), (part + 7, info)]
        with open(path, "wb") as f:
            f.truncate(sectors * 512)
            for lba, blob in out:
                f.seek(lba * 512)
                f.write(blob)

    def files(self):
        """{name: bytes} of the FAT16 root, read from the image file."""
        assert self.fat16
        out = {}
        with open(self.path, "rb") as f:
            def at(lba, n):
                f.seek(lba * 512)
                return f.read(n)
            fat, root = at(self.fatpos, 0x20000), at(self.rootpos, 512 * 32)
            for i in range(0, len(root), 32):
                e = root[i:i + 32]
                if not e[0]:
                    break
                if e[0] == 0xE5 or e[11] & 0x18:
                    continue
                cluster, size = struct.unpack("<HI", e[26:32])
                data = b""
                while len(data) < size:
                    data += at(self.data + (cluster - 2) * self.spc, self.spc * 512)
                    cluster, = struct.unpack_from("<H", fat, 2 * cluster)
                out[(e[:8].rstrip() + b"." + e[8:11].rstrip()).decode()] = data[:size]
        return out


def calls(m, site, script, after=None):
    """Run a generator of firmware calls, `r0 = yield fn, args...`, in the context of the task that reaches `site`."""
    uc, st = m.uc, {}
    regs = [UC_ARM_REG_R0 + i for i in range(13)] + [UC_ARM_REG_SP, UC_ARM_REG_LR]

    def hit(_):
        if "done" in st:
            return
        first = "gen" not in st
        if first:
            st.update(saved=[uc.reg_read(r) for r in regs])
            st["gen"] = script(m, (st["saved"][13] - 0x200) & ~7)
        try:
            fn, *args = next(st["gen"]) if first else st["gen"].send(uc.reg_read(UC_ARM_REG_R0))
        except StopIteration:
            st["done"] = True
            for r, v in zip(regs, st["saved"]):
                uc.reg_write(r, v)
            if after:
                m.schedule(after, lambda: m.stop("done"))
            return
        for i, a in enumerate(args):
            uc.reg_write(UC_ARM_REG_R0 + i, a)
        uc.reg_write(UC_ARM_REG_SP, (st["saved"][13] - 0x200) & ~7)
        uc.reg_write(UC_ARM_REG_LR, site | 1)
        uc.reg_write(UC_ARM_REG_PC, fn | 1)
    m.at(site, hit)
    return st


def text(m, at, s):
    m.uc.mem_write(at, s.encode() + b"\0")
    return at


@lru_cache(maxsize=1)
def koma_image():
    return loader.build_koma10(fw.stock())


def internal(emu, contents=None):
    """The internal memory area of `emu`'s flash; with `contents`, load it."""
    fl = emu.flash
    data, spare = (slice(IROM.start * n, IROM.stop * n) for n in (fl.SECTOR, fl.SPARE))
    if contents:
        fl.data[data], fl.spare[spare] = contents
    return bytes(fl.data[data]), bytes(fl.spare[spare])


@lru_cache(maxsize=4)
def internal_memory(module):
    """The internal memory, formatted by the firmware and holding `module` as GRMOD.BIN."""
    emu = Emu(Scenario(name="seed", image=koma_image(), card_present=False, max_insns=int(1.6e8)))
    out = {}

    def script(m, ram):
        yield FORMAT_DRIVE, 0
        yield MOUNT_DRIVE, 0
        yield ALLOC, POOL, ram, len(module) or 4, 0
        buf = m.u32(ram)
        m.uc.mem_write(buf, module)
        fd = yield OPEN, text(m, ram, "/IROM/GRMOD.BIN"), 0x200
        out["written"] = yield WRITE, fd, buf, len(module)
        out["closed"] = yield CLOSE, fd
    calls(emu.m, HOOK_PRE, script, after=1)
    rep = emu.run()
    assert out == dict(written=len(module), closed=0), (out, rep["stop_reason"])
    return internal(emu)


def listing(m, ram, path):
    d = yield OPENDIR, text(m, ram, path)
    assert d not in (0, 0xFFFFFFFF), path
    names = []
    for _ in range(80):
        p = yield READDIR, d
        if not p:
            break
        block = bytes(m.uc.mem_read(p, 512))
        for i in range(0, 512, 32):
            e = block[i:i + 32]
            assert e[11] != 0x0F and e[0] != 0xE5
            if e[0] and not e[11] & 8:
                names.append((e[:8].rstrip(b"\0 ") + b"." + e[8:11].rstrip(b"\0 ")).strip(b".").decode())
    else:
        raise AssertionError(f"{path}: the listing does not end")
    yield CLOSEDIR, d
    return names
