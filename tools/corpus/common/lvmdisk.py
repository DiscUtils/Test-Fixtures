#!/usr/bin/env python3
"""LVM2 on raw disks, read by our own code: labels, PV headers, metadata areas, the text metadata, and the on-disk structures of the
device-mapper targets lvm2 uses (dm-raid and its bitmap, thin, cache, writecache, integrity, the mirror log, the snapshot store,
VDO). tally_lvm.py takes its facts from here and corpus-lvm's lvmedit.py finds the structures it edits with it. No device-mapper and
no lvm2 tool is used, so its answers stand beside the driver's.

    disks = [Disk(p) for p in paths]
    s = Stack(disks)          s.pvs, s.vgs ({name: Vg}); Vg.lvs ({name: Lv}); s.dev(vg, lv) -> Dev (.size, .read(offset, length))

A Dev is the content of an LV as the metadata on the disks describes it: `Unsupported` where that needs a replay this file does not
do (a dirty VDO volume, a reshape under way) or the text names something unknown.

Layouts are those of lvm2 2.03.44 (lib/format_text/layout.h, lib/label/label.c, libdm/libdm-config.c), linux v7.3
(drivers/md) and, for the target metadata, the traces in catalog/lvm/traces. Python 3.9+, standard library only.
"""
import re
import struct
import zlib
from pathlib import Path

SECTOR = 512
NAMECHARS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ!#"
FMTT_MAGIC = b"\x20\x4c\x56\x4d\x32\x20\x78\x5b\x35\x41\x25\x72\x30\x4e\x2a\x3e"
MAX64 = (1 << 64) - 1
_NAMES = {}


def disk_name(case):
    """The name that a case's own volume or group has on the disks: its ID in lower case without `LVM-`, or what catalog/lvm/disk-names.tsv says:
    the images were built before the catalog's IDs were made consecutive, and keep the names of that time."""
    if not _NAMES:
        p = Path(__file__).resolve().parents[3] / "catalog" / "lvm" / "disk-names.tsv"
        _NAMES.update({"": ""}, **dict(x.split("\t")[:2] for x in p.read_text(encoding="utf-8").splitlines()[1:]) if p.is_file() else {})
    return _NAMES.get(case) or case.split("-", 1)[1].lower()


def ignored(flags):
    """RAW_LOCN_IGNORED of a raw_locn's flags; a big-endian host stored them unswapped, and lvm2 swaps what is above 0xFF
    (format-text.c _xlate_mdah)."""
    return bool((int.from_bytes(flags.to_bytes(4, "big"), "little") if flags > 0xFF else flags) & 1)


class Unsupported(Exception):
    """The content cannot be worked out here (the reason is the message)."""


class Bad(Exception):
    """The bytes are not what the format allows."""


# ---- checksums -------------------------------------------------------------------------------------------------------------------

def lvm_crc(data):
    """lvm2's calc_crc(INITIAL_CRC, data): the reflected CRC-32 started with 0xf597a6cf, no final inversion."""
    return zlib.crc32(data, 0xF597A6CF ^ 0xFFFFFFFF) ^ 0xFFFFFFFF


def _table():
    t = []
    for n in range(256):
        for _ in range(8):
            n = (n >> 1) ^ (0x82F63B78 if n & 1 else 0)
        t.append(n)
    return t


_CRC32C = _table()


def crc32c(data, crc=0xFFFFFFFF):
    """The kernel's crc32c(crc, data): no final inversion."""
    t = _CRC32C
    for b in data:
        crc = t[(crc ^ b) & 0xFF] ^ (crc >> 8)
    return crc


def vdo_crc(data):
    return zlib.crc32(data, 0xFFFFFFFF)


XOR = {"thin_super": 160774, "cache_super": 9031977, "btree": 121107, "array": 595846735, "index": 160478, "bitmap": 240779}


def block_csum(block, kind):
    """dm_bm_checksum of a 4096-byte metadata block."""
    return crc32c(block[4:4096]) ^ XOR[kind]


# ---- disks and devices -----------------------------------------------------------------------------------------------------------

class Dev:
    """Something with a size and bytes."""
    size = 0

    def read(self, off, n):
        raise NotImplementedError


class Disk(Dev):
    def __init__(self, path):
        self.path = Path(path)
        self.f = open(path, "rb", buffering=0)   # a buffer would give the bytes from before a write of lvmedit.py
        self.size = self.f.seek(0, 2)

    def read(self, off, n):
        if off < 0 or off >= self.size:
            return b""
        self.f.seek(off)
        return self.f.read(n)


class Slice(Dev):
    def __init__(self, dev, start, size):
        self.dev, self.start, self.size = dev, start, size

    def read(self, off, n):
        n = min(n, self.size - off)
        b = self.dev.read(self.start + off, n) if n > 0 else b""
        if len(b) < n:
            raise Unsupported("an area lies past the end of its device")
        return b


class Shifted(Dev):
    """A VDO data device whose stored block numbers count from a point before its start (the geometry block's bio_offset): the geometry block stays."""
    def __init__(self, dev, by):
        self.dev, self.by, self.size = dev, by, dev.size

    def read(self, off, n):
        return self.dev.read(off - self.by if off >= self.by else off, n)


class Zero(Dev):
    def __init__(self, size):
        self.size = size

    def read(self, off, n):
        return bytes(max(0, min(n, self.size - off)))


class Broken(Dev):
    """An area with no content here: a missing PV, an error segment, an unknown segment type."""
    def __init__(self, size, why):
        self.size, self.why = size, why

    def read(self, off, n):
        raise Unsupported(self.why)


def broken(dev):
    """Whether a part of dev has no content here."""
    return isinstance(dev, Broken) or any(broken(d) for _, d in getattr(dev, "parts", ())) or isinstance(getattr(dev, "dev", None), Dev) and broken(dev.dev)


class Concat(Dev):
    def __init__(self, parts):
        self.parts, self.size = [], 0
        for p in parts:
            self.parts.append((self.size, p))
            self.size += p.size

    def read(self, off, n):
        out = []
        for start, p in self.parts:
            if n > 0 and start <= off < start + p.size:
                k = min(n, start + p.size - off)
                out.append(p.read(off - start, k))
                off += k
                n -= k
        return b"".join(out)


class Mapped(Dev):
    """A device read in blocks: block(i) gives (device, offset) or None for zeros."""
    def __init__(self, size, block_size, block):
        self.size, self.bs, self.block = size, block_size, block

    def read(self, off, n):
        out, n = [], min(n, self.size - off)
        while n > 0:
            i, o = divmod(off, self.bs)
            k = min(n, self.bs - o)
            at = self.block(i)
            out.append(bytes(k) if at is None else at[0].read(at[1] + o, k))
            off, n = off + k, n - k
        return b"".join(out)


# ---- the text metadata -----------------------------------------------------------------------------------------------------------

class Node:
    """A key: `value` (str, int, float or a list of them; `kind` str, int, float or array) or, for a section, `children`. start and
    end are the byte range of the value (of the whole `key = value` with kstart)."""
    __slots__ = ("key", "value", "kind", "children", "kstart", "start", "end", "quoted")

    def __init__(self, key, kstart):
        self.key, self.kstart, self.value, self.kind, self.children = key, kstart, None, None, None
        self.start = self.end = kstart
        self.quoted = False

    def get(self, *path):
        """The first node under a key path, or None."""
        n = self
        for k in path:
            n = next((c for c in n.children or [] if c.key == k), None)
            if n is None:
                return None
        return n

    def val(self, key, default=None):
        n = self.get(key)
        return default if n is None or n.children is not None else n.value

    def first(self, key, default=None):
        """As val; of a list its first value, as lvm2's getters of one value take it (libdm-config.c)."""
        v = self.val(key, default)
        return (v[0] if v else default) if isinstance(v, list) else v

    def sections(self):
        return [c for c in self.children or [] if c.children is not None]


_SPACE = b" \t\n\v\f\r"
_BARE_END = set(b" \t\n\v\f\r\0#{}[]=,\"'")


_VDO_BOOLS = ("use_compression", "use_deduplication", "use_metadata_hints", "use_sparse_index", "use_kernel_format")
_SEGMENT_TYPES = frozenset("striped zero error free snapshot mirror raid1 raid4 raid5 raid5_la raid5_ra raid5_ls raid5_rs raid6 raid6_zr raid6_nr raid6_nc raid10 raid0 raid0_meta raid4_n raid5_n raid6_n_6 raid6_ls_6 raid6_rs_6 raid6_la_6 raid6_ra_6 thin thin-pool cache cache-pool writecache integrity vdo vdo-pool".split())


class Text:
    """The parsed text: root (a Node), and what the tokens looked like: comments, tabs, crlf, single_quoted, bare, octal, hex,
    negative (counts), bad (the error a reader stops at, or None)."""

    def __init__(self, data, skip=()):
        self.data, self.skip = data, skip      # skip: as Stack
        self.p = 0
        self.count = dict.fromkeys(("comments", "tabs", "crlf", "single_quoted", "bare", "octal", "hex", "negative", "float", "blank_lines", "plus", "trailing_comma", "array_comment", "no_space", "missing_comma", "backslash", "scalar_list", "uuid_dashes", "format_caps", "discards_caps", "segment_type_unknown", "vdo_bool_other", "raids_no_rmeta"), 0)
        self.depth = 0
        self.max_depth = 0
        self.root = Node("", 0)
        self.root.children = []
        self.duplicates = 0
        self.bad = None
        self.count["crlf"] = data.count(b"\r\n")
        self.count["blank_lines"] = data.count(b"\n\n")
        try:
            while self.peek() is not None:
                self.section(self.root)
        except Bad as e:
            self.bad = str(e)

    def peek(self):
        d, n = self.data, len(self.data)
        while self.p < n:
            c = d[self.p]
            if c == 0:
                return None
            if c == 35:   # '#': to the end of the line
                self.count["comments"] += 1
                e = d.find(b"\n", self.p)
                self.p = n if e < 0 else e
            elif c in _SPACE:
                self.count["tabs"] += c == 9
                self.p += 1
            else:
                return c
        return None

    def string(self):
        d, q = self.data, self.data[self.p]
        s = self.p + 1
        i = s
        while i < len(d) and d[i] != q:
            if d[i] == 92 and q == 34:
                i += 1
            i += 1
        if i >= len(d) and "TEXT-004" not in self.skip:
            raise Bad(f"unterminated string at byte {s}")
        self.p = i + 1
        raw = d[s:i]
        if q == 34 and b"\\" in raw:
            self.count["backslash"] += 1
            raw = re.sub(rb"\\([\"\\])", rb"\1", raw)
        return raw.decode("utf-8", "surrogateescape")

    def section(self, parent):
        d = self.data
        c = self.peek()
        node = Node(None, self.p)
        if c in (34, 39):
            node.key, node.quoted = self.string(), True
        else:
            s = self.p
            while self.p < len(d) and d[self.p] not in _SPACE and d[self.p] not in b"#={}\0":
                self.p += 1
            node.key = d[s:self.p].decode("utf-8", "surrogateescape")
        if not node.key:
            raise Bad(f"no key at byte {node.kstart}")
        self.duplicates += any(x.key == node.key for x in parent.children) if len(parent.children) < 4096 else 0
        c = self.peek()
        if c == 123:
            self.p += 1
            node.children = []
            self.depth += 1
            self.max_depth = max(self.max_depth, self.depth)
            if self.depth > 128 and "TEXT-001" not in self.skip:
                raise Bad(f"{node.key} is a section in more than 127 others")
            while True:
                c = self.peek()
                if c is None and "TEXT-004" in self.skip:
                    break
                if c is None:
                    raise Bad(f"section {node.key} does not end")
                if c == 125:
                    self.p += 1
                    break
                self.section(node)
            self.depth -= 1
        elif c == 61:
            self.count["no_space"] += d[self.p - 1] not in _SPACE and d[self.p + 1:self.p + 2] not in (b"", b" ", b"\t", b"\n", b"\r")
            self.p += 1
            self.value(node)
            many = node.value if node.kind == "array" else [node.value]
            k, v = node.key, node.value
            self.count["scalar_list"] += k in ("status", "flags") and node.kind != "array"
            self.count["uuid_dashes"] += k == "id" and isinstance(v, str) and not re.fullmatch(r"[0-9A-Za-z]{6}(-[0-9A-Za-z]{4}){5}-[0-9A-Za-z]{6}", v)
            self.count["format_caps"] += k == "format" and isinstance(v, str) and v != v.lower()
            self.count["discards_caps"] += k == "discards" and isinstance(v, str) and v != v.lower()
            self.count["segment_type_unknown"] += k == "type" and isinstance(v, str) and v not in _SEGMENT_TYPES
            self.count["vdo_bool_other"] += k in _VDO_BOOLS and isinstance(v, int) and v not in (0, 1)
            if k == "raids" and node.kind == "array":
                prev = False
                for x in v:
                    if isinstance(x, str) and "_rmeta_" in x:
                        prev = True
                    else:
                        self.count["raids_no_rmeta"] += not prev
                        prev = False
            if node.key != "creation_time" and any(isinstance(v, int) and not -1 << 63 <= v < 1 << 63 for v in many):
                if "TEXT-005" not in self.skip:
                    raise Bad(f"{node.key} is no 64-bit number")      # lvm2:libdm/libdm-config.c:762 _type
                if "wrap" in self.skip:
                    many = [(v + (1 << 63)) % (1 << 64) - (1 << 63) if isinstance(v, int) else v for v in many]
                    node.value = many if node.kind == "array" else many[0]
        else:
            raise Bad(f"no value for {node.key} at byte {self.p}")
        node.end = self.p
        parent.children.append(node)

    def value(self, node):
        c = self.peek()
        node.start = self.p
        if c == 91:
            self.p += 1
            node.kind, node.value = "array", []
            comments, comma = self.count["comments"], False
            while True:
                c = self.peek()
                if c == 61 and node.value and "TEXT-017" in self.skip:      # the word before belongs to the next key
                    node.value.pop()
                    self.p = last
                    return
                if c is None:
                    raise Bad(f"array {node.key} does not end")
                if c == 93:
                    self.p += 1
                    self.count["trailing_comma"] += comma
                    self.count["array_comment"] += self.count["comments"] > comments
                    return
                if c == 44:
                    self.p += 1
                    comma = True
                    continue
                self.count["missing_comma"] += bool(node.value) and not comma
                comma = False
                last = self.p
                node.value.append(self.scalar()[1])
        node.kind, node.value = self.scalar()

    def scalar(self):
        d, c = self.data, self.peek()
        if c is None:
            raise Bad("no value")
        if c in (34, 39):
            self.count["single_quoted"] += c == 39
            return "str", self.string()
        s = self.p
        while self.p < len(d) and d[self.p] not in _BARE_END:
            self.p += 1
        t = d[s:self.p].decode("utf-8", "surrogateescape")
        if not t and "TEXT-003" in self.skip:
            return None, None
        if not t:
            raise Bad(f"no value at byte {s}")
        if re.fullmatch(r"[+-]?(0[xX][0-9a-fA-F]+|[0-9]+)", t):
            self.count["negative"] += t[0] == "-"
            self.count["plus"] += t[0] == "+"
            body = t.lstrip("+-")
            sign = -1 if t[0] == "-" else 1
            if body[:2] in ("0x", "0X"):
                self.count["hex"] += 1
                return "int", sign * int(body, 16)
            if len(body) > 1 and body[0] == "0" and re.fullmatch("[0-7]+", body):
                self.count["octal"] += 1
                return "int", sign * int(body, 8)
            return "int", sign * int(body)
        if re.fullmatch(r"[+-]?[0-9]*\.[0-9]*", t):
            self.count["float"] += 1
            return "float", float(t) if t.strip("+-.") else 0.0
        if t[0] in "+-0123456789.":
            if "TEXT-005" not in self.skip:
                raise Bad(f"{t} is no number")      # lvm2:libdm/libdm-config.c:762 _type
            return "int", int((re.match(r"[+-]?[0-9]+", t) or "0")[0])
        self.count["bare"] += 1
        return "str", t


# ---- the physical volume ---------------------------------------------------------------------------------------------------------

def uuid_text(raw):
    s = raw.decode("ascii", "replace")
    return "-".join((s[0:6], s[6:10], s[10:14], s[14:18], s[18:22], s[22:26], s[26:32]))


class Mda:
    """One metadata area: its header at `offset` (a disk_locn of the pv_header) and the texts its slots name."""

    def __init__(self, disk, offset, size, skip=()):
        self.disk, self.offset, self.locn_size = disk, offset, size
        h = disk.read(offset, SECTOR)
        self.raw = h
        self.short = len(h) < SECTOR
        if self.short:
            h = h.ljust(SECTOR, b"\0")
        self.checksum, self.magic, self.version, self.start, self.size = struct.unpack_from("<I16sIQQ", h, 0)
        self.checksum_ok = lvm_crc(h[4:SECTOR]) == self.checksum
        self.magic_ok = self.magic == FMTT_MAGIC
        self.slots = []   # up to the terminator, as the reader takes them; slot 1 is kept also behind an empty slot 0
        for i in range((SECTOR - 40) // 24):
            o, s, c, f = struct.unpack_from("<QQII", h, 40 + 24 * i)
            self.slots.append({"n": i, "offset": o, "size": s, "checksum": c, "flags": f, "at": offset + 40 + 24 * i})
        self.count = next((i for i, x in enumerate(self.slots) if x["offset"] == 0), len(self.slots))
        end = 40 + 24 * min(self.count + 1, len(self.slots))
        self.tail_zero = not any(h[end:SECTOR])
        self.skip = skip
        self.valid = all(good or rule in skip for rule, good in (("MDA-003", self.checksum_ok), ("MDA-004", self.magic_ok), ("MDA-005", self.version == 1),
                                                                 ("MDA-002", self.start == offset), ("MDA-001", self.size >= SECTOR), ("MDA-008", self.count < len(self.slots))))

    def text(self, slot):
        """The bytes slot `slot` names, unwrapped; None without a location or one outside the area."""
        s = self.slots[1 if slot == 0 and not self.slots[0]["offset"] and "MDA-036" in self.skip else slot]
        o, n = s["offset"], s["size"]
        if n == 1 and o and "MDA-035" in self.skip:     # a reader that goes by the text's end
            return self.disk.read(self.offset + o, self.size - o).split(b"\0")[0] + b"\0"
        if "MDA-020" in self.skip and self.locn_size != self.size:      # a reader that goes by the area's size in the label
            return self.disk.read(self.offset + o, n)
        if "MDA-013" in self.skip:      # a reader that keeps the low 32 bits
            n &= 0xFFFFFFFF
        if not o or not n or o >= self.size and "MDA-011" not in self.skip or n > self.size - SECTOR and "MDA-012" not in self.skip or n > 1 << 24:
            return None
        if o >= self.size:
            return self.disk.read(self.offset + o, n)
        first = min(n, self.size - o)
        data = self.disk.read(self.offset + o, first)
        if n > first:
            data += self.disk.read(self.offset + SECTOR, n - first)
        return data

    def wrapped(self, slot):
        s = self.slots[slot]
        return max(0, s["offset"] + s["size"] - self.size) if s["offset"] else 0


class Pv:
    """What a disk's label sector says, or a disk without a label (label None)."""

    def __init__(self, disk, number, skip=()):
        self.disk, self.number = disk, number
        self.label = None
        self.labels = []
        self.mdas, self.data_areas, self.bootloader = [], [], []
        head, unnamed = disk.read(0, 4 * SECTOR), []
        for n in range(len(head) // SECTOR):
            b = head[n * SECTOR:(n + 1) * SECTOR]
            xl, crc, off = struct.unpack_from("<QII", b, 8)
            if b[:8] != b"LABELONE":
                if b[24:32] == b"LVM2 001" and "LABEL-005" not in skip:      # lvm2 takes it all the same, without a look at the other fields (lib/label/label.c _find_lvm_header)
                    unnamed.append({"at": n, "sector_xl": n, "crc": crc, "crc_ok": True, "offset_xl": off, "type": "LVM2 001", "raw": b})
                continue
            self.labels.append({"at": n, "sector_xl": xl, "crc": crc, "crc_ok": lvm_crc(b[20:SECTOR]) == crc, "offset_xl": off,
                                "type": b[24:32].decode("latin-1"), "raw": b})
        good = [x for x in sorted(self.labels + unnamed, key=lambda x: x["at"]) if (x["type"] == "LVM2 001" or "LABEL-007" in skip) and (x["crc_ok"] or "LABEL-003" in skip) and (x["sector_xl"] == x["at"] or "LABEL-002" in skip)]
        if not good:
            return
        self.label = good[0]
        b, p = self.label["raw"], 32 if "LABEL-009" in skip else self.label["offset_xl"]      # skipped: a reader that takes the usual place
        end = SECTOR
        if {"LABEL-008", "PVHDR-006"} & set(skip):      # a reader that walks the header on past its sector
            b = disk.read(self.label["at"] * SECTOR, 4 * SECTOR)
            end = len(b)
        if p + 40 > end:
            return
        self.uuid = uuid_text(b[p:p + 32])
        self.device_size = struct.unpack_from("<Q", b, p + 32)[0]
        self.pvh_at = self.label["at"] * SECTOR + p
        self.lists_ok = True
        q = p + 40
        for name in ("data_areas", "mda_locns"):
            out = []
            while True:
                if q + 16 > end:
                    self.lists_ok = False
                    break
                o, s = struct.unpack_from("<QQ", b, q)
                q += 16
                if not o:
                    setattr(self, name + "_end_size", s)
                    break
                out.append((o, s))
            setattr(self, name, out)
        self.ext_at, self.ext_version, self.ext_flags = self.label["at"] * SECTOR + q, 0, 0
        if self.lists_ok and q + 8 <= end:
            self.ext_version, self.ext_flags = struct.unpack_from("<II", b, q)
            q += 8
            while self.ext_version and q + 16 <= end:
                o, s = struct.unpack_from("<QQ", b, q)
                q += 16
                if not o:
                    break
                self.bootloader.append((o, s))
            else:
                self.bootloader_open = bool(self.ext_version)
        self.tail_zero = not any(b[min(q, SECTOR):])
        if not self.lists_ok and "PVHDR-007" not in skip:      # lvm2 gives the disk up (lib/format_text/text_label.c "overflow label")
            self.mda_locns = []
        self.mdas = [Mda(disk, o, s, skip) for o, s in self.mda_locns]


# ---- volume groups ---------------------------------------------------------------------------------------------------------------

def shown_extents(s):
    """The extents of a segment that its device shows: those of a raid leave out the reshape space, which extent_count counts
    (lvm2:lib/activate/dev_manager.c:419 _seg_len)."""
    t, n = seg_type(s)[0], s.val("extent_count", 0)
    if t in RAID_TYPES and s.val("reshape_count"):
        n -= s.val("reshape_count") * (s.val("device_count", 0) - {4: 1, 5: 1, 6: 2}.get(RAID_TYPES[t][0], 0))
    return n


class Lv:
    def __init__(self, vg, node):
        self.vg, self.node, self.name = vg, node, node.key
        self.segments = sorted((c for c in node.sections() if re.fullmatch(r"segment\d+", c.key)),
                               key=lambda s: s.val("start_extent", 0) if isinstance(s.val("start_extent", 0), int) else 0)

    @property
    def extents(self):
        return sum(s.val("extent_count", 0) for s in self.segments)

    @property
    def device_extents(self):
        """The extents its device shows."""
        return sum(shown_extents(s) for s in self.segments)

    @property
    def status(self):
        v = self.node.val("status")
        return v if isinstance(v, list) else [v] if isinstance(v, str) else []

    @property
    def flags(self):
        v = self.node.val("flags")
        return v if isinstance(v, list) else [v] if isinstance(v, str) else []


def seg_type(seg):
    """The segment's type without the +FLAG suffixes, and the suffixes."""
    t = seg.val("type")
    if not isinstance(t, str):
        return None, []
    base, *flags = t.split("+")
    return base, flags


AREA_KEYS = {"stripes": 1, "mirrors": 1, "raids": 2, "raid0_lvs": 2}


def areas(seg):
    """[(name, start extent)] of a segment's areas: PVs or LVs; for raid the images; and the raid's meta LVs."""
    for key in ("stripes", "mirrors"):
        v = seg.val(key)
        if isinstance(v, list):
            return [(v[i], v[i + 1]) for i in range(0, len(v) - 1, 2)], []
    v = seg.val("raids")
    if isinstance(v, list):
        n = seg.val("device_count", seg.val("stripe_count", 0)) * 2
        if n and all(isinstance(x, str) for x in v) and n <= len(v):
            v = v[:n]
            return [(x, 0) for x in v[1::2]], v[0::2]
        return [(x, 0) for x in v if isinstance(x, str)], []
    v = seg.val("raid0_lvs")
    if isinstance(v, list):
        return [(x, 0) for x in v if isinstance(x, str)], []
    return [], []


REF_KEYS = ("mirror_log", "metadata", "pool", "thin_pool", "external_origin", "origin", "cow_store", "merging_store", "cache_pool",
            "data", "writecache", "meta_dev", "vdo_pool", "merge")
OWNED = ("mirror_log", "metadata", "pool", "data", "meta_dev", "writecache")   # references to an LV's own hidden parts


class Vg:
    def __init__(self, name, node, text, source):
        self.name, self.node, self.text, self.source = name, node, text, source
        self.seqno = node.val("seqno")
        self.extent = (node.val("extent_size") or 0) * SECTOR
        pvs, lvs = node.get("physical_volumes"), node.get("logical_volumes")
        self.pvs = {c.key: c for c in (pvs.sections() if pvs else [])}
        self.lvs = {c.key: Lv(self, c) for c in (lvs.sections() if lvs else [])}
        self.parents = {}   # {sub-LV: [(LV, segment, role)]}
        for lv in self.lvs.values():
            for s in lv.segments:
                images, metas = areas(s)
                for n, (a, _) in enumerate(images):
                    self.parents.setdefault(a, []).append((lv, s, "area"))
                for a in metas:
                    self.parents.setdefault(a, []).append((lv, s, "rmeta"))
                for k in REF_KEYS:
                    v = s.val(k)
                    if isinstance(v, str):
                        self.parents.setdefault(v, []).append((lv, s, k))


class Stack:
    """Everything on a set of disks. vgs: {name: Vg} from each VG's text with the highest seqno in the committed slots
    of the areas that are not ignored. A text with a fault (lvmtext.py) counts only where its group has no other. skip: the rules (`MDA-003` of
    LVM-INV-MDA-003) that this reader does not check. It shows what stands on the disks; lvmcheck.py's Checked also refuses what the driver refuses."""
    STRICT = False      # whether a group whose every text has a fault is left out

    def __init__(self, disks, skip=()):
        self.skip = skip
        self.disks = disks
        self.pvs = [Pv(d, i, skip) for i, d in enumerate(disks)]
        self.by_uuid = {}
        for p in self.pvs:
            if p.label and hasattr(p, "uuid"):
                self.by_uuid.setdefault(p.uuid, p)
        self.faults = {}    # {group: why a text of it can't be used}
        self.texts = []     # every slot 0 and slot 1 text of every metadata area
        best, poor = {}, {}
        for p in self.pvs:
            first = None        # the id of the group in the disk's first area
            for i, m in enumerate(p.mdas):
                if not m.magic_ok and "MDA-004" not in skip:
                    continue
                for slot in (0, 1):
                    raw = m.text(slot)
                    if raw is None:
                        continue
                    t = Text(raw, skip)
                    vgnode = next((c for c in t.root.children if c.children is not None and ("TEXT-016" not in skip or c.get("physical_volumes"))), None)
                    e = {"pv": p, "mda": i, "slot": slot, "raw": raw, "text": t, "vg": vgnode,
                         "crc_ok": lvm_crc(raw) == m.slots[slot]["checksum"], "ignored": ignored(m.slots[0]["flags"])}
                    self.texts.append(e)
                    if slot == 0 and vgnode is not None and "MDA-034" in skip:      # a reader that stays with that group
                        first = first or vgnode.val("id")
                        if vgnode.val("id") != first:
                            continue
                    if slot == 0 and (e["crc_ok"] or "MDA-014" in skip) and m.valid and vgnode is not None and not t.bad:
                        of = best if self.usable(e) else poor
                        have = of.get(vgnode.key)
                        # an ignored area's text counts only where no other area has one
                        if have is None or (not e["ignored"], self.age(e)) > (not have["ignored"], self.age(have)):
                            of[vgnode.key] = e
        self.vgs = {n: Vg(n, e["vg"], e["text"], e) for n, e in {**({} if self.STRICT else poor), **best}.items()}
        if "VG-019" in skip:        # a reader that knows a group by its id: the text with the highest seqno
            for n in sorted(self.vgs, key=lambda n: self.vgs[n].seqno or 0):
                if any(m != n and v.node.val("id") == self.vgs[n].node.val("id") for m, v in self.vgs.items()):
                    del self.vgs[n]
        if "PV-023" in skip:        # of two sections with one name lvm2 goes by the last
            for v in self.vgs.values():
                for c in reversed(v.pvs and v.node.get("physical_volumes").sections()):
                    v.pvs[c.key] = c
        if "PVHDR-003" in skip:     # the last of the disks with one id
            for p in self.pvs:
                if p.label and hasattr(p, "uuid"):
                    self.by_uuid[p.uuid] = p
        self._devs = {}

    def STORE(self, cow, s):
        return SnapStore(cow)

    def usable(self, e):
        """lvm2 takes no text with a fault that it finds on reading it, and looks for another area's."""
        import lvmtext      # which needs this module
        if "MDA-037" not in self.skip and (not re.fullmatch(r"[A-Za-z0-9._+][A-Za-z0-9._+-]{0,126}", e["vg"].key) or e["vg"].key in (".", "..")):
            self.faults.setdefault(e["vg"].key, "MDA-037: the name of the group")
            return False
        found = [(r, why) for r, why in lvmtext.faults(e["vg"], e["text"].root) if r not in lvmtext.GROUP and r not in lvmtext.LATE and r.rstrip("+") not in self.skip]
        if found:
            self.faults.setdefault(e["vg"].key, f"{found[0][0]}: {found[0][1]}")
        return not found

    def age(self, e):
        """The seqno a text counts with."""
        n = e["vg"].val("seqno")
        if "VG-002" in self.skip:
            return MAX64 if n is None else n
        return n & 0xFFFFFFFF if isinstance(n, int) else 0

    # ---- the content of an LV ----------------------------------------------------------------------------------------------------

    def pv_area(self, vg, name, extent, extents):
        size = extents * vg.extent
        node = vg.pvs[name]
        pv = self.by_uuid.get(node.val("id"))
        if pv is None:
            return Broken(size, f"PV {name} is missing")
        at = node.first("pe_start") * SECTOR
        if at + extent * vg.extent < 0 and "PV-021" not in self.skip or at + extent * vg.extent + size > pv.disk.size and "PV-024" not in self.skip and self.STRICT:
            return Broken(size, f"PV {name} has no extents {extent} to {extent + extents - 1}")      # the kernel refuses the table
        return Slice(pv.disk, at + extent * vg.extent, size)

    def area(self, vg, name, extent, extents):
        if name in vg.pvs:
            return self.pv_area(vg, name, extent, extents)
        if name in vg.lvs:
            d = self.dev(vg, name)
            return d if extent == 0 and d.size == extents * vg.extent else Slice(d, extent * vg.extent, extents * vg.extent)
        return Broken(extents * vg.extent, f"area {name} is neither a PV nor an LV")

    def dev(self, vg, name):
        """The content of LV `name` as a Dev. A snapshot's LV is its cow store in the text; its content is the snapshot's."""
        key = (vg.name, name)
        if key not in self._devs:
            self._devs[key] = Broken(0, f"LV {name} refers to itself")
            snap = next(((lv, s) for lv, s, role in vg.parents.get(name, []) if role == "cow_store"), None)
            if snap and self.STRICT and "SNAP-026" not in self.skip and any(role == "origin" and seg_type(s)[0] == "snapshot" for _, s, role in vg.parents[name]):
                self._devs[key] = Broken(0, "a snapshot's store that is another's origin is not shown")
                return self._devs[key]
            # a thin snapshot that waits to merge: activation puts its device under the origin's name (lvm2:lib/activate/dev_manager.c:3800)
            merging = next((s for _, s, role in vg.parents.get(name, []) if role == "merge" and seg_type(s)[0] == "thin" and "THIN-041" not in self.skip), None)
            # an origin whose snapshot merges into it reads as that snapshot (target snapshot-merge, lvm2:lib/activate/dev_manager.c _snap_target_name)
            into = next((s for _, s, role in vg.parents.get(name, []) if role == "origin" and seg_type(s)[0] == "snapshot" and s.val("merging_store") in vg.lvs), None)
            self._devs[key] = self.snapshot(vg, name, snap[1]) if snap else self.snapshot(vg, into.val("merging_store"), into) if into else self.segment(vg, merging) if merging else self.plain(vg, name)
        return self._devs[key]

    def plain(self, vg, name):
        """The content of an LV by its own segments: for a snapshot, its cow store."""
        return Concat([self.segment(vg, s) for s in vg.lvs[name].segments])

    def segment(self, vg, s):
        t, _ = seg_type(s)
        n = s.val("extent_count", 0)
        size = n * vg.extent
        try:
            if t in ("striped", "linear"):
                a, _ = areas(s)
                count = s.val("stripe_count", 1)
                if len(a) != count or not count:
                    raise Bad(f"{len(a)} areas for {count} stripes")
                parts = [self.area(vg, x, e, n // count) for x, e in a]
                return parts[0] if count == 1 else stripe(parts, s.val("stripe_size") * SECTOR, size)
            if t == "mirror":
                a, _ = areas(s)
                # a pvmove segment that is all moved is read from its new place (lvm2:lib/mirror/mirrored.c:134 extents_copied == area_len)
                k = 1 if len(a) > 1 and s.val("extents_moved") == n else 0
                return self.area(vg, a[k][0], a[k][1], n)
            if t in RAID_TYPES:
                return self.raid(vg, s, t, shown_extents(s) * vg.extent)
            if t == "zero":
                return Zero(size)
            if t == "thin":
                return self.thin(vg, s, size)
            if t == "thin-pool":
                return self.area(vg, s.val("pool"), 0, n)
            if t == "cache-pool":
                return self.area(vg, s.val("data"), 0, n)
            if t == "cache":
                return self.cache(vg, s, size)
            if t == "writecache":
                return self.writecache(vg, s, size)
            if t == "integrity":
                return self.integrity(vg, s, size)
            if t == "vdo":
                return self.vdo(vg, s, size)
            if t == "snapshot":
                return Zero(size)   # the pseudo LV of a snapshot segment has no content of its own
        except (Bad, KeyError, TypeError, IndexError, struct.error, ValueError) as e:
            return Broken(size, f"segment {t}: {type(e).__name__} {e}")
        return Broken(size, f"segment type {t}")

    def raid(self, vg, s, t, size):
        images, metas = areas(s)
        level, layout = RAID_TYPES[t]
        chunk = (s.val("stripe_size") or 0) * SECTOR
        copies = s.val("data_copies", 2)
        parts = []
        offsets, sbs = [], []
        for i, (name, _) in enumerate(images):
            parts.append(self.dev(vg, name) if name in vg.lvs else Broken(size, f"no {name}"))
            sb = raid_super(self.plain(vg, metas[i])) if i < len(metas) and metas[i] in vg.lvs else None
            sbs.append(sb)
            offsets.append(sb["data_offset"] * SECTOR if sb else 0)
        if any(sb and sb["flags"] & 1 for sb in sbs):
            raise Unsupported("a reshape is under way")
        if isinstance(s.val("data_offset"), int):      # the text says it for a reshape that the superblocks may not show yet (linux dm-raid.c `data_offset`)
            offsets = [s.val("data_offset") * SECTOR] * len(images)
        if any(offsets):
            parts = [p if isinstance(p, Broken) else self.leg_at(vg, images[i][0], p, o) for i, (p, o) in enumerate(zip(parts, offsets))]
        parts = [Broken(p.size, f"{images[i][0]} is not whole") if broken(p) else p for i, p in enumerate(parts)]
        newest = max((sb for sb in sbs if sb), key=lambda sb: sb["events"], default=None)
        if newest:      # the legs that the newest superblock calls failed: dm-raid rebuilds them from the others
            failed = sum(w << 64 * k for k, w in enumerate([newest["failed_devices"], *newest["extended_failed"]]))
            parts = [Broken(p.size, f"{images[i][0]} failed") if failed >> i & 1 else p for i, p in enumerate(parts)]
        # an image that waits for its rebuild is not in sync: nothing is read from it (linux drivers/md/dm-raid.c super_validate, `rebuild N`)
        if "RAID-060" not in getattr(self, "skip", ()):      # a reader without that check does not look at the flag (LVM-INV-RAID-060)
            parts = [Broken(p.size, f"{images[i][0]} waits for its rebuild") if images[i][0] in vg.lvs and {"REBUILD", "LV_REBUILD"} & set(vg.lvs[images[i][0]].node.val("status") or []) else p
                     for i, p in enumerate(parts)]
        n = len(parts)
        if level == 1:
            good = [i for i, sb in enumerate(sbs) if not isinstance(parts[i], Broken) and (sb is None or sb["disk_recovery_offset"] == MAX64)]
            # a write-mostly leg is read only when no other serves (linux drivers/md/raid1.c rdev_readable)
            good.sort(key=lambda i: images[i][0] in vg.lvs and "WRITEMOSTLY" in (vg.lvs[images[i][0]].node.val("status") or []))
            return First([parts[i] for i in good] or parts, size)
        if level == 0:
            return stripe(parts, chunk, size)
        if level == 10:
            word = newest["layout"] if newest else copies | 1 << 8      # dm-raid takes the layout from the superblock
            near, far, offset = word & 255, word >> 8 & 255, word >> 16 & 1
            far_set = {0: n, 1: n // far, 2: near * far}[word >> 17]
            if far > 1 and n % far_set:
                raise Unsupported(f"raid10 layout 0x{word:x} on {n} images")
            stride = chunk if offset else parts[0].size // chunk // far * chunk

            def block(c):      # linux drivers/md/raid10.c __raid10_find_phys
                t1, d0 = divmod(c * near, n)
                for k in range(near):
                    r, d = (t1 + (d0 + k) // n) * (far if offset else 1), (d0 + k) % n
                    for f in range(far):
                        i = d // far_set * far_set + (d + f * near) % far_set
                        p = parts[i]
                        # an image that is recovered in part serves what ends below its offset only (linux drivers/md/raid10.c read_balance)
                        behind = i < len(sbs) and sbs[i] and (r * chunk + f * stride + chunk) > sbs[i]["disk_recovery_offset"] * SECTOR
                        if not isinstance(p, Broken) and not behind:
                            return p, r * chunk + f * stride
                return parts[d0], 0
            return Mapped(size, chunk, block)
        if level == 5 and sbs[0]:
            layout = sbs[0]["layout"]   # raid4 as a v4.8 kernel wrote it has its parity last (LVM-RAID-206)
            if sbs[0]["level"] == 4:
                layout = 5
        if level in (5, 6) and sbs[0]:      # the superblock is authoritative for the stripes too (linux dm-raid.c super_init_validation)
            chunk = sbs[0]["stripe_sectors"] * SECTOR or chunk
        # after a reshape that removed images they stay listed: the superblock has the images of the array and the length of each
        end = size
        if sbs[0] and 0 < sbs[0]["num_devices"] < n and sbs[0]["sectors"]:
            n = sbs[0]["num_devices"]
            parts, sbs = parts[:n], sbs[:n]
            end = parts[0].size * (n - (2 if level == 6 else 1))
        data = n - (2 if level == 6 else 1)

        def block(c):
            if c * chunk >= end:
                return Broken(size, "past the end of the array"), c * chunk
            row, d = divmod(c, data)
            disk = raid_disk(level, layout, n, row, d)
            late = [i for i, sb in enumerate(sbs) if sb and (row + 1) * chunk > sb["disk_recovery_offset"] * SECTOR]
            if isinstance(parts[disk], Broken):
                return self.rebuilt(level, layout, parts, late, row, disk, parts[disk].why), row * chunk
            if disk in late:
                return self.rebuilt(level, layout, parts, late, row, disk, f"{images[disk][0]} is recovered up to sector {sbs[disk]['disk_recovery_offset']} only"), row * chunk
            return parts[disk], row * chunk
        return Mapped(size, chunk, block)

    def rebuilt(self, level, layout, parts, late, row, disk, why):
        """Image `disk` in stripe `row`, worked out from the others, of which those in `late` have no data there yet: lvmcheck.py does it."""
        raise Unsupported(f"{why}: rebuilt from parity by the driver")

    def leg_at(self, vg, name, p, at):
        """An image whose data starts at `at`; past its end every read fails, and the driver takes the others."""
        return Slice(p, at, p.size - at) if at < p.size else Broken(p.size, f"the data of {name} starts past its end")

    def thin_pool(self, vg, name):
        key = (vg.name, name, "pool")
        if key not in self._devs:
            seg = vg.lvs[name].segments[0]
            self._devs[key] = (self.THIN(self.plain(vg, seg.val("metadata"))), self.dev(vg, seg.val("pool")))
        return self._devs[key]

    def thin(self, vg, s, size):
        meta, data = self.thin_pool(vg, s.val("thin_pool"))
        maps = meta.mappings(s.val("device_id"))
        bs = meta.sb["data_block_size"] * SECTOR
        ext = self.dev(vg, s.val("external_origin")) if s.val("external_origin") else None

        def block(i):
            if i in maps:
                return data, maps[i][0] * bs
            if ext and i * bs < ext.size:
                return Padded(ext), i * bs
            return None
        return Mapped(size, bs, block)

    def cache_parts(self, vg, s):
        """(metadata Dev, data Dev) of a cache segment: a cache pool's sub-LVs, or the ranges of a cachevol."""
        pool = s.val("cache_pool")
        if s.val("metadata_start") is not None:
            d = self.plain(vg, pool)
            return Slice(d, s.val("metadata_start") * SECTOR, s.val("metadata_len") * SECTOR), \
                Slice(d, s.val("data_start") * SECTOR, s.val("data_len") * SECTOR)
        ps = vg.lvs[pool].segments[0]
        return self.plain(vg, ps.val("metadata")), self.dev(vg, ps.val("data"))

    @staticmethod
    def passthrough(vg, s):
        """In this mode every read goes to the origin, and the cache's blocks may be older (linux dm-cache-target.c passthrough_mode)."""
        pool = vg.lvs.get(s.val("cache_pool"))
        return "passthrough" in (s.val("cache_mode"), pool.segments[0].val("cache_mode") if pool else None)

    def cache(self, vg, s, size):
        mdev, data = self.cache_parts(vg, s)
        origin = self.dev(vg, s.val("origin"))
        meta = self.CACHE(mdev)
        if not meta.formatted or self.passthrough(vg, s):
            return Slice(origin, 0, size)
        bs = meta.sb["data_block_size"] * SECTOR
        at = {o: c for c, (o, f) in enumerate(meta.mapping[:meta.sb["cache_blocks"] or None]) if f & 1}
        return Mapped(size, bs, lambda i: (data, at[i] * bs) if i in at else (origin, i * bs))

    def writecache_store(self, vg, s):
        """The cache volume from the sector that the setting start_sector names (dm-writecache.c writecache_ctr)."""
        d = self.plain(vg, s.val("writecache"))
        at = int(s.val("writecache_setting_val") or 0) * SECTOR if s.val("writecache_setting_key") == "start_sector" else 0
        return Slice(d, at, d.size - at) if at else d

    def writecache(self, vg, s, size):
        store = self.writecache_store(vg, s)
        if broken(store):
            raise Unsupported("the write cache is not whole")      # the origin alone may be older
        w = Writecache(store)
        origin = self.dev(vg, s.val("origin"))
        if not w.formatted:
            return Slice(origin, 0, size)
        bs = w.sb["block_size"]
        live = w.committed()
        return Mapped(size, bs, lambda i: (w.dev, w.data_start + live[i * bs // SECTOR] * bs) if i * bs // SECTOR in live else (origin, i * bs))

    def integrity(self, vg, s, size, journal=True, pad=None):
        origin = self.dev(vg, s.val("origin"))
        if not s.val("meta_dev"):      # superblock, journal, then runs of tags and data in turn (dm-integrity.c get_data_sector)
            g = Integrity(origin)
            if not g.formatted or not hasattr(g, "tags_at"):
                raise Unsupported("an integrity volume without metadata")
            if s.val("mode") == "I" and pad is None:      # the tags are in the sectors' own metadata, and the data follows the superblock (dm-integrity.c:2666)
                return Slice(origin, 4096, size)
            log2, pad = g.sb["log2_interleave_sectors"], pad or (4096 if g.sb["flags"] & 8 else 131072)
            run = -(-(g.sb["integrity_tag_size"] << log2 - g.sb["log2_sectors_per_block"]) // pad) * pad
            part = SECTOR << log2
            data, live = Mapped(size, part, lambda i: (origin, g.tags_at + i * part + (i + 1) * run)), g.pending() if journal else {}
            bs = SECTOR << g.sb["log2_sectors_per_block"]
            return Mapped(size, bs, lambda i: (Bytes(live[i * bs // SECTOR]), 0) if i * bs // SECTOR in live else (data, i * bs))
        if s.val("meta_dev"):
            sb = self.INTEGRITY(self.plain(vg, s.val("meta_dev")))
            live = sb.pending() if journal else {}
            if live:
                bs = SECTOR << sb.sb["log2_sectors_per_block"]
                return Mapped(size, bs, lambda i: (Bytes(live[i * bs // SECTOR]), 0) if i * bs // SECTOR in live else (origin, i * bs))
        return Slice(origin, 0, size)

    def snapshot(self, vg, name, s):
        origin = (self.dev if "SNAP-026" in self.skip else self.plain)(vg, s.val("origin")) if s.val("origin") in vg.lvs else None
        cow = self.plain(vg, name)
        # as long as the snapshot's own segment says: an origin extended later leaves it alone (lvm2:lib/metadata/snapshot_manip.c vg_add_snapshot)
        size = (s.val("extent_count") or 0) * vg.extent if origin else 0
        st = self.STORE(cow, s)
        if not st.formatted:
            return Slice(origin, 0, size) if origin else None
        if not st.header["valid"]:
            # a merge of an invalid snapshot does not happen: the origin is used as it is (linux:drivers/md/dm-snap.c:2146)
            if s.val("merging_store") == name:
                return Slice(origin, 0, size)
            return Broken(size, "the snapshot is invalid")
        bs = st.header["chunk_size"] * SECTOR
        # the top 8 bits of a chunk number count the chunks that follow it (linux:drivers/md/dm-exception-store.h:148 dm_consecutive_chunk_count)
        at = {o + k: (n & (1 << 56) - 1) + k for o, n in (reversed(st.exceptions) if "SNAP-020" in self.skip else st.exceptions) for k in range((n >> 56) + 1)}
        return Mapped(size, bs, lambda i: (cow, at[i] * bs) if i in at else (origin, i * bs))

    def vdo_volume(self, vg, pool):
        key = (vg.name, pool, "vdo")
        if key not in self._devs:
            self._devs[key] = self.VDO(self.dev(vg, vg.lvs[pool].segments[0].val("data")))
        return self._devs[key]

    def vdo(self, vg, s, size):
        pool = s.val("vdo_pool")
        v = self.vdo_volume(vg, pool)
        if not v.formatted:
            return Zero(size)
        if v.sb["state"] not in (1, 2):
            raise Unsupported("the VDO volume was not cleanly stopped")
        head = (vg.lvs[pool].segments[0].val("header_size") or 0) * SECTOR
        off = (head + s.val("vdo_offset") * vg.extent) // 4096

        def block(i):
            m = v.lookup(off + i)
            if m is None:
                return None
            pbn, state = m
            return (v.dev, pbn * 4096) if state == 1 else (Bytes(v.fragment(pbn, state - 2)), 0)
        return Mapped(size, 4096, block)


class Bytes(Dev):
    def __init__(self, b):
        self.b, self.size = b, len(b)

    def read(self, off, n):
        return self.b[off:off + n]


class Padded(Dev):
    """A device followed by zeros (an external origin shorter than its thin volume)."""
    def __init__(self, dev):
        self.dev, self.size = dev, MAX64

    def read(self, off, n):
        b = self.dev.read(off, max(0, min(n, self.dev.size - off))) if off < self.dev.size else b""
        return b + bytes(n - len(b))


class First(Dev):
    """The first part that has content (mirror legs)."""
    def __init__(self, parts, size):
        self.p, self.size = next((p for p in parts if not isinstance(p, Broken)), parts[0]), size
        self.others = [p for p in parts if p is not self.p and not isinstance(p, Broken)]

    def read(self, off, n):
        n = min(n, self.size - off)
        try:
            return self.p.read(off, n)
        except Unsupported:
            for p in self.others:      # what one leg cannot read the driver takes from the next, a block at a time
                try:
                    return p.read(off, n)
                except Unsupported:
                    pass
            raise


def stripe(parts, chunk, size):
    n = len(parts)
    return Mapped(size, chunk, lambda c: (parts[c % n], c // n * chunk))


# ---- raid ------------------------------------------------------------------------------------------------------------------------

RAID_TYPES = {   # lvm2 lib/raid/raid.c _raid_types over linux drivers/md/dm-raid.c raid_types: (md level, layout)
    "raid0": (0, 0), "raid0_meta": (0, 0), "raid1": (1, 0), "raid10": (10, 0x102), "raid10_near": (10, 0x102), "raid4": (5, 4),
    "raid5": (5, 2), "raid5_n": (5, 5), "raid5_la": (5, 0), "raid5_ls": (5, 2), "raid5_ra": (5, 1), "raid5_rs": (5, 3),
    "raid6": (6, 8), "raid6_n_6": (6, 5), "raid6_nc": (6, 10), "raid6_nr": (6, 9), "raid6_zr": (6, 8), "raid6_ls_6": (6, 18),
    "raid6_rs_6": (6, 19), "raid6_la_6": (6, 16), "raid6_ra_6": (6, 17)}


def raid_disk(level, layout, n, row, d):
    """The disk of data chunk d of stripe `row`: linux drivers/md/raid5.c raid5_compute_sector."""
    data = n - (2 if level == 6 else 1)
    if level == 5 or layout >= 16:
        m = n if level == 5 else n - 1
        a = layout if level == 5 else layout - 16
        if a == 0:
            p = data - row % m
            return d + (d >= p)
        if a == 1:
            p = row % m
            return d + (d >= p)
        if a == 2:
            return (data - row % m + 1 + d) % m
        if a == 3:
            return (row % m + 1 + d) % m
        if a == 4:
            return d + 1
        if a == 5 and level == 5:
            return d
    elif layout in (0, 1, 8, 9):
        p = {0: n - 1 - row % n, 1: row % n, 8: row % n, 9: n - 1 - (row + 1) % n}[layout]
        return d + 1 if p == n - 1 else d + 2 * (d >= p)
    elif layout == 2:
        return (n - 1 - row % n + 2 + d) % n
    elif layout == 3:
        return (row % n + 2 + d) % n
    elif layout == 4:
        return d + 2
    elif layout == 5:
        return d
    elif layout == 10:
        return (n - 1 - row % n + 1 + d) % n
    raise Unsupported(f"raid level {level} layout {layout}")


RAID_SB = (("magic", "4s", 0), ("compat_features", "I", 4), ("num_devices", "I", 8), ("array_position", "I", 12), ("events", "Q", 16),
           ("failed_devices", "Q", 24), ("disk_recovery_offset", "Q", 32), ("array_resync_offset", "Q", 40), ("level", "I", 48),
           ("layout", "I", 52), ("stripe_sectors", "I", 56), ("flags", "I", 60), ("reshape_position", "Q", 64), ("new_level", "I", 72),
           ("new_layout", "I", 76), ("new_stripe_sectors", "I", 80), ("delta_disks", "i", 84), ("array_sectors", "Q", 88),
           ("data_offset", "Q", 96), ("new_data_offset", "Q", 104), ("sectors", "Q", 112), ("incompat_features", "I", 144))
BITMAP_SB = (("magic", "I", 0), ("version", "I", 4), ("uuid", "16s", 8), ("events", "Q", 24), ("events_cleared", "Q", 32),
             ("sync_size", "Q", 40), ("state", "I", 48), ("chunksize", "I", 52), ("daemon_sleep", "I", 56), ("write_behind", "I", 60),
             ("sectors_reserved", "I", 64), ("nodes", "I", 68), ("cluster_name", "64s", 72))


def fields(b, table):
    return {name: struct.unpack_from("<" + fmt, b, off)[0] for name, fmt, off in table}


def safe_read(dev, off, n):
    try:
        return dev.read(off, n)
    except Unsupported:
        return b""


def raid_super(dev):
    """The dm-raid superblock of an rmeta device, or None without the magic."""
    b = safe_read(dev, 0, SECTOR)
    if len(b) < SECTOR or b[:4] != b"DmRd":
        return None
    sb = fields(b, RAID_SB)
    sb["extended_failed"] = [struct.unpack_from("<Q", b, 120 + 8 * i)[0] for i in range(3)]
    sb["tail_zero"] = not any(b[148:])
    return sb


def raid_bitmap(dev):
    """The write-intent bitmap superblock 4096 bytes into an rmeta device, with its counted bits; None without the magic."""
    b = safe_read(dev, 4096, 4096)
    if len(b) < 256 or b[:4] != b"bitm":
        return None
    sb = fields(b, BITMAP_SB)
    sb["pad_zero"] = not any(b[136:256])
    if sb["chunksize"]:
        sb["bits"] = -(-sb["sync_size"] * SECTOR // sb["chunksize"])
        n = (sb["bits"] + 7) // 8
        raw = safe_read(dev, 4096 + 256, n)
        if len(raw) == n:
            sb["set"] = int.from_bytes(raw, "little") & ((1 << sb["bits"]) - 1)
            sb["set"] = bin(sb["set"]).count("1")
    return sb


# ---- persistent-data: btrees, arrays, space maps ----------------------------------------------------------------------------------

class PData:
    """Blocks of a metadata device; every node met is kept in `nodes`: [{"at", "kind", ...}] once."""

    def __init__(self, dev):
        self.dev, self.nodes, self.seen = dev, [], {}

    def block(self, n, kind=None):
        b = self.dev.read(n * 4096, 4096)
        if len(b) != 4096:
            raise Bad(f"block {n} is past the end of the metadata")
        if kind and n not in self.seen:
            self.seen[n] = {"at": n, "kind": kind, "csum_ok": struct.unpack_from("<I", b, 0)[0] == block_csum(b, kind)}
            self.nodes.append(self.seen[n])
        return b

    def node(self, n, tree):
        b = self.block(n, "btree")
        _, flags, nr, count, most, vs, pad = struct.unpack_from("<IIQIIII", b, 0)
        if not flags & 3 or count > most or 32 + most * (8 + vs) > 4096:
            raise Bad(f"btree node {n}: flags {flags}, {count} of {most} entries of {vs} bytes")
        e = self.seen[n]
        e.update({"flags": flags, "blocknr": nr, "entries": count, "max": most, "value_size": vs, "padding": pad})
        e.setdefault("trees", []).append(tree)
        keys = struct.unpack_from(f"<{count}Q", b, 32)
        vals = [b[32 + most * 8 + i * vs:32 + most * 8 + (i + 1) * vs] for i in range(count)]
        return flags, keys, vals

    def walk(self, root, tree, depth=1):
        """([(key, value bytes)] in order, depth of the tree)."""
        flags, keys, vals = self.node(root, tree)
        if flags & 2:
            return list(zip(keys, vals)), depth
        out, most = [], depth
        for v in vals:
            sub, d = self.walk(struct.unpack("<Q", v)[0], tree, depth + 1)
            out += sub
            most = max(most, d)
        return out, most

    def array(self, root, fmt, total=None):
        """Every value of a dm-array, and its shape: (values, {"blocks", "depth", "last", "max", "value_size"})."""
        leaves, depth = self.walk(root, "array")
        out, shape = [], {"blocks": len(leaves), "depth": depth}
        for _, v in leaves:
            n = struct.unpack("<Q", v)[0]
            b = self.block(n, "array")
            _, most, count, vs, nr = struct.unpack_from("<IIIIQ", b, 0)
            self.seen[n].update({"max": most, "entries": count, "value_size": vs, "blocknr": nr})
            shape.update({"last": count, "max": most, "value_size": vs})
            out += struct.unpack_from(f"<{count}{fmt}", b, 24)
        return (out if total is None else out[:total]), shape

    def space_map(self, raw, metadata):
        """The space map of a 128-byte root: {"nr_blocks", "nr_allocated", "bitmap_root", "ref_count_root", "index": [...],
        "counts": {0..3: how many}, "overflow": [(block, count)], ...}."""
        nr, alloc, broot, rroot = struct.unpack_from("<QQQQ", raw, 0)
        sm = {"nr_blocks": nr, "nr_allocated": alloc, "bitmap_root": broot, "ref_count_root": rroot, "tail_zero": not any(raw[32:128]),
              "tail_word": struct.unpack_from("<I", raw, 32)[0]}
        if not broot:
            return sm
        n = -(-nr // 16320)
        if metadata:
            b = self.block(broot, "index")
            idx = [struct.unpack_from("<QII", b, 16 + 16 * i) for i in range(255)]
            sm["index_used"] = sum(1 for x in idx if x[0])
            sm["index_padding"] = struct.unpack_from("<I", b, 4)[0]
            sm["index_junk"] = any(any(x) for x in idx[n:])
            idx = idx[:n]
        else:
            rows, _ = self.walk(broot, "index")
            idx = [struct.unpack("<QII", v) for _, v in rows]
        sm["index"] = idx
        counts, tail_used, notused, shortfree, usedfull = [0, 0, 0, 0], 0, 0, 0, 0
        for i, (at, free, first) in enumerate(idx):
            b = self.block(at, "bitmap")
            notused = max(notused, struct.unpack_from("<I", b, 4)[0])
            inside = min(16320, nr - i * 16320)
            here = [0, 0, 0, 0]
            for w in range(0, 4080):
                byte = b[16 + w]
                if not byte:
                    k = max(0, min(4, inside - w * 4))
                    here[0] += k
                    continue
                for q in range(4):
                    # the high bit of a pair is stored in the lower bit position (linux persistent-data sm_lookup_bitmap)
                    c = (byte >> (2 * q)) & 3
                    c = ((c & 1) << 1) | (c >> 1)
                    if w * 4 + q < inside:
                        here[c] += 1
                    else:
                        tail_used += bool(c)
            usedfull += here[0] == 0
            shortfree += free == here[0] and inside < 16320
            for c in range(4):
                counts[c] += here[c]
        sm.update({"counts": counts, "tail_used": tail_used, "not_used": notused, "full_bitmaps": usedfull, "nr_free_cut": shortfree,
                   "partial_last": bool(nr % 16320)})
        rows, depth = self.walk(rroot, "refcount")
        sm["overflow"] = [(k, struct.unpack("<I", v)[0]) for k, v in rows]
        return sm


THIN_SB = (("csum", "I", 0), ("flags", "I", 4), ("blocknr", "Q", 8), ("uuid", "16s", 16), ("magic", "Q", 32), ("version", "I", 40),
           ("time", "I", 44), ("trans_id", "Q", 48), ("held_root", "Q", 56), ("data_mapping_root", "Q", 320),
           ("device_details_root", "Q", 328), ("data_block_size", "I", 336), ("metadata_block_size", "I", 340),
           ("metadata_nr_blocks", "Q", 344), ("compat_flags", "I", 352), ("compat_ro_flags", "I", 356), ("incompat_flags", "I", 360))
CACHE_SB = (("csum", "I", 0), ("flags", "I", 4), ("blocknr", "Q", 8), ("uuid", "16s", 16), ("magic", "Q", 32), ("version", "I", 40),
            ("policy_name", "16s", 44), ("policy_hint_size", "I", 60), ("mapping_root", "Q", 192), ("hint_root", "Q", 200),
            ("discard_root", "Q", 208), ("discard_block_size", "Q", 216), ("discard_nr_blocks", "Q", 224), ("data_block_size", "I", 232),
            ("metadata_block_size", "I", 236), ("cache_blocks", "I", 240), ("compat_flags", "I", 244), ("compat_ro_flags", "I", 248),
            ("incompat_flags", "I", 252), ("read_hits", "I", 256), ("read_misses", "I", 260), ("write_hits", "I", 264),
            ("write_misses", "I", 268), ("policy_major", "I", 272), ("policy_minor", "I", 276), ("policy_patch", "I", 280),
            ("dirty_root", "Q", 284))
THIN_MAGIC, CACHE_MAGIC = 27022010, 0o6142003


class ThinMeta(PData):
    def __init__(self, dev):
        super().__init__(dev)
        b = dev.read(0, 4096)
        self.raw = b
        self.zero = not any(b)
        self.sb = fields(b, THIN_SB)
        self.formatted = self.sb["magic"] == THIN_MAGIC
        self.csum_ok = block_csum(b, "thin_super") == self.sb["csum"]
        self._trees = None

    def tops(self):
        """{device id: its mapping tree's root}."""
        if self._trees is None:
            rows, self.top_depth = self.walk(self.sb["data_mapping_root"], "top") if self.formatted else ([], 0)
            self._trees = {k: struct.unpack("<Q", v)[0] for k, v in rows}
        return self._trees

    def mappings(self, dev_id):
        """{virtual block: (data block, time)}."""
        if not self.formatted:
            raise Bad("no thin superblock")
        root = self.tops().get(dev_id)
        if root is None:
            raise Bad(f"no device {dev_id} in the thin metadata")
        rows, self.depth = self.walk(root, "mapping")
        return {k: (x >> 24, x & 0xFFFFFF) for k, x in ((k, struct.unpack("<Q", v)[0]) for k, v in rows)}

    def details(self):
        rows, _ = self.walk(self.sb["device_details_root"], "details")
        return {k: dict(zip(("mapped_blocks", "transaction_id", "creation_time", "snapshotted_time"), struct.unpack("<QQII", v)))
                for k, v in rows}


class CacheMeta(PData):
    def __init__(self, dev):
        super().__init__(dev)
        b = dev.read(0, 4096)
        self.raw = b
        self.sb = fields(b, CACHE_SB)
        self.formatted = self.sb["magic"] == CACHE_MAGIC
        self.csum_ok = block_csum(b, "cache_super") == self.sb["csum"]
        self.mapping, self.shape, self.dirty, self.dirty_shape = [], {}, set(), {}
        if self.formatted:
            vals, self.shape = self.array(self.sb["mapping_root"], "Q")
            self.mapping = [(v >> 16, v & 0xFFFF) for v in vals]
            if self.sb["version"] == 1:
                self.dirty = {i for i, (_, f) in enumerate(self.mapping) if f & 2}
            elif self.sb["dirty_root"]:
                words, self.dirty_shape = self.array(self.sb["dirty_root"], "Q")
                self.dirty = {i for i in range(len(self.mapping)) if i // 64 < len(words) and words[i // 64] >> (i % 64) & 1}


class Writecache:
    """dm-writecache in SSD mode: the superblock at 0, 16-byte entries from 64, the data after them."""

    def __init__(self, dev):
        self.dev = dev
        b = safe_read(dev, 0, 64).ljust(64, b"\0")
        self.sb = dict(zip(("magic", "version", "block_size", "pad", "n_blocks", "seq_count"), struct.unpack_from("<IIIIQQ", b, 0)))
        self.formatted = self.sb["magic"] == 0x23489321
        self.zero = not any(safe_read(dev, 0, 4096))
        self.reserved_zero = not any(b[12:16]) and not any(b[32:64])
        self.entries, self.data_start = [], 0
        if self.formatted and self.sb["block_size"] and 64 + 16 * self.sb["n_blocks"] <= dev.size:
            n, bs = self.sb["n_blocks"], self.sb["block_size"]
            raw = dev.read(64, 16 * n)
            v = struct.unpack(f"<{2 * n}Q", raw)
            self.entries = list(zip(v[0::2], v[1::2]))
            self.data_start = -(-(64 + 16 * n) // bs) * bs

    def committed(self):
        """{original sector: cache block} of the newest committed entries; of two equal ones the later (dm-writecache.c:1091 writecache_resume)."""
        best = {}
        for i, (sector, seq) in enumerate(self.entries):
            if seq != MAX64 and seq < self.sb["seq_count"] and (sector not in best or seq >= best[sector][0]):
                best[sector] = (seq, i)
        return {s: i for s, (_, i) in best.items()}


INTEGRITY_SB = (("magic", "8s", 0), ("version", "B", 8), ("log2_interleave_sectors", "B", 9), ("integrity_tag_size", "H", 10),
                ("journal_sections", "I", 12), ("provided_data_sectors", "Q", 16), ("flags", "I", 24), ("log2_sectors_per_block", "B", 28),
                ("log2_blocks_per_bitmap_bit", "B", 29), ("pad", "H", 30), ("recalc_sector", "Q", 32), ("pad2", "Q", 40), ("salt", "16s", 48))
COMMIT_IDS = tuple(int(str(k) * 16, 16) for k in (1, 2, 3, 4))


class Integrity:
    """dm-integrity metadata: superblock, journal (without MAC or encryption)."""

    def __init__(self, dev, start=0):
        self.dev, self.start = dev, start
        b = safe_read(dev, start, 4096).ljust(4096, b"\0")
        self.sb = fields(b, INTEGRITY_SB)
        self.zero = not any(b)
        self.formatted = b[:8] == b"integrt\0"
        self.tail_zero = not any(b[64:])
        self.sections = []
        if self.formatted and self.sb["log2_sectors_per_block"] <= 3 and self.sb["version"] <= 7:
            spb = 1 << self.sb["log2_sectors_per_block"]
            self.entry_size = -(-(8 + 8 * spb + self.sb["integrity_tag_size"]) // 8) * 8
            self.per_sector = (496 if self.sb["flags"] & 1 else 504) // self.entry_size
            self.section_sectors = self.per_sector * 8 * spb + 8
            self.tags_at = start + 4096 + self.sb["journal_sections"] * self.section_sectors * SECTOR

    def journal(self):
        """[{"seq": the commit sequence of all its sectors or None, "used": n, "progress": n, "entries": [(sector, index)]}]."""
        # with the dirty bitmap flag the area holds a bitmap, not a journal (linux:drivers/md/dm-integrity.c dm_integrity_resume)
        if self.sections or not self.formatted or not hasattr(self, "entry_size") or self.sb["flags"] & 4:
            return self.sections
        spb = 1 << self.sb["log2_sectors_per_block"]
        for s in range(self.sb["journal_sections"]):
            raw = safe_read(self.dev, self.start + 4096 + s * self.section_sectors * SECTOR, self.section_sectors * SECTOR)
            if len(raw) < self.section_sectors * SECTOR:
                break
            seqs = set()
            for j in range(self.section_sectors):
                cid = struct.unpack_from("<Q", raw, j * SECTOR + 504)[0] ^ ((s << 32) ^ j)
                seqs.add(COMMIT_IDS.index(cid) if cid in COMMIT_IDS else None)
            sec = {"seq": seqs.pop() if len(seqs) == 1 else None, "used": 0, "progress": 0, "entries": [], "raw": raw}
            for n in range(self.per_sector * 8):
                at = n % 8 * SECTOR + n // 8 * self.entry_size
                lo, hi = struct.unpack_from("<II", raw, at)
                if hi == 0xFFFFFFFF:
                    continue
                if hi == 0xFFFFFFFE:
                    sec["progress"] += 1
                    continue
                sec["used"] += 1
                sec["entries"].append((hi << 32 | lo, n, at))
            self.sections.append(sec)
        self.spb = spb
        return self.sections

    def pending(self):
        """{sector: block bytes} of the journal entries a replay would write, in journal order. Only when every section belongs to one
        sequence or to it and the one before (the driver's own choice of the last commit is not repeated here)."""
        out, js = {}, self.journal()
        used = [s for s in js if s["used"]]
        if not used:
            return {}
        if any(s["seq"] is None for s in js):
            raise Unsupported("a torn integrity journal")
        order = list(range(len(js)))
        seqs = [s["seq"] for s in js]
        cut = next((i for i in range(1, len(js)) if seqs[i] != seqs[i - 1]), None)
        if cut is not None:   # the sections after the cut are the older ones
            order = order[cut:] + order[:cut]
        for i in order:
            s = js[i]
            for sector, n, at in s["entries"]:
                block = bytearray()
                for k in range(self.spb):
                    d = (8 + n * self.spb + k) * SECTOR
                    block += s["raw"][d:d + 504] + s["raw"][at + 8 + 8 * k:at + 16 + 8 * k]
                out[sector] = bytes(block)
        return out


class SnapStore:
    """The dm-snapshot persistent exception store on a cow device."""

    def __init__(self, dev, chunk=None, holes=False):
        """chunk: a chunk size to go by in place of the header's. holes: go on behind an empty entry, which ends the list."""
        self.dev = dev
        b = safe_read(dev, 0, SECTOR).ljust(SECTOR, b"\0")
        self.header = dict(zip(("magic", "valid", "version", "chunk_size"), struct.unpack_from("<IIII", b, 0)))
        self.formatted = self.header["magic"] == 0x70416E53
        self.zero = not any(b)
        self.exceptions, self.areas = [], 0
        cs = (chunk or self.header["chunk_size"]) * SECTOR
        if not self.formatted or not cs:
            return
        self.per_area = cs // 16
        area = 0
        while (1 + (self.per_area + 1) * area + 1) * cs <= dev.size:
            raw = safe_read(dev, (1 + (self.per_area + 1) * area) * cs, cs)
            v = struct.unpack(f"<{len(raw) // 8}Q", raw)
            self.areas += 1
            full = True
            for old, new in zip(v[0::2], v[1::2]):
                if new == 0:
                    full = False
                    if holes:
                        continue
                    break
                self.exceptions.append((old, new))
            if not full:
                break
            area += 1


def mirror_log(dev):
    """The dm-log disk log header and its region bits, or None when the header is not there."""
    b = safe_read(dev, 0, SECTOR)
    if len(b) < 16:
        return None
    magic, version, regions = struct.unpack_from("<IIQ", b, 0)
    return {"magic": magic, "version": version, "nr_regions": regions, "bits_at": 1024}


# ---- VDO -------------------------------------------------------------------------------------------------------------------------

def lz4_block(src, size):
    """An LZ4 block of at most `size` bytes of output."""
    out, i = bytearray(), 0
    while i < len(src):
        tok = src[i]
        i += 1
        n = tok >> 4
        if n == 15:
            while True:
                c = src[i]
                i += 1
                n += c
                if c != 255:
                    break
        out += src[i:i + n]
        i += n
        if i >= len(src) or len(out) >= size:
            break
        back = src[i] | src[i + 1] << 8
        i += 2
        n = (tok & 15) + 4
        if n == 19:
            while True:
                c = src[i]
                i += 1
                n += c
                if c != 255:
                    break
        if not back or back > len(out):
            raise Bad("a bad LZ4 match")
        for _ in range(n):
            out.append(out[-back])
    return bytes(out[:size])


class Vdo:
    """A VDO volume: geometry, super block, and the block map."""

    def __init__(self, dev):
        self.dev = dev
        b = dev.read(0, 4096)
        self.raw = b
        self.zero = not any(b)
        self.formatted = b[:8] == b"dmvdo001"
        self.sb = None
        if not self.formatted:
            return
        ident, major, minor, size, unused, nonce = struct.unpack_from("<IIIQIQ", b, 8)
        g = {"id": ident, "major": major, "minor": minor, "size": size, "unused": unused, "nonce": nonce}
        p = 56
        g["bio_offset"] = 0
        if major >= 5:      # a version after 5 is refused by lvmcheck.py, unless a reader doesn't look
            g["bio_offset"] = 0 if "VDO-151" in getattr(self, "skip", ()) else struct.unpack_from("<Q", b, 56)[0]
            p = 64
        r0, s0, r1, s1, mem, un2, sparse = struct.unpack_from("<IQIQIIB", b, p)
        g.update({"region0": r0, "index_start": s0, "region1": r1, "data_start": s1, "index_mem": mem, "index_unused": un2, "sparse": sparse})
        g["crc_ok"] = struct.unpack_from("<I", b, p + 33)[0] == vdo_crc(b[:p + 33])
        self.geometry = g
        d = self.dev.read((s1 - g["bio_offset"]) * 4096, 4096)
        self.sb_at = (s1 - g["bio_offset"]) * 4096
        if g["bio_offset"]:
            self.dev = Shifted(dev, g["bio_offset"] * 4096)
        names = ("id", "major", "minor", "size", "unused", "volume_major", "volume_minor", "component_major", "component_minor", "state",
                 "complete_recoveries", "read_only_recoveries", "logical_blocks", "physical_blocks", "slab_size", "recovery_journal_size",
                 "slab_journal_blocks", "nonce", "l_id", "l_major", "l_minor", "l_size", "first_free", "last_free", "partition_count")
        sb = dict(zip(names, struct.unpack_from("<IIIQI IIII IQQ QQQQQ Q IIIQ QQB".replace(" ", ""), d, 0)))
        sb["crc_ok"] = struct.unpack_from("<I", d, 434)[0] == vdo_crc(d[:434])
        self.partitions = {}
        order = []
        for i in range(min(sb["partition_count"], 4)):
            pid, off, _, count = struct.unpack_from("<BQQQ", d, 145 + 25 * i)
            self.partitions[pid] = (off, count)
            order.append(str(pid))
        sb["partition_order"] = "".join(order)
        self.raw_sb = d
        sb.update(zip(("journal_start", "logical_blocks_used", "block_map_data_blocks"), struct.unpack_from("<QQQ", d, 265)))
        sb.update(zip(("slab_blocks", "data_blocks", "ref_count_blocks", "slab_journal", "flushing", "blocking", "scrubbing", "first_block",
                       "last_block", "zone_count"), struct.unpack_from("<QQQQQQQQQB", d, 309)))
        sb.update(zip(("flat_page_origin", "flat_page_count", "root_origin", "root_count"), struct.unpack_from("<QQQQ", d, 402)))
        self.sb = sb
        self._pages = {}

    def page(self, pbn):
        """The entries of a block map page, None when it is not a valid one."""
        if pbn not in self._pages:
            b = self.dev.read(pbn * 4096, 4096)
            major, minor, nonce, own = struct.unpack_from("<IIQQ", b, 0)
            ok = major == 4 and minor == 1 and nonce == self.sb["nonce"] and own == pbn and b[32]
            self._pages[pbn] = b if ok else None
        return self._pages[pbn]

    @staticmethod
    def entry(page, slot):
        b0, low = struct.unpack_from("<BI", page, 36 + 5 * slot)
        return (b0 >> 4) << 32 | low, b0 & 15

    def lookup(self, lbn):
        """(physical block, state) of a logical block; None for zeros."""
        leaf, slot = divmod(lbn, 812)
        index, root = divmod(leaf, self.sb["root_count"])
        slots = [slot]
        for _ in range(4):   # the on-disk root is height 4, the leaf height 0
            index, s = divmod(index, 812)
            slots.append(s)
        pbn = self.sb["root_origin"] + root
        for s in reversed(slots):
            page = self.page(pbn)
            if page is None:
                return None
            pbn, state = self.entry(page, s)
            if state == 0:
                return None
        return (pbn, state) if pbn else None

    def pages(self):
        """Every valid block map page: {"root", "interior", "leaf"} lists of page numbers, and all leaf entries [(lbn, pbn, state)]."""
        out = {"root": [], "interior": [], "leaf": []}
        entries = []

        def go(pbn, height, base):
            page = self.page(pbn)
            if page is None:
                return
            out["root" if height == 4 else "leaf" if height == 0 else "interior"].append(pbn)
            for s in range(812):
                p, state = self.entry(page, s)
                if state == 0:
                    continue
                if height == 0:
                    entries.append((base, s, p, state))
                else:
                    go(p, height - 1, base * 812 + s)
        for r in range(self.sb["root_count"]):
            n = len(entries)
            go(self.sb["root_origin"] + r, 4, 0)
            entries[n:] = [((b * self.sb["root_count"] + r) * 812 + s, p, st) for b, s, p, st in entries[n:]]
        return out, entries

    def fragment(self, pbn, slot):
        b = self.dev.read(pbn * 4096, 4096)
        if struct.unpack_from("<II", b, 0) != (1, 0):
            raise Bad(f"block {pbn} is not a compressed block")
        sizes = struct.unpack_from("<14H", b, 8)
        at = 36 + sum(sizes[:slot])
        return lz4_block(b[at:at + sizes[slot]], 4096)

    def slabs(self):
        """[{"counts": bytes of the reference counts}] per slab."""
        n = (self.sb["last_block"] - self.sb["first_block"]) // self.sb["slab_size"] if self.sb["slab_size"] else 0
        return [self.sb["first_block"] + i * self.sb["slab_size"] for i in range(n)]


Stack.THIN, Stack.CACHE, Stack.VDO, Stack.INTEGRITY = ThinMeta, CacheMeta, Vdo, Integrity      # lvmcheck.py puts its own here
