"""SD host controller (0x12044000) and SD card model for grdemu. Opt-in; grdemu's default boot is unchanged.

    from koma.emu.grdemu.boot import Emu, Scenario
    from koma.emu.grdemu.sdhost import SdConfig

    cfg = SdConfig(image="card.img", card_type="sdhc")    # "sdsc_v1" | "sdsc_v2" | "sdhc"
    emu = Emu(Scenario(name="x", image=container_bytes, sd_model=cfg, max_insns=int(1e8)))
    report = emu.run()                 # report["sd_model"] = emu.sd.summary()
    emu.sd.trace                       # list of dicts, one per command the card saw (see CmdRecord below)
    emu.sd.card.image.written          # {lba: 512-byte bytes} every sector written (latest content)
    emu.sd.card.image.write_log        # [(lba, count, cmd)] in order
    emu.sd.addressed()                 # trace entries for CMD17/18/24/25 only

  With sd_model set, the /ATA1 FileLayer stub is NOT installed: the firmware's own FAT layer, SD driver and card init
  run against this model. The image file is opened read-only and writes go to an in-memory overlay unless
  SdConfig(writeback=True). Make an image: `truncate -s <bytes> card.img` (sparse) or SdImage.create(path, bytes).
  Capacity reported in the CSD is derived from the image size (rounded down to what the CSD can encode).

CmdRecord fields (dict): seq, vt (virtual insns), tick (system timer ticks, 1 tick = 1 ms INFERRED), raw (value written
to the command register), cmd (index), acmd (bit 6 of raw), rsp (resolved response type), arg, card_state (before),
resp (32-bit int, or 128-bit int for R2, or None), timeout (bool), err (card status error bits), data
({dir, lba, count, done} or None), auto (True for the controller's automatic CMD12), note.

Evidence tags used below: STATIC = read in the firmware code (address given), INFERRED = TMIO-family or SD-spec
behaviour assumed for this chip, U = unknown, chosen by policy.
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field

BLOCK = 512

# ---------------------------------------------------------------------------------------------------------------
# Card


@dataclass
class SdConfig:
    image: str                              # raw card image on the host
    card_type: str = "sdsc_v2"              # sdsc_v1 | sdsc_v2 | sdhc
    writeback: bool = False                 # False: image opened read-only, writes kept in memory overlay
    present: bool = True
    write_protect: bool = False
    mid: int = 0x1b                         # CID manufacturer. 0x03/0x06/0x18/0x1c/0x31 select the firmware's
                                            # 32-sector chunk mode (0xc9de0..0xc9e04, STATIC)
    oid: bytes = b"SM"
    pnm: bytes = b"KOMA1"
    rca: int = 0xb368
    acmd41_busy_polls: int = 2              # busy ACMD41 answers before ready (SD spec allows up to 1 s)
    hc_requires_cmd8: bool = True           # SD spec: an HC card stays busy unless CMD8 was accepted AND HCS=1
    cmd1_policy: str = "timeout"            # SD card in idle given CMD1: "timeout" | "busy" | "ready"   (U)
    cmd8_bare_policy: str = "no_response"   # controller given bare 0x08 in auto mode: "no_response"|"hang"|"as_r7" (U)
    rsp_field: str = "honour"               # cmd bits 10:8 honoured ("honour") or ignored ("ignore") (U)
    timeout_sets_respend: bool = True       # cmd timeout raises RESPEND (bit 0) as well as CMDTIMEOUT (U)
    data_delay_insns: int = 400             # virtual insns from data start to DATAEND, plus per block below
    data_delay_per_block: int = 20
    capacity_bytes: int | None = None       # override; default = image size


class SdImage:
    """Raw image backing store. Overlay by default: the file is never modified."""

    def __init__(self, path, writeback=False):
        self.path = str(path)
        self.writeback = writeback
        self.size = os.path.getsize(self.path)
        self.fh = open(self.path, "r+b" if writeback else "rb")
        self.written = {}           # lba -> bytes (latest content)
        self.write_log = []         # (lba, count, cmd)
        self.read_log = []          # (lba, count, cmd)

    @staticmethod
    def create(path, size):
        with open(path, "wb") as f:
            f.truncate(size)
        return path

    def read(self, lba):
        if lba in self.written and not self.writeback:
            return self.written[lba]
        self.fh.seek(lba * BLOCK)
        data = self.fh.read(BLOCK)
        return data + bytes(BLOCK - len(data))

    def write(self, lba, data):
        assert len(data) == BLOCK
        self.written[lba] = bytes(data)
        if self.writeback:
            self.fh.seek(lba * BLOCK)
            self.fh.write(data)
            self.fh.flush()

    def sha256(self):
        """Hash of the card as the firmware sees it (file + overlay)."""
        h = hashlib.sha256()
        self.fh.seek(0)
        lba = 0
        while True:
            chunk = self.fh.read(1 << 20)
            if not chunk:
                break
            if self.written and not self.writeback:
                buf = bytearray(chunk)
                n = len(chunk) // BLOCK
                for i in range(n):
                    d = self.written.get(lba + i)
                    if d is not None:
                        buf[i * BLOCK:(i + 1) * BLOCK] = d
                chunk = bytes(buf)
            lba += len(chunk) // BLOCK
            h.update(chunk)
        return h.hexdigest()

    def close(self):
        self.fh.close()


def _bits(value, hi, lo, field_value):
    return value | ((field_value & ((1 << (hi - lo + 1)) - 1)) << lo)


def crc7(data: bytes) -> int:
    crc = 0
    for byte in data:
        for i in range(8):
            bit = ((byte >> (7 - i)) & 1) ^ ((crc >> 6) & 1)
            crc = ((crc << 1) & 0x7f) ^ (0x09 if bit else 0)
    return crc


def _with_crc(v128: int) -> int:
    body = (v128 >> 8).to_bytes(15, "big")
    return (v128 & ~0xff) | (crc7(body) << 1) | 1


def make_cid(mid, oid, pnm, prv=0x10, psn=0x4b4f4d41, year=2008, month=6):
    v = 0
    v = _bits(v, 127, 120, mid)
    v = _bits(v, 119, 104, int.from_bytes(oid[:2].ljust(2, b" "), "big"))
    v = _bits(v, 103, 64, int.from_bytes(pnm[:5].ljust(5, b" "), "big"))
    v = _bits(v, 63, 56, prv)
    v = _bits(v, 55, 24, psn)
    v = _bits(v, 19, 12, year - 2000)
    v = _bits(v, 11, 8, month)
    return _with_crc(v)


def csd_v1_fields(capacity):
    """Largest CSD v1 capacity <= capacity: (C_SIZE, C_SIZE_MULT, READ_BL_LEN, bytes). Prefer exact encodings."""
    best = None
    for bl in (9, 10, 11):
        for mult in range(7, -1, -1):
            unit = (1 << (mult + 2)) * (1 << bl)
            c = capacity // unit - 1
            if c < 0:
                continue
            c = min(c, 4095)
            got = (c + 1) * unit
            if best is None or got > best[3]:
                best = (c, mult, bl, got)
    return best


def make_csd_v1(capacity):
    c_size, mult, bl, got = csd_v1_fields(capacity)
    v = 0
    v = _bits(v, 127, 126, 0)
    v = _bits(v, 119, 112, 0x26)        # TAAC
    v = _bits(v, 103, 96, 0x32)         # TRAN_SPEED 25 MHz
    v = _bits(v, 95, 84, 0x5f5)         # CCC
    v = _bits(v, 83, 80, bl)            # READ_BL_LEN
    v = _bits(v, 79, 79, 1)             # READ_BL_PARTIAL
    v = _bits(v, 73, 62, c_size)
    v = _bits(v, 61, 50, 0x3ff)         # VDD currents (any)
    v = _bits(v, 49, 47, mult)
    v = _bits(v, 46, 46, 1)             # ERASE_BLK_EN
    v = _bits(v, 45, 39, 0x7f)          # SECTOR_SIZE
    v = _bits(v, 28, 26, 4)             # R2W_FACTOR
    v = _bits(v, 25, 22, bl)            # WRITE_BL_LEN
    return _with_crc(v), got


def make_csd_v2(capacity):
    c_size = capacity // (512 * 1024) - 1
    got = (c_size + 1) * 512 * 1024
    v = 0
    v = _bits(v, 127, 126, 1)
    v = _bits(v, 119, 112, 0x0e)
    v = _bits(v, 103, 96, 0x32)
    v = _bits(v, 95, 84, 0x5b5)
    v = _bits(v, 83, 80, 9)
    v = _bits(v, 69, 48, c_size)
    v = _bits(v, 46, 46, 1)
    v = _bits(v, 45, 39, 0x7f)
    v = _bits(v, 28, 26, 2)
    v = _bits(v, 25, 22, 9)
    return _with_crc(v), got


@dataclass
class CardResponse:
    kind: str                       # none | r1 | r1b | r2 | r3 | r6 | r7
    value: int | None = None
    timeout: bool = False           # card did not answer
    data: dict | None = None        # {"dir": "read"|"write", "lba": n, "count": n or None (open-ended)}
    err: int = 0
    note: str = ""


class SdCard:
    """SD card state machine (SD Physical Layer spec 2.00 behaviour, simplified). No emulator dependency."""
    IDLE, READY, IDENT, STBY, TRAN, DATA, RCV, PRG, DIS, INA = range(10)
    STATE_NAMES = ["idle", "ready", "ident", "stby", "tran", "data", "rcv", "prg", "dis", "ina"]
    OCR_VOLT = 0x00ff8000
    HCS = 1 << 30
    OUT_OF_RANGE, ADDRESS_ERROR, ILLEGAL_COMMAND, APP_CMD, READY_FOR_DATA = 1 << 31, 1 << 30, 1 << 22, 1 << 5, 1 << 8
    TYPES = ("sdsc_v1", "sdsc_v2", "sdhc")

    def __init__(self, cfg: SdConfig, image: SdImage | None = None):
        if cfg.card_type not in self.TYPES:
            raise ValueError(f"card_type must be one of {self.TYPES}")
        self.cfg = cfg
        self.kind = cfg.card_type
        self.image = image if image is not None else SdImage(cfg.image, cfg.writeback)
        cap = cfg.capacity_bytes if cfg.capacity_bytes is not None else self.image.size
        if self.kind == "sdhc":
            self.csd, self.capacity = make_csd_v2(cap)
        else:
            self.csd, self.capacity = make_csd_v1(cap)
        self.nblocks = self.capacity // BLOCK
        self.cid = make_cid(cfg.mid, cfg.oid, cfg.pnm)
        self.unmodelled = []
        self.power_on()

    @property
    def high_capacity(self):
        return self.kind == "sdhc"

    def power_on(self):
        self.state = self.IDLE
        self.rca = 0
        self.app_next = False
        self.cmd8_ok = False
        self.busy_left = self.cfg.acmd41_busy_polls
        self.ccs = False
        self.pending_err = 0
        self.bus_width = 1
        self.blocklen = BLOCK

    # -- helpers
    def status(self, state, extra=0, app=False):
        s = (state << 9) | extra | self.pending_err
        if state in (self.TRAN, self.STBY, self.IDLE, self.READY, self.IDENT):
            s |= self.READY_FOR_DATA
        if app:
            s |= self.APP_CMD
        self.pending_err = 0
        return s

    def _illegal(self, idx, why="illegal in state"):
        self.pending_err |= self.ILLEGAL_COMMAND
        return CardResponse("none", timeout=True, note=f"CMD{idx} {why} {self.STATE_NAMES[self.state]}")

    def ocr(self, ready):
        v = self.OCR_VOLT
        if ready:
            v |= 1 << 31
            if self.ccs:
                v |= self.HCS
        return v

    def block_of(self, arg):
        """(block, error bits). SDSC: byte address (must be block aligned). SDHC: block number."""
        if self.high_capacity:
            blk = arg
            if blk >= self.nblocks:
                return blk, self.OUT_OF_RANGE
            return blk, 0
        if arg % BLOCK:
            return arg // BLOCK, self.ADDRESS_ERROR
        if arg >= self.capacity:
            return arg // BLOCK, self.OUT_OF_RANGE
        return arg // BLOCK, 0

    # -- the command interface
    def command(self, idx, arg):
        if self.state == self.INA:
            return CardResponse("none", timeout=True, note="inactive")
        app = self.app_next
        self.app_next = False
        st = self.state
        if app and idx in (6, 13, 22, 23, 41, 42, 51):
            return self._acmd(idx, arg, st)
        if idx == 0:
            self.power_on()
            return CardResponse("none", note="go idle")
        if idx == 1:
            if st != self.IDLE or self.cfg.cmd1_policy == "timeout":
                return self._illegal(1, "CMD1 not answered (policy timeout) in")
            if self.cfg.cmd1_policy == "busy":
                return CardResponse("r3", self.ocr(False), note="CMD1 answered busy (policy)")
            self.ccs = False
            self.state = self.READY
            return CardResponse("r3", self.ocr(True), note="CMD1 answered ready (policy)")
        if idx == 2:
            if st != self.READY:
                return self._illegal(2)
            self.state = self.IDENT
            return CardResponse("r2", self.cid)
        if idx == 3:
            if st not in (self.IDENT, self.STBY):
                return self._illegal(3)
            self.rca = self.cfg.rca
            self.state = self.STBY
            s = self.status(st)
            r6 = (self.rca << 16) | ((s >> 8) & 0xc000) | ((s >> 6) & 0x2000) | (s & 0x1fff)
            return CardResponse("r6", r6)
        if idx == 7:
            if (arg >> 16) != self.rca or self.rca == 0:
                if st in (self.TRAN, self.DATA, self.RCV, self.PRG):
                    self.state = self.STBY if st == self.TRAN else self.DIS
                return CardResponse("none", timeout=True, note="CMD7 other RCA: deselect, no response")
            if st not in (self.STBY, self.TRAN, self.DIS):
                return self._illegal(7)
            self.state = self.TRAN
            return CardResponse("r1b", self.status(st))
        if idx == 8:
            if self.kind == "sdsc_v1":
                return self._illegal(8, "v1 card has no CMD8; no response in")
            if st != self.IDLE:
                return self._illegal(8)
            if ((arg >> 8) & 0xf) != 1:
                return CardResponse("none", timeout=True, note="CMD8 VHS not supported: no response")
            self.cmd8_ok = True
            return CardResponse("r7", arg & 0xfff)
        if idx in (9, 10):
            if (arg >> 16) != self.rca or st != self.STBY:
                return self._illegal(idx, "addressed to other RCA or")
            return CardResponse("r2", self.csd if idx == 9 else self.cid)
        if idx == 12:
            if st not in (self.DATA, self.RCV):
                return self._illegal(12)
            self.state = self.TRAN
            return CardResponse("r1b", self.status(st))
        if idx == 13:
            if (arg >> 16) != self.rca or st in (self.IDLE, self.READY, self.IDENT, self.INA):
                return self._illegal(13)
            return CardResponse("r1", self.status(st))
        if idx == 16:
            if st != self.TRAN:
                return self._illegal(16)
            if not self.high_capacity:
                self.blocklen = arg
            return CardResponse("r1", self.status(st))
        if idx in (17, 18, 24, 25):
            if st != self.TRAN:
                return self._illegal(idx)
            blk, err = self.block_of(arg)
            if err:
                return CardResponse("r1", self.status(st, err), err=err,
                                    note=f"CMD{idx} arg {arg:#x} -> block {blk} rejected")
            read = idx in (17, 18)
            self.state = self.DATA if read else self.RCV
            return CardResponse("r1", self.status(st), data={
                "dir": "read" if read else "write", "lba": blk, "count": 1 if idx in (17, 24) else None})
        if idx == 55:
            if st not in (self.IDLE, self.READY, self.IDENT) and (arg >> 16) != self.rca:
                return self._illegal(55, "other RCA in")
            self.app_next = True
            return CardResponse("r1", self.status(st, app=True))
        self.unmodelled.append(idx)
        return self._illegal(idx, "unmodelled/illegal")

    def _acmd(self, idx, arg, st):
        if idx == 41:
            if st != self.IDLE:
                return self._illegal(41, "ACMD41 in")
            if arg & self.OCR_VOLT == 0:
                return CardResponse("r3", self.ocr(False), note="ACMD41 inquiry")
            hc_ok = (arg & self.HCS) and (self.cmd8_ok or not self.cfg.hc_requires_cmd8)
            if self.high_capacity and not hc_ok:
                return CardResponse("r3", self.ocr(False), note="SDHC busy: host is not HC-capable")
            if self.busy_left > 0:
                self.busy_left -= 1
                return CardResponse("r3", self.ocr(False), note="busy")
            self.ccs = self.high_capacity
            self.state = self.READY
            return CardResponse("r3", self.ocr(True), note="ready")
        if idx == 6:
            if st != self.TRAN:
                return self._illegal(6, "ACMD6 in")
            self.bus_width = 4 if (arg & 3) == 2 else 1
            return CardResponse("r1", self.status(st, app=True))
        self.unmodelled.append(0x40 | idx)
        return self._illegal(idx, "ACMD unmodelled")

    # data phase, called by the host
    def read_block(self, lba):
        return self.image.read(lba)

    def write_block(self, lba, data):
        self.image.write(lba, data)

    def data_done(self):
        """Transfer finished without CMD12 (single block)."""
        if self.state in (self.DATA, self.RCV):
            self.state = self.TRAN


# ---------------------------------------------------------------------------------------------------------------
# Host controller

# Status bits. Low half = reg 0x38, high half = reg 0x3c; 0x218 reads both as one word (INFERRED: the wait helper
# 0x268f8 tests bits 0, 2, 5, 7, 24, 25, 30 of 0x218 and the ISR acks 0x38, which only fits if they are one status).
RESPEND, DATAEND, CARD_REMOVE, CARD_INSERT, PRESENT, WRITABLE = 1, 1 << 2, 1 << 3, 1 << 4, 1 << 5, 1 << 7
ERR_CMD_IDX, ERR_CRC, ERR_STOPBIT, ERR_DATATIMEOUT, ERR_RXOVER, ERR_TXUNDER, ERR_CMDTIMEOUT = (1 << b for b in
                                                                                         range(16, 23))
RXRDY, TXRQ, CMD_BUSY, ILL_ACCESS = 1 << 24, 1 << 25, 1 << 30, 1 << 31
STATE_BITS = PRESENT | WRITABLE | CMD_BUSY
IRQ_SOURCES = (RESPEND | DATAEND | CARD_REMOVE | CARD_INSERT | 0x7f0000 | RXRDY | TXRQ | ILL_ACCESS)

# Auto response table (controller "auto" mode, cmd bits 10:8 = 0). (acmd, index) -> (type, data dir, multi).
# Every value the stock firmware writes (controller README 1.4) is listed; others are guesses, logged as such.
AUTO = {
    (0, 0): ("none", None, False), (0, 1): ("r3", None, False), (0, 2): ("r2", None, False),
    (0, 3): ("r6", None, False), (0, 7): ("r1b", None, False), (0, 9): ("r2", None, False),
    (0, 10): ("r2", None, False), (0, 12): ("r1b", None, False), (0, 13): ("r1", None, False),
    (0, 16): ("r1", None, False), (0, 17): ("r1", "read", False), (0, 18): ("r1", "read", True),
    (0, 24): ("r1", "write", False), (0, 25): ("r1", "write", True), (0, 55): ("r1", None, False),
    (1, 41): ("r3", None, False), (1, 6): ("r1", None, False),
}
STOCK_VALUES = {0x00, 0x01, 0x02, 0x03, 0x07, 0x09, 0x0c, 0x11, 0x12, 0x18, 0x19, 0x37, 0x46, 0x69}
RSP_FIELD = {3: "none", 4: "r1", 5: "r1b", 6: "r2", 7: "r3"}


class _Ev:
    """Comparable callable for Machine.schedule (its heap sorts tuples that may tie on time and index)."""

    def __init__(self, fn):
        self.fn = fn

    def __call__(self):
        self.fn()

    def __lt__(self, other):
        return False


class NullFileLayer:
    """Stands in for stubs.FileLayer in reports when the real driver runs."""

    def __init__(self):
        self.ops = []
        self.stub_notes = [{"name": "sd_register_model", "address": "0x12044000, DMA 0x1200c1e0",
                            "skips": "nothing in firmware: /ATA1 FAT, driver and card init run for real against "
                                     "grdemu.sdhost (a model of the controller and card)"}]


class DmaTap:
    """Wraps whatever model serves page 0x1200c000 (Unknown, or grdui's DmaPage). Records the SD channel registers
    written by 0x26a74 (+0x1e0 start, +0x1e4 last word, +0x1e8, +0x1f0 direction 3 read / 1 write, STATIC) and serves
    +0x1ec progress in words (INFERRED from 0x268f8 op 7, which compares it with blocks<<7). Everything is forwarded."""
    BASE = 0x1200c000
    name = "dma-tap"

    def __init__(self, machine, prev):
        self.m = machine
        self.prev = prev
        self.regs = {}
        self.progress = 0

    def note(self, addr):
        off = addr - self.BASE
        return "" if 0x1e0 <= off <= 0x1f0 else self.prev.note(addr)

    def read(self, addr, size):
        value = self.prev.read(addr, size)
        if addr - self.BASE == 0x1ec:
            return self.progress
        return value

    def write(self, addr, size, value):
        self.regs[addr - self.BASE] = value
        self.prev.write(addr, size, value)


class SdHost:
    """TMIO-style SD host at 0x12044000 (16-bit registers at a 4-byte stride, controller README 1.1)."""
    BASE = 0x12044000
    name = "sdhost"
    MODELLED = {0x000, 0x008, 0x00c, 0x010, 0x014, 0x018, 0x01c, 0x020, 0x024, 0x028, 0x02c, 0x030, 0x034, 0x038,
                0x03c, 0x040, 0x044, 0x048, 0x04c, 0x050, 0x058, 0x05c, 0x060, 0x1b0, 0x1c0, 0x200, 0x204, 0x208,
                0x20c, 0x210, 0x214, 0x218}

    def __init__(self, machine, card: SdCard, ticks=lambda: 0, intc=None):
        self.m = machine
        self.card = card
        self.cfg = card.cfg
        self.ticks = ticks
        self.intc = intc
        self.regs = {0x40: 0xffff, 0x44: 0xffff, 0x204: 1}   # reset values U: fully masked IRQs, gate closed
        self.events = CARD_INSERT if self.cfg.present else 0
        self.resp = [0] * 8
        self.err_detail = [0, 0]
        self.xfer = None
        self.trace = []
        self.unknown_reads = {}
        self.dma = None
        self.notes = []

    # ---- status
    def state_bits(self):
        s = 0
        if self.cfg.present:
            s |= PRESENT
            if not self.cfg.write_protect:
                s |= WRITABLE
        return s

    def status(self):
        return (self.events & ~STATE_BITS) | self.state_bits()

    def _irq(self):
        if self.intc is None:
            return
        mask = (self.regs.get(0x40, 0xffff) & 0xffff) | ((self.regs.get(0x44, 0xffff) & 0xffff) << 16)
        on = bool(self.events & IRQ_SOURCES & ~mask)
        was = bool(self.intc.lines & (1 << 17))
        self.intc.set_line(17, on)
        if on and not was:
            self.m.want_stop = True

    def _raise(self, bits):
        self.events |= bits
        self._irq()

    # ---- MMIO
    def note(self, addr):
        return "" if (addr - self.BASE) in self.MODELLED else "SDHOST-UNMODELLED"

    def read(self, addr, size):
        off = addr - self.BASE
        if off == 0x218:
            return self.status()
        if off == 0x38:
            return self.status() & 0xffff
        if off == 0x3c:
            return self.status() >> 16
        if 0x18 <= off <= 0x34 and not off & 3:
            return self.resp[(off - 0x18) >> 2]
        if off in (0x58, 0x5c):
            return self.err_detail[(off - 0x58) >> 2]
        if off == 0x60:
            return self._pio_read()
        if off not in self.MODELLED:
            self.unknown_reads[off] = self.unknown_reads.get(off, 0) + 1
        return self.regs.get(off, 0)

    def write(self, addr, size, value):
        off = addr - self.BASE
        self._ensure_tap()
        if off == 0x38:
            self.events &= ~(~value & 0xffff)
            self._irq()
            return
        if off == 0x3c:
            self.events &= ~((~value & 0xffff) << 16)
            self._irq()
            return
        if off in (0x58, 0x5c):
            self.err_detail[(off - 0x58) >> 2] &= value
            return
        if off == 0x60:
            self._pio_write(value)
            return
        self.regs[off] = value
        if off in (0x40, 0x44):
            self._irq()
        elif off == 0x000:
            self._command(value)
        elif off in (0x204, 0x1b0):
            self._try_dma()
        elif off == 0x1c0 and not value & 1:
            self._soft_reset()

    def _soft_reset(self):
        """0x1c0 written 0 (0x263d2 writes 1, 0, 1). INFERRED TMIO: reset clears status and aborts data."""
        self.events &= ~(RESPEND | DATAEND | 0x7f0000 | RXRDY | TXRQ)
        self.err_detail = [0, 0]
        self.xfer = None
        self._irq()

    def _ensure_tap(self):
        page = DmaTap.BASE >> 12
        cur = self.m.page_model.get(page, self.m.default_model)
        if self.dma is None:
            self.dma = DmaTap(self.m, cur)
        if cur is not self.dma:
            self.dma.prev = cur
            self.m.page_model[page] = self.dma

    # ---- commands
    def _decode(self, raw):
        idx, acmd, rsp = raw & 0x3f, (raw >> 6) & 1, (raw >> 8) & 7
        if self.cfg.rsp_field == "ignore":
            rsp = 0
        if rsp:
            kind = RSP_FIELD.get(rsp, "r1")
            ddir = None
            if raw & (1 << 11):
                ddir = "read" if raw & (1 << 12) else "write"
            return kind, ddir, bool(raw & (1 << 13)), "explicit"
        if (acmd, idx) == (0, 8):
            return None, None, False, "bare-cmd8"
        if (acmd, idx) in AUTO:
            k, d, mlt = AUTO[(acmd, idx)]
            return k, d, mlt, "auto"
        return "r1", None, False, "auto-guess"

    def _command(self, raw):
        idx = raw & 0x3f
        kind, ddir, multi, how = self._decode(raw)
        rec = {"seq": len(self.trace), "vt": self.m.vt if self.m else 0, "tick": self.ticks(), "raw": raw,
               "cmd": idx, "acmd": bool(raw & 0x40), "arg": self._arg(), "card_state": SdCard.STATE_NAMES[
                   self.card.state], "rsp": kind, "resp": None, "timeout": False, "err": 0, "data": None,
               "auto": False, "note": how if how != "auto" else ""}
        self.trace.append(rec)
        if raw not in STOCK_VALUES and how == "auto":
            rec["note"] = "not a stock command value"
        if not self.cfg.present:
            return self._timeout(rec, "no card")
        if how == "bare-cmd8":
            pol = self.cfg.cmd8_bare_policy
            rec["note"] = f"bare 0x08, policy {pol}"
            if pol == "hang":
                return
            if pol == "no_response":
                return self._timeout(rec, "bare CMD8 not sent (policy)")
            kind = "r1"
        r = self.card.command(idx, rec["arg"])
        if r.note:
            rec["note"] = (rec["note"] + "; " if rec["note"] else "") + r.note
        if r.timeout:
            return self._timeout(rec, "")
        rec["resp"] = r.value
        rec["err"] = r.err
        rec["card_resp"] = r.kind
        if r.kind == "r2" and kind != "r2" or kind == "r2" and r.kind != "r2":
            rec["note"] += f"; controller expected {kind}, card sent {r.kind}"
        if kind == "r2" and r.kind == "r2":
            v = r.value >> 8
            self.resp = [(v >> (16 * i)) & 0xffff for i in range(8)]
        elif kind not in ("none",) and r.value is not None:
            self.resp[0] = r.value & 0xffff
            self.resp[1] = (r.value >> 16) & 0xffff
        self._raise(RESPEND)
        if r.data is not None:
            if ddir is None or ddir != r.data["dir"]:
                rec["note"] += f"; controller data dir {ddir} vs card {r.data['dir']}"
            self._start_data(rec, r.data, multi)
        elif ddir is not None:
            # card refused (e.g. OUT_OF_RANGE): no data comes, the controller's data timer expires (INFERRED)
            rec["data"] = {"dir": ddir, "lba": None, "count": 0, "done": 0, "refused": True}
            self.m.schedule(self.cfg.data_delay_insns, _Ev(lambda: self._data_timeout(rec)))

    def _arg(self):
        return (self.regs.get(0x08, 0) & 0xffff) | ((self.regs.get(0x0c, 0) & 0xffff) << 16)

    def _timeout(self, rec, why):
        rec["timeout"] = True
        if why:
            rec["note"] = (rec["note"] + "; " if rec["note"] else "") + why
        self.err_detail[1] |= 1         # INFERRED: TMIO ERR_STS2 bit 0 = response timeout; 0x264f0 tests != 0
        bits = ERR_CMDTIMEOUT
        if self.cfg.timeout_sets_respend:
            bits |= RESPEND
        self._raise(bits)

    def _data_timeout(self, rec):
        self.err_detail[1] |= 1 << 4     # INFERRED: some read/write data timeout detail bit
        self._raise(ERR_DATATIMEOUT)
        rec["note"] += "; data timeout raised"

    # ---- data
    def _start_data(self, rec, d, multi):
        blklen = self.regs.get(0x4c, 0) & 0xffff
        if d["count"] is None:          # multi-block
            if self.regs.get(0x10, 0) & 0x100:
                count = self.regs.get(0x14, 0) & 0xffff
                autostop = True
            else:
                count = None
                autostop = False
        else:
            count, autostop = 1, False
        rec["data"] = {"dir": d["dir"], "lba": d["lba"], "count": count, "done": 0, "blklen": blklen,
                       "autostop": autostop, "mode": None}
        if blklen != BLOCK:
            rec["note"] += f"; block length register {blklen} != 512"
        self.xfer = {"rec": rec, "dir": d["dir"], "lba": d["lba"], "count": count, "done": 0, "autostop": autostop,
                     "multi": d["count"] is None, "buf": bytearray(), "started": False}
        if self.regs.get(0x1b0, 0) & 2:
            self._try_dma()
        else:
            rec["data"]["mode"] = "pio"
            self.xfer["started"] = True
            if d["dir"] == "read":
                self._pio_load()
            else:
                self._raise(TXRQ)

    def _limit(self, lba, n):
        """Blocks actually transferable before the end of the card (SD spec: OUT_OF_RANGE on crossing)."""
        if n is None:
            return None
        return max(0, min(n, self.card.nblocks - lba))

    def _try_dma(self):
        x = self.xfer
        if x is None or x["started"] or not self.regs.get(0x1b0, 0) & 2:
            return
        if self.regs.get(0x204, 1) & 1:
            return                     # gate: 0x26530 / ISR 0x25ee8 write 0x204=0 to start data (STATIC writes,
                                       # INFERRED meaning)
        x["started"] = True
        x["rec"]["data"]["mode"] = "dma"
        n = x["count"]
        if n is None:
            dma = self.dma.regs if self.dma else {}
            n = ((dma.get(0x1e4, 0) + 4 - dma.get(0x1e0, 0)) & 0xffffffff) // BLOCK
        delay = self.cfg.data_delay_insns + self.cfg.data_delay_per_block * max(n, 1)
        self.m.schedule(delay, _Ev(lambda: self._dma_run(x, n)))

    def _dma_run(self, x, n):
        if self.xfer is not x:
            return
        dma = self.dma.regs if self.dma else {}
        addr = dma.get(0x1e0, 0)
        last = dma.get(0x1e4, 0)
        ddir = dma.get(0x1f0, 0)
        want = 3 if x["dir"] == "read" else 1
        if ddir != want:
            x["rec"]["note"] += f"; DMA dir reg {ddir} != {want}"
        room = ((last + 4 - addr) & 0xffffffff) // BLOCK
        if room < n:
            x["rec"]["note"] += f"; DMA room {room} blocks < {n}"
            n = room
        ok = self._limit(x["lba"], n)
        cmd = x["rec"]["cmd"]
        for i in range(ok):
            lba = x["lba"] + i
            if x["dir"] == "read":
                self.m.uc.mem_write(addr + i * BLOCK, self.card.read_block(lba))
            else:
                self.card.write_block(lba, bytes(self.m.uc.mem_read(addr + i * BLOCK, BLOCK)))
        log = self.card.image.read_log if x["dir"] == "read" else self.card.image.write_log
        if ok:
            log.append((x["lba"], ok, cmd))
        if self.dma:
            self.dma.progress = ok * BLOCK // 4
        x["done"] = ok
        x["rec"]["data"]["done"] = ok
        self._finish(x, ok < n)

    def _finish(self, x, crossed_end):
        if crossed_end:
            x["rec"]["err"] |= SdCard.OUT_OF_RANGE
            x["rec"]["note"] += "; transfer crossed end of card"
            self.card.pending_err |= SdCard.OUT_OF_RANGE
        if x["multi"] and x["autostop"]:
            r = self.card.command(12, 0)
            self.trace.append({"seq": len(self.trace), "vt": self.m.vt, "tick": self.ticks(), "raw": None, "cmd": 12,
                               "acmd": False, "arg": 0, "card_state": "data" if x["dir"] == "read" else "rcv",
                               "rsp": "r1b", "resp": r.value, "timeout": r.timeout, "err": 0, "data": None,
                               "auto": True, "note": "auto CMD12 (0x10 bit 8, INFERRED TMIO STOP_SEC)"})
        elif not x["multi"]:
            self.card.data_done()
        self.xfer = None
        self._raise(DATAEND)

    # ---- PIO (firmware path when [0x1a9008]==0: 0x26530 / 0x2660c; halfwords, low byte first, STATIC byte swap)
    def _pio_load(self):
        x = self.xfer
        lba = x["lba"] + x["done"]
        if x["count"] is not None and x["done"] >= x["count"] or lba >= self.card.nblocks:
            return self._pio_end(x)
        x["buf"] = bytearray(self.card.read_block(lba))
        self.card.image.read_log.append((lba, 1, x["rec"]["cmd"]))
        self._raise(RXRDY)

    def _pio_end(self, x):
        crossed = x["count"] is not None and x["done"] < x["count"]
        self.events &= ~(RXRDY | TXRQ)
        x["rec"]["data"]["done"] = x["done"]
        self._finish(x, crossed)

    def _pio_read(self):
        x = self.xfer
        if x is None or x["dir"] != "read" or not x["buf"]:
            self._raise(ILL_ACCESS)
            return 0
        b0, b1 = x["buf"][0], x["buf"][1]
        del x["buf"][:2]
        if not x["buf"]:
            self.events &= ~RXRDY
            x["done"] += 1
            self._pio_load()
        return b0 | (b1 << 8)

    def _pio_write(self, value):
        x = self.xfer
        if x is None or x["dir"] != "write":
            self._raise(ILL_ACCESS)
            return
        x["buf"] += bytes([value & 0xff, (value >> 8) & 0xff])
        if len(x["buf"]) >= BLOCK:
            lba = x["lba"] + x["done"]
            if lba < self.card.nblocks:
                self.card.write_block(lba, bytes(x["buf"][:BLOCK]))
                self.card.image.write_log.append((lba, 1, x["rec"]["cmd"]))
            x["buf"] = bytearray()
            x["done"] += 1
            if x["count"] is not None and x["done"] >= x["count"] or x["lba"] + x["done"] >= self.card.nblocks:
                self._pio_end(x)

    # ---- results
    def addressed(self):
        return [r for r in self.trace if r["cmd"] in (17, 18, 24, 25) and not r["auto"]]

    def summary(self, max_trace=400):
        def fmt(r):
            d = dict(r)
            for k in ("raw", "arg"):
                if d.get(k) is not None:
                    d[k] = hex(d[k])
            if d.get("resp") is not None:
                d["resp"] = hex(d["resp"])
            d["err"] = hex(d["err"])
            return d
        img = self.card.image
        return {
            "card_type": self.card.kind, "capacity_bytes": self.card.capacity, "blocks": self.card.nblocks,
            "image": img.path, "writeback": img.writeback, "card_state": SdCard.STATE_NAMES[self.card.state],
            "ccs": self.card.ccs, "commands": len(self.trace), "addressed_commands": len(self.addressed()),
            "sectors_written": len(img.written), "write_log": img.write_log[:200], "read_log_len": len(img.read_log),
            "policies": {k: getattr(self.cfg, k) for k in ("cmd1_policy", "cmd8_bare_policy", "rsp_field",
                                                           "timeout_sets_respend", "acmd41_busy_polls",
                                                           "hc_requires_cmd8")},
            "unknown_register_reads": {hex(k): v for k, v in sorted(self.unknown_reads.items())},
            "card_unmodelled_commands": self.card.unmodelled,
            "trace": [fmt(r) for r in self.trace[:max_trace]],
            "simulated": True,
        }


def install(emu, cfg: SdConfig):
    """Called by grdemu.boot.Emu when Scenario.sd_model is set. Replaces the /ATA1 FileLayer stub."""
    if isinstance(cfg, dict):
        cfg = SdConfig(**cfg)
    m = emu.m
    card = SdCard(cfg)
    host = SdHost(m, card, ticks=lambda: emu.timer.ticks, intc=emu.intc)
    m.map_model(SdHost.BASE, 0x1000, host)
    host._ensure_tap()
    emu.files = NullFileLayer()
    m.event("ASSUME", f"SD model: {cfg.card_type} image={os.path.basename(cfg.image)} capacity={card.capacity} "
                      f"policies cmd1={cfg.cmd1_policy} cmd8_bare={cfg.cmd8_bare_policy} rsp_field={cfg.rsp_field} "
                      f"timeout_respend={cfg.timeout_sets_respend}. Register semantics partly INFERRED (TMIO).")
    return host
