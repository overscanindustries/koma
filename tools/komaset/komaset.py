#!/usr/bin/env python3
"""komaset: convert the camera's raw 4 KB settings block to and from named plain text.

  python3 tools/komaset/komaset.py dump PARAM.CUR [-o settings.txt]
  python3 tools/komaset/komaset.py apply settings.txt -o PARAM.DAT [--base PARAM.CUR] [--force]
  python3 tools/komaset/komaset.py diff A.bin B.bin
  python3 tools/komaset/komaset.py merge --target target.cur --source source.cur -o PARAM.DAT
  python3 tools/komaset/komaset.py check PARAM.bin
  python3 tools/komaset/komaset.py info

Any block file is accepted by any command, whatever its name (PARAM.CUR, PARAM.SAV from BACK UP TO SD, PARAM.DAT).
Stdlib only. Reads inputs, writes only the -o output. See tools/komaset/README.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KOMA_OFF = 0x8B0
KOMA_MAGIC = b"KOMA"
CHECKSUM_ALGO = "u32-sum-of-u16be"


class MapError(Exception):
    pass


def _int(v):
    return int(v, 0) if isinstance(v, str) else int(v)


# Labels that earlier dumps used and the map no longer has; apply still reads them.
OLD_LABELS = {
    "save_to_card": {"SAVE": 1, "SAVED": 2, "FAILED": 3},
    "recipe_rcp_active": {"OFF": 0},
    "koma_features": {"ESSENTIALS": 1},
    "auto_iso_max": {"STOCK": 0},
    "auto_iso_slow_shutter": {"STOCK": 0},
    "recipe_rp_adjlever": {"ON": 0, "OFF": 1},
}
# Fields of earlier dumps that the map no longer names.
OLD_FIELDS = [{"name": "rcp6_select_colour", "offset": 0x909, "type": "u8", "range": [0, 6]}]


class Field:
    def __init__(self, d):
        self.name = d["name"]
        self.label = d.get("label", self.name)
        self.page = d.get("page", "misc")
        self.offset = _int(d["offset"])
        self.size = int(d.get("size", 1))
        self.type = d.get("type", "u8")
        self.range = d.get("range")
        self.persist = d.get("persist")
        self.body_specific = d.get("body_specific")
        self.confidence = d.get("confidence")
        self.values = {_int(k): v for k, v in (d.get("values") or {}).items()}
        bits = d.get("bits") or {}
        if isinstance(bits, list):
            bits = {str(i): n for i, n in enumerate(bits) if n}
        self.bits = {_int(k): v for k, v in bits.items()}
        if self.type not in ("enum", "u8", "u16", "u32", "i8", "bitfield", "bytes"):
            raise MapError(f"field {self.name}: unknown type {self.type}")
        self.rev_values = {str(v).strip().upper(): k for k, v in self.values.items()}
        self.rev_bits = {str(v).upper(): k for k, v in self.bits.items()}

    @property
    def end(self):
        return self.offset + self.size

    def raw(self, blk):
        return bytes(blk[self.offset:self.end])

    def _uint(self, blk):
        return int.from_bytes(self.raw(blk), "big")

    def render(self, blk):
        """Return (value_text, comment_text)."""
        r = self.raw(blk)
        if self.type == "bytes":
            return r.hex(" "), f"0x{self.offset:03x}"
        v = int.from_bytes(r, "big")
        raw = f"0x{v:0{self.size * 2}x}"
        c = f"0x{self.offset:03x} = {raw}"
        if self.type == "enum":
            return (self.values[v] if v in self.values else raw), c
        if self.type == "bitfield":
            names = [self.bits.get(b, f"BIT{b}") for b in range(self.size * 8) if v >> b & 1]
            return ("|".join(names) if names else "NONE"), c
        if self.type == "i8":
            return str(v - 256 if v > 127 else v), c
        if self.range and not (self.range[0] <= v <= self.range[1]):
            return raw, c  # out-of-range stored value (e.g. erased 0xff): keep it verbatim as hex
        return str(v), c

    def parse(self, text):
        """Return bytes for text, or raise ValueError."""
        t = text.strip()
        if self.type == "bytes":
            b = bytes.fromhex(t.replace(",", " "))
            if len(b) != self.size:
                raise ValueError(f"need {self.size} bytes, got {len(b)}")
            return b
        old = OLD_LABELS.get(self.name, {})
        if t.upper() in old and t.upper() not in self.rev_values:
            v = old[t.upper()]
        elif self.type == "enum":
            if t.upper() in self.rev_values:
                v = self.rev_values[t.upper()]
            else:
                try:
                    v = int(t, 0)
                except ValueError:
                    raise ValueError(f"unknown enum label {t!r}")
                if not t.lower().startswith("0x"):
                    raise ValueError(f"unknown enum label {t!r} (raw values need 0x prefix)")
                if v >= 1 << (self.size * 8):
                    raise ValueError(f"raw value {t} does not fit in {self.size} byte(s)")
                # unknown raw values are accepted: dump emits them verbatim (e.g. erased 0xff)
        elif self.type == "bitfield":
            v = 0
            if t.upper() not in ("NONE", "0", ""):
                for p in t.split("|"):
                    p = p.strip().upper()
                    if p in self.rev_bits:
                        v |= 1 << self.rev_bits[p]
                    elif p.startswith("BIT") and p[3:].isdigit():
                        v |= 1 << int(p[3:])
                    else:
                        try:
                            v |= int(p, 0)
                        except ValueError:
                            raise ValueError(f"unknown flag {p!r}")
            if v >= 1 << (self.size * 8):
                raise ValueError("flags exceed field width")
        else:
            try:
                v = int(t, 0)
            except ValueError:
                raise ValueError(f"not an integer: {t!r}")
            if self.range and not t.lower().startswith("0x") and not (self.range[0] <= v <= self.range[1]):
                raise ValueError(f"{v} outside range {self.range[0]}..{self.range[1]}")
            if self.type == "i8":
                if not -128 <= v <= 127:
                    raise ValueError("outside i8")
                v &= 0xFF
            elif v < 0 or v >= 1 << (self.size * 8):
                raise ValueError(f"does not fit in {self.size} byte(s)")
        return v.to_bytes(self.size, "big")


class Map:
    def __init__(self, path):
        d = json.loads(Path(path).read_text())
        m = d["meta"]
        self.firmware = m.get("firmware", "?")
        self.base = _int(m.get("block_base", "0x1b000"))
        self.size = int(m.get("block_size", 4096))
        mg = m.get("magic", {"offset": 0, "bytes": "4d473148"})
        self.magic_off = _int(mg["offset"])
        self.magic = bytes.fromhex(mg["bytes"])
        cs = m.get("checksum", {})
        self.cs_algo = cs.get("algo", CHECKSUM_ALGO)
        if self.cs_algo != CHECKSUM_ALGO:
            raise MapError(f"unsupported checksum algo {self.cs_algo!r} (only {CHECKSUM_ALGO})")
        self.cs_range = tuple(cs.get("range", [0, self.size - 4]))
        self.cs_off = _int(cs.get("offset", self.size - 4))
        self.cs_size = int(cs.get("size", 4))
        self.cs_endian = cs.get("endian", "big")
        self.fields = [Field(f) for f in d.get("fields", [])]
        self.pages = []
        for f in self.fields:
            if f.page not in self.pages:
                self.pages.append(f.page)
        self.by_name = {}
        for f in self.fields:
            if f.name in self.by_name:
                raise MapError(f"duplicate field name {f.name}")
            self.by_name[f.name] = f
        for old in OLD_FIELDS:
            self.by_name.setdefault(old["name"], Field(old))
        self.exclude = [(_int(e["offset"]), int(e.get("size", 1)), e.get("reason", ""))
                        for e in d.get("exclude_on_merge", [])]

    def covered(self):
        """Set-free coverage: list of bool per byte for mapped fields + checksum."""
        cov = [False] * self.size
        for f in self.fields:
            for i in range(f.offset, min(f.end, self.size)):
                cov[i] = True
        for i in range(self.cs_off, min(self.cs_off + self.cs_size, self.size)):
            cov[i] = True
        return cov

    def unmapped_ranges(self, blk=None, other=None):
        """Ranges (start, end_exclusive) of unmapped bytes; if blk and other given, only differing ones."""
        cov = self.covered()
        out, s = [], None
        for i in range(self.size):
            hit = (not cov[i]) and (blk is None or blk[i] != other[i])
            if hit and s is None:
                s = i
            if not hit and s is not None:
                out.append((s, i))
                s = None
        if s is not None:
            out.append((s, self.size))
        return out


# ---- checksum -------------------------------------------------------------

def compute_checksum(blk, m):
    """Sum of big-endian u16 halfwords over meta.range, truncated to the checksum width."""
    lo, hi = m.cs_range
    seg = bytes(blk[lo:hi])
    t = sum(int.from_bytes(seg[i:i + 2], "big") for i in range(0, len(seg) - 1, 2))
    return t & ((1 << (8 * m.cs_size)) - 1)


def stored_checksum(blk, m):
    return int.from_bytes(blk[m.cs_off:m.cs_off + m.cs_size], m.cs_endian)


def set_checksum(blk, m):
    blk[m.cs_off:m.cs_off + m.cs_size] = compute_checksum(blk, m).to_bytes(m.cs_size, m.cs_endian)


def koma_info(blk):
    if bytes(blk[KOMA_OFF:KOMA_OFF + 4]) == KOMA_MAGIC:
        return blk[KOMA_OFF + 4]
    return None


KSIO_OFF = 0x8D0
KSIO_MAGIC = b"KSIO"
KSIO_TAG_OFF = 0x8D5
KSIO_TAG_LEN = 7


def ksio_tag(blk):
    """The 7-byte firmware tag from the KSIO sub-header (text), or None when the block has no KSIO magic."""
    if bytes(blk[KSIO_OFF:KSIO_OFF + 4]) == KSIO_MAGIC:
        return bytes(blk[KSIO_TAG_OFF:KSIO_TAG_OFF + KSIO_TAG_LEN]).decode("latin1")
    return None


# ---- look store layout ------------------------------------------------------
# Koma 1.0 and 1.1 share the look store: the 'RCP6' header (0x900), the 20 records (0x910), their FX bytes
# (0xa00..0xa13), the active id (0x8c0) and the list of looks on the ADJ. dial (0xa18: 21 bits, bit id - 1 with STANDARD
# as 21, then the check byte m0 ^ m1 ^ m2 ^ 0x5a). They differ in STANDARD and in two smaller places:
#   LOOKS_10: STANDARD is id 21, with an FX byte at 0xa14 and a record at 0xa1c..0xa27; the row 0x8ce is 0 ON, 1 OFF.
#   LOOKS_11: STANDARD is id 0 with IMG SET NORMAL and has no values (1.0's stay in place, unread); the row 0x8ce is
#             0 OFF, 1 ON; the looks saved with MY SETTINGS are at 0xa38..0xa3f.
# Nothing in the header says which one a block uses. The camera writes its package's release tag into the KSIO sub-header
# at every start, and that names it. tools/komaapp/src/lib/lookLayout.js holds the same rule for the app.

LOOKS_10, LOOKS_11 = "1.0", "1.1"
_LAYOUT_OF = {"1.0": LOOKS_10, "1.1": LOOKS_11}   # a release missing here is unknown: its looks are never written
STD_10 = 21
ADJ_DEFAULT_IDS = (0, 1, 2, 3, 4, 12, 18)  # as Koma 1.1 numbers looks (0 = STANDARD)
IMGSET_OFF, ACT_OFF, ADJ_ROW_OFF, MASK_OFF = 0x030, 0x8C0, 0x8CE, 0xA18
STD_10_BYTES = ((0xA14, 0xA18), (0xA1C, 0xA28))
MY_LOOKS_BYTES = (0xA38, 0xA40)


def look_layout(blk):
    """LOOKS_10, LOOKS_11, or None: no look store, or a release this one does not know (builds before 1.0 too)."""
    if bytes(blk[0x900:0x905]) != b"RCP6\x06" or blk[0x907] != 20:
        return None
    m = re.fullmatch(r"\d{3}K(\d+\.\d+)", (ksio_tag(blk) or "").rstrip("\0 "))
    return _LAYOUT_OF.get(m.group(1)) if m else None


def recipe_layout(blk):
    """What must be equal before look bytes may move from one block to another: the store's magic, version and record
    count (0x905, 0x906 and 0x908.. change while the camera runs) and the layout above, or the tag when the layout is
    unknown. None without a store."""
    if bytes(blk[0x900:0x903]) != b"RCP":
        return None
    return bytes(blk[0x900:0x905]) + bytes(blk[0x907:0x908]), look_layout(blk) or ksio_tag(blk)


def adj_choices(blk):
    """The set of look ids on the ADJ. dial, numbered as Koma 1.1 does (0 = STANDARD)."""
    m = blk[MASK_OFF:MASK_OFF + 4]
    if m[0] ^ m[1] ^ m[2] ^ 0x5A != m[3]:
        return set(ADJ_DEFAULT_IDS)
    bits = m[0] | m[1] << 8 | m[2] << 16
    return {k % STD_10 for k in range(1, STD_10 + 1) if bits >> (k - 1) & 1}


def convert_looks(target, source):
    """The source block with its looks in the target's layout, or an unchanged copy when both use the same one. Looks,
    their FX, the look in use and the ADJ. dial list carry over. STANDARD's own values mean something only in LOOKS_10,
    so the target keeps its bytes. The looks saved with MY SETTINGS exist only in LOOKS_11: going there they are cleared,
    because the settings they belong to come from the source."""
    out = bytearray(source)
    to, frm = look_layout(target), look_layout(source)
    if to is None or frm is None or to == frm:
        return out
    # The converted records use the destination layout, including on --include-excluded.
    out[KSIO_OFF:0x900] = target[KSIO_OFF:0x900]
    for lo, hi in STD_10_BYTES + (MY_LOOKS_BYTES,):
        out[lo:hi] = target[lo:hi]
    if to == LOOKS_11:
        if out[ACT_OFF] >= STD_10:
            out[ACT_OFF], out[IMGSET_OFF] = 0, 1
        lo, hi = MY_LOOKS_BYTES
        out[lo:hi] = bytes(hi - lo)
    on = out[ACT_OFF] % STD_10 in adj_choices(source)
    out[ADJ_ROW_OFF] = int(on if to == LOOKS_11 else not on)
    return out


def tag_problem(tgt, src):
    """(is_refusal, text) for the firmware tag rule, or None. Never a refusal: cameras can run the
    same Koma module on different firmware tags (Rev024M, 240K2), and the block layout is governed by the
    Koma settings version (0x8b4, checked separately) and the KSIO version, not the tag. Both KSIO and differing: a
    warning naming both tags (source first); the camera imports such a file with KSIO status 3. One KSIO: warn."""
    tt, ts = ksio_tag(tgt), ksio_tag(src)
    if tt is not None and ts is not None:
        if tt != ts:
            a, b = ts.rstrip("\0 "), tt.rstrip("\0 ")
            text = f"These cameras run different firmware tags ({a}, {b})."
            if koma_info(tgt) == koma_info(src):
                text += " Settings still copy; Koma version matches."
            return False, text
        return None
    if tt is not None or ts is not None:
        return False, "only one file has a KSIO header (" + ("target" if tt is not None else "source") + "), firmware tag not compared"
    return None


def load_block(path, m):
    b = Path(path).read_bytes()
    if len(b) != m.size:
        raise SystemExit(f"error: {path}: {len(b)} bytes, expected {m.size}")
    return bytearray(b)


def load_map(args):
    p = args.map or str(HERE / "settings-map.json")
    try:
        return Map(p)
    except FileNotFoundError:
        raise SystemExit(f"error: map not found: {p}")
    except (MapError, KeyError, ValueError) as e:
        raise SystemExit(f"error: bad map {p}: {e}")


# ---- dump -----------------------------------------------------------------

def render_text(blk, m):
    out = []
    comp, st = compute_checksum(blk, m), stored_checksum(blk, m)
    kv = koma_info(blk)
    out += ["[meta]",
            f"firmware = {m.firmware}",
            f"magic = {'ok' if bytes(blk[m.magic_off:m.magic_off + len(m.magic)]) == m.magic else 'BAD'}",
            f"checksum = {'ok' if comp == st else 'BAD'}   ; stored 0x{st:08x} computed 0x{comp:08x} ({m.cs_algo})",
            f"koma = {'absent' if kv is None else kv}",
            "; [meta] is informational and ignored by apply", ""]
    for page in m.pages:
        out.append(f"[{page}]")
        fs = [f for f in m.fields if f.page == page]
        w = max(len(f.name) for f in fs)
        for f in fs:
            v, c = f.render(blk)
            if f.name == "recipe_rcp_active" and blk[f.offset] == 0:
                v = {LOOKS_10: "OFF", None: "0x00"}.get(look_layout(blk), v)
            out.append(f"{f.name.ljust(w)} = {v}   ; {c}" if f.type != "bytes" else f"{f.name.ljust(w)} = {v}   ; {c}")
        out.append("")
    out.append("[raw]")
    out.append("; unmapped byte ranges, offsets relative to block base, end inclusive")
    for s, e in m.unmapped_ranges():
        for p in range(s, e, 16):
            q = min(p + 16, e)
            out.append(f"0x{p:03x}-0x{q - 1:03x} = {bytes(blk[p:q]).hex(' ')}")
    out.append("")
    return "\n".join(out)


def cmd_dump(args):
    m = load_map(args)
    blk = load_block(args.input, m)
    text = render_text(blk, m)
    if args.output:
        Path(args.output).write_text(text)
        print(f"wrote {args.output}")
    else:
        sys.stdout.write(text)
    return 0


# ---- apply ----------------------------------------------------------------

def parse_text(text, m):
    """Return (field_values {name:(lineno,text)}, raw_ranges [(lineno,start,bytes)], errors)."""
    fields, raws, errs = {}, [], []
    section = None
    for n, line in enumerate(text.splitlines(), 1):
        s = line.split(";", 1)[0].strip()
        if not s:
            continue
        if s.startswith("[") and s.endswith("]"):
            section = s[1:-1].strip()
            continue
        if "=" not in s:
            errs.append(f"line {n}: expected 'name = value': {line.strip()}")
            continue
        k, v = (x.strip() for x in s.split("=", 1))
        if section == "meta":
            continue
        if section == "raw":
            try:
                a, _, b = k.partition("-")
                lo = int(a, 0)
                data = bytes.fromhex(v.replace(",", " "))
                if b and int(b, 0) - lo + 1 != len(data):
                    raise ValueError("range length does not match data length")
                if lo < 0 or lo + len(data) > m.size:
                    raise ValueError("outside block")
                raws.append((n, lo, data))
            except ValueError as e:
                errs.append(f"line {n}: bad raw range: {e}")
            continue
        if k not in m.by_name:
            errs.append(f"line {n}: unknown field {k!r}")
            continue
        fields[k] = (n, v)
    return fields, raws, errs


def cmd_apply(args):
    m = load_map(args)
    text = Path(args.input).read_text()
    fields, raws, errs = parse_text(text, m)
    blk = load_block(args.base, m) if args.base else bytearray(b"\xff" * m.size)
    for _, lo, data in raws:
        blk[lo:lo + len(data)] = data
    # Resolve the old ambiguous label only after applying the store header and tag.
    for k in sorted(fields, key=lambda key: key == "recipe_rcp_active"):
        n, v = fields[k]
        f = m.by_name[k]
        try:
            if k == "recipe_rcp_active" and v.upper() == "STANDARD" and look_layout(blk) != LOOKS_11:
                comment = text.splitlines()[n - 1].partition(";")[2].strip()
                if re.fullmatch(r"0x8c0\s*=\s*0x15", comment, re.I):
                    v = "0x15"
                elif not re.fullmatch(r"0x8c0\s*=\s*0x00", comment, re.I):
                    raise ValueError("ambiguous STANDARD, use 0x15 for Koma 1.0 STANDARD or 0x00 for OFF")
            blk[f.offset:f.end] = f.parse(v)
        except ValueError as e:
            errs.append(f"line {n}: {k} = {v}: {e}")
    if not args.base and bytes(blk[m.magic_off:m.magic_off + len(m.magic)]) != m.magic:
        errs.append("no --base and the text has no [raw] magic bytes; result would lack MG1H")
    if errs:
        print(("warning" if args.force else "error") + ": problems in " + args.input, file=sys.stderr)
        for e in errs:
            print("  " + e, file=sys.stderr)
        if not args.force:
            print("refusing to write (use --force to override; offending values are skipped)", file=sys.stderr)
            return 2
    set_checksum(blk, m)
    Path(args.output).write_bytes(bytes(blk))
    print(f"wrote {args.output} ({len(blk)} B, checksum 0x{stored_checksum(blk, m):08x})")
    return 0


# ---- diff -----------------------------------------------------------------

def diff_blocks(a, b, m):
    rows = []
    for f in m.fields:
        if f.raw(a) != f.raw(b):
            rows.append((f, f.render(a)[0], f.render(b)[0]))
    ranges = m.unmapped_ranges(a, b)
    return rows, ranges


def cmd_diff(args):
    m = load_map(args)
    a, b = load_block(args.a, m), load_block(args.b, m)
    rows, ranges = diff_blocks(a, b, m)
    cs = bytes(a[m.cs_off:m.cs_off + 2]) != bytes(b[m.cs_off:m.cs_off + 2])
    if not rows and not ranges and not cs:
        print("identical")
        return 0
    if rows:
        print(f"{'field':<20} {'page':<10} {'A':<18} {'B':<18} offset")
        for f, va, vb in rows:
            print(f"{f.name:<20} {f.page:<10} {va:<18} {vb:<18} 0x{f.offset:03x}")
    if ranges:
        print("unmapped bytes differing:")
        for s, e in ranges:
            print(f"  0x{s:03x}-0x{e - 1:03x} ({e - s} B)  A={bytes(a[s:min(e, s + 8)]).hex(' ')}"
                  f"{'...' if e - s > 8 else ''}  B={bytes(b[s:min(e, s + 8)]).hex(' ')}{'...' if e - s > 8 else ''}")
    if cs:
        print(f"checksum differs: A=0x{stored_checksum(a, m):08x} B=0x{stored_checksum(b, m):08x}")
    return 1


# ---- merge ----------------------------------------------------------------

def cmd_merge(args):
    m = load_map(args)
    t, s = load_block(args.target, m), load_block(args.source, m)
    problems = []
    for nm, blk in (("target", t), ("source", s)):
        if bytes(blk[m.magic_off:m.magic_off + len(m.magic)]) != m.magic:
            problems.append(f"{nm} magic is not {m.magic.decode('latin1')}")
    lt, ls = look_layout(t), look_layout(s)
    if lt and ls and lt != ls:
        s = convert_looks(t, s)
        print("kept target KSIO header for the converted layout", file=sys.stderr)
        print(f"note: looks converted from the Koma {ls} format to the Koma {lt} format", file=sys.stderr)
    elif recipe_layout(t) != recipe_layout(s):
        print("error: these files store looks in different formats; the looks cannot be copied", file=sys.stderr)
        return 2
    kt, ks = koma_info(t), koma_info(s)
    if kt != ks:
        problems.append(f"Koma versions differ (target {kt}, source {ks})")
    tp = tag_problem(t, s)          # a warning only: a differing tag never needs --force (the Koma version above does)
    if tp:
        print("warning: " + tp[1], file=sys.stderr)
    if problems:
        for p in problems:
            print(("warning: " if args.force else "error: ") + p, file=sys.stderr)
        if not args.force:
            print("refusing (use --force)", file=sys.stderr)
            return 2
    skip = [False] * m.size
    for i in range(m.magic_off, m.magic_off + len(m.magic)):
        skip[i] = True
    for i in range(m.cs_off, m.cs_off + m.cs_size):
        skip[i] = True
    if not args.include_excluded:
        for off, sz, _ in m.exclude:
            for i in range(off, min(off + sz, m.size)):
                skip[i] = True
    out = bytearray(t)
    copied = 0
    for i in range(m.size):
        if not skip[i] and out[i] != s[i]:
            out[i] = s[i]
            copied += 1
    set_checksum(out, m)
    Path(args.output).write_bytes(bytes(out))
    print(f"wrote {args.output}: {copied} byte(s) changed from target")
    print("skipped: magic, checksum (recomputed)")
    if args.include_excluded:
        print("skipped: (exclusions disabled by --include-excluded)")
    for off, sz, why in ([] if args.include_excluded else m.exclude):
        differs = t[off:off + sz] != s[off:off + sz]
        print(f"skipped: 0x{off:03x} +{sz} {why}{'' if differs else ' (already equal)'}")
    return 0


# ---- check / info ---------------------------------------------------------

def cmd_check(args):
    m = load_map(args)
    b = Path(args.input).read_bytes()
    size_ok = len(b) == m.size
    print(f"size: {len(b)} {'ok' if size_ok else 'BAD (expected ' + str(m.size) + ')'}")
    if not size_ok:
        return 1
    blk = bytearray(b)
    mg = bytes(blk[m.magic_off:m.magic_off + len(m.magic)])
    mok = mg == m.magic
    print(f"magic: {mg.hex()} {'ok' if mok else 'BAD'}")
    comp, st = compute_checksum(blk, m), stored_checksum(blk, m)
    cok = comp == st
    print(f"checksum: stored 0x{st:08x} computed 0x{comp:08x} {'ok' if cok else 'BAD'}")
    kv = koma_info(blk)
    print(f"koma: {'absent' if kv is None else 'version ' + str(kv)}")
    return 0 if (mok and cok) else 1


def cmd_info(args):
    m = load_map(args)
    cov = m.covered()
    n = sum(cov)
    print(f"firmware {m.firmware}, block base 0x{m.base:x}, {m.size} B")
    print(f"checksum {m.cs_algo} range {m.cs_range} at 0x{m.cs_off:x} size {m.cs_size} {m.cs_endian}")
    print(f"fields: {len(m.fields)} on {len(m.pages)} page(s)")
    for p in m.pages:
        print(f"  {p}: {sum(1 for f in m.fields if f.page == p)}")
    by_type = {}
    for f in m.fields:
        by_type[f.type] = by_type.get(f.type, 0) + 1
    print("types: " + ", ".join(f"{k}={v}" for k, v in sorted(by_type.items())))
    conf = {}
    for f in m.fields:
        conf[f.confidence or "?"] = conf.get(f.confidence or "?", 0) + 1
    print("confidence: " + ", ".join(f"{k}={v}" for k, v in sorted(conf.items())))
    print(f"mapped bytes (incl. checksum): {n}/{m.size} ({100 * n / m.size:.1f}%)")
    print(f"unmapped ranges: {len(m.unmapped_ranges())}")
    print(f"exclude_on_merge: {len(m.exclude)} range(s)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--map", help="settings map JSON (default: settings-map.json next to this script)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, **kw):
        p = sub.add_parser(name, **kw)
        p.set_defaults(fn=fn)
        # allow the global options after the subcommand too
        p.add_argument("--map", dest="map", default=argparse.SUPPRESS)
        return p

    p = add("dump", cmd_dump, help="binary -> text")
    p.add_argument("input")
    p.add_argument("-o", "--output")
    p = add("apply", cmd_apply, help="text -> binary")
    p.add_argument("input")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--base")
    p.add_argument("--force", action="store_true")
    p = add("diff", cmd_diff, help="compare two blocks")
    p.add_argument("a")
    p.add_argument("b")
    p = add("merge", cmd_merge, help="copy source settings onto target dump")
    p.add_argument("--target", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--include-excluded", action="store_true",
                   help="copy excluded fields too (layout conversion always keeps the target KSIO header)")
    p.add_argument("--force", action="store_true")
    p = add("check", cmd_check, help="validate a block")
    p.add_argument("input")
    add("info", cmd_info, help="map coverage stats")

    a = ap.parse_args(argv)
    for k in ("map",):
        if not hasattr(a, k):
            setattr(a, k, None)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
