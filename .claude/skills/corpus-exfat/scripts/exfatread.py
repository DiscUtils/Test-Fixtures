#!/usr/bin/env python3
"""The catalog's own exFAT parser and right reader, from the bytes of a raw disk alone (the specification's structures; no exFAT tool, no mount).

Vol        the volume: both boot regions, the FATs, the root's system entries, every directory with its entry sets
check()    what the volume breaks, by the case that has it: [(case, path, what is there)]; a rule without a case is not told
Reader     what a right reader shows: the specification for a valid form, and for a broken one what rules.md section 7 says

    exfatread.py IMG             the volume and its tree, one line each
    exfatread.py IMG --check     the broken rules, one line each; exit 1 when there is one

A disk is read where it holds data only, so a volume of TiB is as quick as a small one. Python 3.10+, standard library only."""
import argparse
import datetime
import os
import struct
import sys
from collections import Counter

EOC, BAD = 0xFFFFFFFF, 0xFFFFFFF7
FORBIDDEN = set(range(1, 32)) | set(map(ord, '"*/:<>?\\|'))
RECOMMENDED = 0xE619D30D                                       # TableChecksum of the recommended up-case table
MAX_DIR = 256 << 20
# a forbidden value of a boot sector field (Region.fields): the case that has it; a field that is not here has none
FIELD_CASE = {"FileSystemName": "EXFAT-CHK-BOOT-021", "MustBeZero": "EXFAT-CHK-BOOT-021", "BootSignature": "EXFAT-CHK-BOOT-021",
              "FileSystemRevision": "EXFAT-CHK-BOOT-026", "FirstClusterOfRootDirectory": "EXFAT-GRD-BOOT-025", "BytesPerSectorShift": "EXFAT-GRD-BOOT-022",
              "SectorsPerClusterShift": "EXFAT-GRD-BOOT-022", "FatLength": "EXFAT-GRD-BOOT-024", "FatOffset": "EXFAT-GRD-BOOT-024",
              "ClusterCount": "EXFAT-GRD-BOOT-023"}
# fields whose value does not keep the layout below from being judged
LAYOUT_SOUND = {"ClusterCount", "FirstClusterOfRootDirectory", "JumpBoot", "FileSystemName", "MustBeZero", "BootSignature", "FileSystemRevision", "VolumeLength"}
# why a set is no file (Set.why): the case that has it
FAULT_CASE = {"set-cut": "EXFAT-GRD-ENTRY-009"}
KINDS = {0x81: "bitmap", 0x82: "upcase", 0x83: "label", 0x85: "file", 0xA0: "guid"}


class Refused(Exception):
    """The volume is not opened."""


class Fault(Exception):
    """A read that fails: an errno name."""


def sum32(data, c=0, skip=()):
    for i, b in enumerate(data):
        if i not in skip:
            c = ((c >> 1) | (c << 31)) + b & 0xFFFFFFFF
    return c


def sum16(data, skip=(2, 3), c=0):
    for i, b in enumerate(data):
        if i not in skip:
            c = ((c >> 1) | (c << 15)) + b & 0xFFFF
    return c


def name_hash(units, up):
    return sum16(b"".join(struct.pack("<H", up[u]) for u in units), ())


def expand(raw):
    """(65536 mappings, faults) of a stored table: a word FFFFh and a count are a run of identity mappings, but as the last word of a full table.
    `faults`: short, run-past, long (words behind the completing one)."""
    w = struct.unpack(f"<{len(raw) // 2}H", raw[:len(raw) // 2 * 2])
    up, faults, i, k = list(range(65536)), set(), 0, 0
    while k < len(w) and i < 65536:
        if w[k] == 0xFFFF and i < 0xFFFF:
            if k + 1 >= len(w):
                break
            i += w[k + 1]
            k += 2
            if i > 65536:
                faults.add("run-past")
        else:
            up[i] = w[k]
            i += 1
            k += 1
    if i < 65536:
        faults.add("short")
    if k < len(w):
        faults.add("long")
    return up, faults


def default_table():
    """The recommended table, expanded."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "upcase", "recommended.bin"), "rb") as f:
        return expand(f.read())[0]


def seconds(stamp):
    """Seconds since 1970 of a timestamp's fields, by the arithmetic of the reference reader's mktime64, which takes an impossible date too."""
    y, mo, d = (stamp >> 25) + 1980, stamp >> 21 & 15, stamp >> 16 & 31
    h, mi, s = stamp >> 11 & 31, stamp >> 5 & 63, (stamp & 31) * 2
    mo -= 2
    if mo <= 0:
        mo += 12
        y -= 1
    return (((y // 4 - y // 100 + y // 400 + 367 * mo // 12 + d + y * 365 - 719499) * 24 + h) * 60 + mi) * 60 + s


def moment(stamp, tenms, offset):
    """Nanoseconds since 1970, UTC. Without a valid offset the local time is given as UTC."""
    s = seconds(stamp) + tenms // 100
    if offset & 0x80:
        o = offset & 0x7F
        s -= (o - 128 if o & 0x40 else o) * 900
    return s * 10 ** 9 + tenms % 100 * 10 ** 7


def real_date(stamp):
    y, mo, d, h, mi, s = (stamp >> 25) + 1980, stamp >> 21 & 15, stamp >> 16 & 31, stamp >> 11 & 31, stamp >> 5 & 63, stamp & 31
    try:
        datetime.date(y, mo, d)
    except ValueError:
        return False
    return h < 24 and mi < 60 and s < 30


def text(units):
    return b"".join(struct.pack("<H", u) for u in units).decode("utf-16-le", "surrogatepass")


def units_of(s):
    b = s.encode("utf-16-le", "surrogatepass")
    return list(struct.unpack(f"<{len(b) // 2}H", b))


class Region:
    """One boot region: `base` its first byte, `ss` the sector size it is laid out with."""
    def __init__(self, vol, base, ss):
        self.vol, self.base, self.ss = vol, base, ss
        self.raw = s = vol.at(base, 12 * ss)
        self.sector = s[:512]
        g = lambda f, o: struct.unpack_from("<" + f, s, o)[0]  # noqa: E731
        self.jump, self.name, self.zero = s[:3], s[3:11], s[11:64]
        self.partition, self.length = g("Q", 64), g("Q", 72)
        self.fat_offset, self.fat_length, self.heap, self.count, self.root, self.serial = (g("I", o) for o in range(80, 104, 4))
        self.revision, self.flags = g("H", 104), g("H", 106)
        self.bss, self.spcs, self.fats, self.drive, self.percent = s[108:113]
        self.reserved, self.code, self.signature = s[113:120], s[120:510], g("H", 510)
        words = struct.unpack(f"<{ss // 4}I", s[11 * ss:])
        self.sum, self.words = sum32(s[:11 * ss], 0, (106, 107, 112)), words
        self.sum_ok = all(w == self.sum for w in words)
        self.extended = [k for k in range(1, 9) if s[(k + 1) * ss - 4:(k + 1) * ss] != b"\0\0\x55\xaa"]
        self.oem = [k for k in range(10) if any(s[9 * ss + 48 * k:9 * ss + 48 * k + 48])]
        self.forbidden = self.fields()

    def fields(self):
        """[(field, what)]: the forbidden values of the boot sector's fields. A shift out of range ends the checks that compute with it."""
        out = []
        no = lambda field, bad, what: out.append((field, what)) if bad else None  # noqa: E731
        no("JumpBoot", self.jump != b"\xeb\x76\x90", self.jump.hex())
        no("FileSystemName", self.name != b"EXFAT   ", self.name.hex())
        no("MustBeZero", any(self.zero), "not zero")
        no("BootSignature", self.signature != 0xAA55, f"{self.signature:04x}")
        no("FileSystemRevision", self.revision >> 8 != 1, f"{self.revision:04x}")
        no("NumberOfFats", self.fats not in (1, 2), self.fats)
        no("FirstClusterOfRootDirectory", not 2 <= self.root <= self.count + 1, self.root)
        no("BytesPerSectorShift", not 9 <= self.bss <= 12, self.bss)
        if self.bss > 12:
            return out
        no("FatLength", self.fat_length < -(-(self.count + 2) * 4 >> self.bss), self.fat_length)
        no("SectorsPerClusterShift", self.spcs > 25 - self.bss, self.spcs)
        no("VolumeLength", self.length < 1 << 20 - self.bss, self.length)
        no("FatOffset", self.fat_offset < 24 or self.heap < self.fat_offset + self.fat_length * self.fats, f"{self.fat_offset}+{self.fat_length}*{self.fats} heap {self.heap}")
        no("ClusterCount", self.count > min(max(0, self.length - self.heap) >> self.spcs, 2 ** 32 - 11), self.count)
        return out

    @property
    def sound(self):
        return self.sum_ok and not self.forbidden


class Set:
    """A primary entry and what follows it: `at` its index in the directory, `raw` the entries' bytes, `off` their places on the disk."""
    def __init__(self, vol, folder, k):
        es = folder.entries
        self.vol, self.at, self.folder = vol, k, folder
        p = es[k]
        self.count = p[1]
        self.found = es[k:k + 1 + self.count]
        self.raw, self.offs = b"".join(self.found), folder.offs[k:k + 1 + self.count]
        beyond = folder.beyond(k + 1 + self.count) if len(self.found) < 1 + self.count else b""
        g = lambda f, o: struct.unpack_from("<" + f, p, o)[0]  # noqa: E731
        self.sum, self.attr, self.res1 = g("H", 2), g("H", 4), g("H", 6)
        self.created, self.modified, self.accessed = g("I", 8), g("I", 12), g("I", 16)
        self.cs = tuple(p[20:22])
        self.zones, self.res2 = tuple(p[22:25]), p[25:32]
        self.sum_right = sum16(self.raw + beyond)
        self.is_dir = bool(self.attr & 0x10)
        types = [e[0] for e in self.found[1:]]
        self.types = types
        s = self.stream = es[k + 1] if len(es) > k + 1 and es[k + 1][0] == 0xC0 and self.count else None
        self.names = 0
        while s is not None and 2 + self.names <= self.count and k + 2 + self.names < len(es) and es[k + 2 + self.names][0] == 0xC1:
            self.names += 1
        stored = b"".join(e[2:] for e in self.found[2:2 + self.names])
        self.stored = list(struct.unpack(f"<{len(stored) // 2}H", stored))
        if s is not None:
            q = lambda f, o: struct.unpack_from("<" + f, s, o)[0]  # noqa: E731
            self.flags, self.length_of_name, self.hash = s[1], s[3], q("H", 4)
            self.valid, self.first, self.size = q("Q", 8), q("I", 20), q("Q", 24)
            self.stream_reserved = s[2:3] + s[6:8] + s[16:20]
        rest = types[1 + self.names:]
        self.extra = rest
        self.fault = self.why()
        n = self.length_of_name if s is not None else 0
        self.units = self.stored[:n]
        self.listed = self.units
        whole = 0 < n <= len(self.stored) and 0 not in self.units
        if not whole:                                          # damage: what the reference reader lists, and does not open
            self.listed = self.stored[:self.stored.index(0)] if 0 in self.stored else self.stored
        self.opens = whole and self.hash == name_hash(self.units, vol.up) if s is not None else False
        self.alloc = None

    def why(self):
        """What makes the set no file for a reader, or None; a word, FAULT_CASE names its case."""
        if self.count < 2:
            return "short"
        if len(self.types) < self.count or any(t == 0 or t & 0x40 == 0 for t in self.types):
            return "set-cut"
        if self.stream is None:
            return "no-stream"
        if any(not t & 0x80 for t in self.types):
            return "not-secondary"
        benign = [n for n, t in enumerate(self.types) if t & 0x20]
        later = [n for n, t in enumerate(self.types) if t in (0xC0, 0xC1) and n > 0]
        if benign and later and benign[0] < later[-1]:
            return "benign-first"
        if any(t not in (0xC0, 0xC1) and not t & 0x20 for t in self.types) or 0xC0 in self.types[1:]:
            return "critical"                                  # a type this revision does not know: valid, and not shown (8.2)
        return None


class Folder:
    """A directory's entries, up to the end of its allocation. `end`: the index of the first 00h entry, or None."""
    def __init__(self, vol, path, runs, limit, spot=None, up=None):
        self.vol, self.path, self.runs, self.spot, self.up = vol, path, runs, spot, up
        self.entries, self.offs, self.sets, self.clusters_read = [], [], [], 0
        cs = vol.cluster
        self.end, self.cut = None, False
        for start, n in runs:
            for c in range(start, start + n):
                if self.clusters_read >= limit:
                    return
                o = vol.place(c)
                self.cut = self.cut or vol.lacking(o, cs)
                b = vol.at(o, cs)
                self.clusters_read += 1
                if self.end is not None and not any(b):
                    continue
                for i in range(0, cs, 32):
                    if self.end is None and b[i] == 0:
                        self.end = len(self.entries)
                    self.entries.append(b[i:i + 32])
                    self.offs.append(o + i)

    def beyond(self, upto):
        """The bytes that lie on the disk behind the last entry, for a set that claims more entries than the directory has."""
        n = upto - len(self.entries)
        return self.vol.at(self.offs[-1] + 32, 32 * n) if n > 0 and self.offs else b""

    def live(self):
        """The indexes of the entries before the end marker."""
        return range(len(self.entries) if self.end is None else self.end)


class Vol:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0))
        self.bytes = os.lseek(self.fd, 0, os.SEEK_END)
        self.default = default_table()
        self.up = self.default
        s = self.at(0, 512)
        self.main = Region(self, 0, 1 << s[108] if 9 <= s[108] <= 12 else 512)
        self.backup = Region(self, 12 * self.main.ss, self.main.ss)
        if not self.main.sound and not self.backup.sound:      # the main sector may be gone: each size's backup is looked for
            for ss in (512, 1024, 2048, 4096):
                r = Region(self, 12 * ss, ss)
                if r.sound and r.bss == ss.bit_length() - 1:
                    self.backup = r
                    if not 9 <= self.main.bss <= 12:
                        self.main = Region(self, 0, ss)
                    break
        self.boot = self.main if self.main.sound or not self.backup.sound else self.backup
        self.refusal = None if self.main.sound or self.backup.sound else \
            "boot: " + ", ".join(sorted({r for r, _ in self.main.forbidden + self.backup.forbidden}) or ["both checksums"])
        b = self.boot
        self.ss, self.usable = 1 << b.bss if 9 <= b.bss <= 12 else 512, 9 <= b.bss <= 12 and b.spcs <= 25 - b.bss
        self.cluster = self.ss << b.spcs if self.usable else 0
        flags = self.main.flags if self.boot is self.main else 0
        self.active = flags & 1 if b.fats == 2 else 0
        self.folders, self.bitmaps, self.upcase, self.labels, self.guids = {}, [], None, [], []
        self.upcases, self.table, self.table_faults, self.why_default = [], b"", set(), None
        self.root_why = None
        if self.usable and 2 <= b.root <= b.count + 1:
            self.open()

    def __del__(self):
        try:
            os.close(self.fd)
        except (OSError, AttributeError):
            pass

    # ---- bytes
    def at(self, off, n):
        out = b""
        if hasattr(os, "pread"):
            while len(out) < n:
                b = os.pread(self.fd, n - len(out), off + len(out))
                if not b:
                    break
                out += b
        else:
            os.lseek(self.fd, off, os.SEEK_SET)
            while len(out) < n and (b := os.read(self.fd, n - len(out))):
                out += b
        return out + bytes(n - len(out))

    def lacking(self, off, n):
        """Whether the image ends before the range does: at() pads with zeros what is not there."""
        return off + n > self.bytes

    def data(self, off, n):
        """The parts of a range that hold data, as (offset, length): a hole is all zeros."""
        end = min(off + n, self.bytes)
        while off < end:
            if hasattr(os, "SEEK_DATA"):
                try:
                    off = max(off, os.lseek(self.fd, off, os.SEEK_DATA))
                    stop = min(end, os.lseek(self.fd, off, os.SEEK_HOLE))
                except OSError:
                    return
                if off >= end:
                    return
            else:
                stop = end
            while off < stop:
                k = min(1 << 20, stop - off)
                yield off, k
                off += k

    # ---- clusters
    def place(self, c):
        return (self.boot.heap << self.boot.bss) + (c - 2) * self.cluster

    def fat_place(self, c, fat=None):
        return (self.boot.fat_offset + (self.active if fat is None else fat) * self.boot.fat_length << self.boot.bss) + 4 * c

    def fat(self, c, fat=None):
        return struct.unpack("<I", self.at(self.fat_place(c, fat), 4))[0]

    def inside(self, c):
        return 2 <= c <= self.boot.count + 1

    def chain(self, first, most=None):
        """(runs, how it ends): end, mark (FFFFFFF8h to FFFFFFFEh), bad, value (0, 1 or outside), loop, or more: `most` clusters were read and it goes on."""
        runs, seen, c, n = [], [], first, 0
        while True:
            if not self.inside(c):
                return runs, "value"
            if any(a <= c < a + k for a, k in runs):
                return runs, "loop"
            if runs and runs[-1][0] + runs[-1][1] == c:
                runs[-1] = (runs[-1][0], runs[-1][1] + 1)
            else:
                runs.append((c, 1))
            n += 1
            v = self.fat(c)
            if v >= BAD:
                return runs, "bad" if v == BAD else "end" if v == EOC else "mark"
            if most is not None and n >= most:
                return runs, "more"
            c = v

    def clusters(self, n):
        return -(-n // self.cluster)

    def space(self, first, flags, size):
        """(runs, how it ends) of what a stream entry allocates."""
        if not size and not first:
            return [], "none"
        if not self.inside(first):
            return [], "first"
        if flags & 2:
            n = self.clusters(size)
            k = min(n, self.boot.count + 2 - first)
            return [(first, k)] if k else [], "run" if k == n else "past"
        return self.chain(first)

    def cut(self, runs, n):
        out = []
        for a, k in runs:
            if n <= 0:
                break
            out.append((a, min(k, n)))
            n -= k
        return out

    # ---- the tree
    def open(self):
        runs, how = self.chain(self.boot.root)
        root = self.root = Folder(self, "/", runs, MAX_DIR // self.cluster or 1)
        root.how = how
        if how in ("loop", "value", "bad"):
            self.root_why = how
        for k in root.live():
            e = root.entries[k]
            if e[0] == 0x81:
                self.bitmaps.append((k, e))
            elif e[0] == 0x82:
                self.upcases.append((k, e))
            elif e[0] == 0x83:
                self.labels.append((k, e))
            elif e[0] == 0xA0:
                self.guids.append((k, e))
        want = [b for b in self.bitmaps if b[1][1] & 1 == self.active] or []
        self.bitmap = want[0] if want else None
        self.bits, self.bit_runs, self.bit_how = b"", [], None
        if self.bitmap:
            first, size = struct.unpack_from("<IQ", self.bitmap[1], 20)
            self.bit_first, self.bit_size = first, size
            self.bit_runs, self.bit_how = self.chain(first) if self.inside(first) else ([], "first")
            self.bit_need = -(-self.boot.count // 8)
            if self.bit_how == "end" and sum(n for _, n in self.bit_runs) < self.clusters(size):   # a short chain: the run, as the reference reader
                self.bit_how = "short"
                self.bit_runs = [(first, min(self.clusters(size), self.boot.count + 2 - first))]
        if self.upcases:
            self.upcase = self.upcases[0]
            self.read_table()
        else:
            self.why_default = "no-entry"
        self.scan(root, None, {self.boot.root: "/"}, set())

    def read_table(self):
        e = self.upcase[1]
        self.table_sum, = struct.unpack_from("<I", e, 4)
        self.table_first, self.table_size = struct.unpack_from("<IQ", e, 20)
        self.table_runs, self.table_how = self.chain(self.table_first) if self.inside(self.table_first) else ([], "first")
        size = self.table_size
        if self.table_how == "first":
            self.why_default = "first-cluster"
        elif not size:
            self.why_default = "no-length"
            self.table_right = self.table_sum == 0
        elif size > sum(n for _, n in self.table_runs) * self.cluster or size > 1 << 20:
            self.why_default = "size"
        else:
            self.table = b"".join(self.at(self.place(a), k * self.cluster) for a, k in self.table_runs)[:size]
            up, self.table_faults = expand(self.table)
            self.table_right = sum32(self.table) == self.table_sum
            if size % 2:
                self.why_default = "size"
            elif not self.table_right:
                self.why_default = "checksum"
            elif "short" in self.table_faults:
                self.why_default = "short-table"
            else:
                self.up = up

    def scan(self, folder, spot, above, spots):
        """The sets of a directory and, below it, of each directory that is not one of those above it."""
        todo = [(folder, above, spots)]
        while todo:
            folder, above, spots = todo.pop()
            self.folders[folder.path] = folder
            taken = Counter()
            k = 0
            for k in folder.live():
                if folder.entries[k][0] != 0x85:
                    continue
                s = Set(self, folder, k)
                folder.sets.append(s)
                if s.stream is None:
                    s.path = None
                    continue
                name = text(s.listed).encode("utf-8", "replace").decode("utf-8")
                p = folder.path.rstrip("/") + "/" + name.replace("/", "\u2215")
                taken[p] += 1
                s.path = p if taken[p] == 1 and name else f"{p}~{k}"     # a second set of the name, or one without a name
                s.runs, s.how = self.space(s.first, s.flags, s.size)
                s.have = sum(n for _, n in s.runs)
                s.need = self.clusters(s.size)
                if s.is_dir and not s.fault:
                    s.loops = s.first in above
                    s.folder_of = None
                    if s.runs and not s.loops and s.size:
                        f = Folder(self, s.path, s.runs, min(s.have, MAX_DIR // self.cluster or 1), up=folder)
                        f.set = s
                        s.folder_of = f
                        todo.append((f, {**above, s.first: s.path}, spots | {s.offs[0]}))

    def sets(self):
        for f in self.folders.values():
            yield from f.sets

    # ---- allocation
    def bit_bytes(self, first, n):
        """Bytes first to first + n - 1 of the bitmap."""
        out, pos = b"", 0
        for a, k in self.bit_runs:
            size = k * self.cluster
            lo, hi = max(first, pos), min(first + n, pos + size)
            if lo < hi:
                out += self.at(self.place(a) + lo - pos, hi - lo)
            pos += size
        return out.ljust(n, b"\0")

    def used(self):
        """How many of the volume's clusters the bitmap marks."""
        n, total, pos = self.boot.count, 0, 0
        for a, k in self.bit_runs:
            base, size = self.place(a), k * self.cluster
            for off, length in self.data(base, size):
                i = pos + off - base
                if i * 8 >= n:
                    break
                b = bytearray(self.at(off, min(length, -(-n // 8) - i)))
                if (i + len(b)) * 8 > n:
                    b[-1] &= (1 << n % 8) - 1
                total += int.from_bytes(b, "little").bit_count()
            pos += size
        return total

    def marked(self, a, k):
        """The first cluster of the run whose bit is clear, or None."""
        i, end = a - 2, a - 2 + k
        while i < end:
            first, n = i // 8, min(1 << 20, (end - 1) // 8 - i // 8 + 1)
            b = bytearray(self.bit_bytes(first, n))
            lead, last = i - first * 8, min(end, (first + n) * 8) - first * 8
            b[0] |= (1 << lead) - 1
            if last % 8:
                b[-1] |= 0xFF & ~((1 << last % 8) - 1)
            if b.strip(b"\xff"):
                j = next(x for x, v in enumerate(b) if v != 0xFF)
                bit = next(x for x in range(8) if not b[j] >> x & 1)
                return first * 8 + j * 8 + bit + 2
            i = (first + n) * 8
        return None

    # ---- the rules
    def check(self):
        out = []
        m, bk = self.main, self.backup
        add = lambda rule, path="/", what="": out.append((rule, path, str(what)))  # noqa: E731
        both = {r for r, _ in m.forbidden} & {r for r, _ in bk.forbidden}
        for r, what in m.forbidden:
            # a FatOffset + FatLength * NumberOfFats that passes 32 bits is the case of the wrap, not that of a heap over the FAT
            if r == "FatOffset" and m.fat_offset + m.fat_length * m.fats >= 1 << 32:
                add("EXFAT-GRD-BOOT-033", what=what)
            elif r in FIELD_CASE:
                add(FIELD_CASE[r], what=what)
        if not m.sum_ok:
            add("EXFAT-DMG-BOOT-028", what=f"{m.words[0]:08x} for {m.sum:08x}")
            if not bk.sum_ok:
                add("EXFAT-CHK-BOOT-030")
        for k in m.extended if m.sum_ok else ():
            add("EXFAT-VAL-BOOT-031", what=k)
        if m.fats == 1 and m.flags & 1 and m.sum_ok:
            add("EXFAT-GRD-BOOT-027")
        if self.boot.length and self.bytes < self.boot.length * self.ss:   # a cut-off image; at() pads what is not there with zeros
            add("EXFAT-DMG-BOOT-034", what=f"the image ends at byte {self.bytes}, VolumeLength {self.boot.length} sectors of {self.ss}")
        if self.refusal and both - LAYOUT_SOUND or not self.usable or not self.folders:
            return out                                         # the layout is not to be trusted: nothing below it is judged
        self.check_root(add)
        self.check_sets(add)
        self.check_space(add)
        return list(dict.fromkeys(out))

    def check_root(self, add):
        root = self.root
        how = root.how
        if how == "loop":
            add("EXFAT-GRD-CHAIN-013")
        elif how == "value":
            add("EXFAT-GRD-CHAIN-015")
        elif how == "bad":
            add("EXFAT-DMG-CHAIN-016")
        if self.bitmap:
            if self.bit_how == "first" or self.bit_first + self.clusters(self.bit_size) > self.boot.count + 2 and self.bit_how == "short":
                add("EXFAT-GRD-BITMAP-007", what=self.bit_first)
        for k, e in self.upcases[1:]:
            add("EXFAT-VAL-UPCASE-014", what=k)
        tables = [(self.table, self.table_faults, self.table_size)] if self.upcase else []
        for k, e in self.upcases[1:]:
            first, size = struct.unpack_from("<IQ", e, 20)
            if self.inside(first) and size <= 1 << 17:
                t = b"".join(self.at(self.place(a), n * self.cluster) for a, n in self.chain(first)[0])[:size]
                tables.append((t, expand(t)[1], size))
        for t, faults, size in tables:
            if self.why_default == "first-cluster" and t is self.table:
                continue
            if not size or "short" in faults:
                add("EXFAT-VAL-UPCASE-009")
            if "run-past" in faults:
                add("EXFAT-GRD-UPCASE-010")
            up = expand(t)[0] if size else None
            if up is None or any(up[i] != (i - 32 if 97 <= i <= 122 else i) for i in range(128)) and t:
                add("EXFAT-VAL-UPCASE-011")
            if not size:
                add("EXFAT-GRD-UPCASE-012")
        if self.upcase:
            if self.table_how == "first":
                add("EXFAT-GRD-UPCASE-013", what=self.table_first)
                add("EXFAT-CHK-UPCASE-008")
            elif self.table_size % 2 or self.table_size > 131072 or self.table_size > sum(n for _, n in self.table_runs) * self.cluster:
                add("EXFAT-GRD-UPCASE-015", what=self.table_size)
                if self.table_size > sum(n for _, n in self.table_runs) * self.cluster:
                    add("EXFAT-CHK-UPCASE-008")
            if self.table and not self.table_right:
                add("EXFAT-CHK-UPCASE-008", what=f"{self.table_sum:08x}")
        for k, e in self.labels[1:]:
            add("EXFAT-VAL-LABEL-012", what=k)
        for k, e in self.labels:
            if e[1] > 11:
                add("EXFAT-DMG-LABEL-013", what=e[1])
        for k, e in self.guids:
            if sum16(b"".join(root.entries[k:k + 1 + e[1]])) != struct.unpack_from("<H", e, 2)[0]:
                add("EXFAT-CHK-ENTRY-008")
            if e[1]:
                if any(x[0] & 0xC0 != 0xC0 for x in root.entries[k + 1:k + 1 + e[1]]):
                    add("EXFAT-GRD-ENTRY-009")

    def check_sets(self, add):
        for f in self.folders.values():
            here = f.path
            if f.end is not None:
                for k in range(f.end + 1, len(f.entries)):
                    if f.entries[k][0]:
                        add("EXFAT-DMG-DIR-017", here, k)
                        break
            owned = set()
            for k in f.live():
                e = f.entries[k]
                t = e[0]
                if t == 0x80:
                    add("EXFAT-CHK-ENTRY-011", here, k)
                elif t & 0xC0 == 0x80:
                    owned |= set(range(k + 1, k + 1 + e[1])) if t in (0x85, 0xA0) or t & 0x20 else set()
                    if not t & 0x20 and t not in KINDS and here == "/":
                        add("EXFAT-CHK-DIR-019", here, f"{t:02x} at {k}")
                    if t & 0x20 and t != 0xA0 and any(x[0] & 0xC0 != 0xC0 for x in f.entries[k + 1:k + 1 + e[1]]):
                        add("EXFAT-GRD-ENTRY-009", here, k)
                elif t & 0xC0 == 0xC0 and k not in owned:
                    add("EXFAT-DMG-ENTRY-010", here, k)
            names = {}
            for s in f.sets:
                p = s.path or f"{here} entry {s.at}"
                if s.fault in FAULT_CASE:
                    add(FAULT_CASE[s.fault], p)
                if s.sum != s.sum_right:
                    add("EXFAT-CHK-ENTRY-008", p, f"{s.sum:04x} for {s.sum_right:04x}")
                for stamp in (s.created, s.modified, s.accessed):
                    if not real_date(stamp):
                        add("EXFAT-VAL-TIME-009", p, f"{stamp:08x}")
                if max(s.cs) > 199:
                    add("EXFAT-VAL-TIME-008", p, s.cs)
                if s.stream is None:
                    continue
                if s.length_of_name == 0:
                    add("EXFAT-GRD-NAME-011", p)
                elif len(s.stored) < s.length_of_name:
                    add("EXFAT-GRD-NAME-012", p)
                else:
                    if FORBIDDEN & set(s.units):
                        add("EXFAT-VAL-NAME-013", p)
                    if text(s.units) in (".", ".."):
                        add("EXFAT-GRD-NAME-014", p)
                    if not s.fault:
                        key = tuple(self.up[u] for u in s.units)
                        if key in names:
                            add("EXFAT-DMG-NAME-015", p)
                        names[key] = p
                for e in s.found[1:]:
                    if e[0] == 0xE1:
                        first, size = struct.unpack_from("<IQ", e, 20)
                        if size and not self.inside(first):
                            add("EXFAT-GRD-ENTRY-012", p, first)
                self.check_stream(add, s, p)

    def check_stream(self, add, s, p):
        if s.valid > s.size and not s.is_dir:
            add("EXFAT-GRD-FILE-007" if s.valid >= 1 << 63 else "EXFAT-VAL-FILE-006", p, s.valid)
        if s.flags & 2 and not s.size:
            add("EXFAT-GRD-FILE-009", p)
        if s.size and s.how == "first":
            add("EXFAT-GRD-DIR-018" if s.is_dir else "EXFAT-GRD-CHAIN-017", p, s.first)
        if s.how == "past":
            add("EXFAT-GRD-CHAIN-018", p)
        if s.how == "first" and s.size and s.flags & 2 and not s.is_dir and s.first + s.need > self.boot.count + 2:
            add("EXFAT-GRD-CHAIN-018", p)
        if not s.is_dir:
            if s.size > self.boot.count * self.cluster:
                add("EXFAT-GRD-FILE-008", p, s.size)
            if s.how in ("end", "mark") and s.have < s.need:
                add("EXFAT-DMG-CHAIN-011", p)
        elif s.how != "first":
            if s.size > MAX_DIR:
                add("EXFAT-GRD-DIR-016", p, s.size)
            if s.size % self.cluster or s.have * self.cluster != s.size or s.how == "loop":
                add("EXFAT-GRD-DIR-015", p, f"{s.size} for {s.have} clusters")
            if s.size and getattr(s, "loops", False):
                add("EXFAT-GRD-DIR-014", p)
        for how, rule in (("bad", "EXFAT-DMG-CHAIN-016"), ("value", "EXFAT-GRD-CHAIN-020"),
                          ("loop", "EXFAT-GRD-CHAIN-013" if s.is_dir else "EXFAT-GRD-CHAIN-012")):
            if s.how == how:
                add(rule, p)

    def owners(self):
        """[(first cluster, clusters, whose)] of every allocation: files, directories, vendor entries, the bitmaps, the tables, the root."""
        out = [(a, n, "/") for a, n in self.root.runs]
        out += [(a, n, "up-case table") for a, n in (self.table_runs if self.upcase else [])]
        for k, e in self.bitmaps:
            first = struct.unpack_from("<I", e, 20)[0]
            runs = self.bit_runs if (k, e) == self.bitmap else self.chain(first)[0] if self.inside(first) else []
            out += [(a, n, f"bitmap at {k}") for a, n in runs]
        for k, e in self.upcases[1:]:
            first = struct.unpack_from("<I", e, 20)[0]
            out += [(a, n, f"up-case table at {k}") for a, n in (self.chain(first)[0] if self.inside(first) else [])]
        for s in self.sets():
            if s.stream is None or s.fault and s.fault != "critical":
                continue
            out += [(a, n, s.path) for a, n in s.runs]
            for e in s.found[1:]:
                if e[0] == 0xE1:
                    first, size = struct.unpack_from("<IQ", e, 20)
                    out += [(a, n, s.path + " vendor") for a, n in self.space(first, e[1], size)[0]]
        return sorted(out)

    def check_space(self, add):
        last = (0, 0, None)
        for a, n, who in self.owners():
            if a < last[0] + last[1]:
                add("EXFAT-DMG-CHAIN-019", who if who.startswith("/") else "/", f"{a} is also {last[2]}'s")
            if a + n > last[0] + last[1]:
                last = (a, n, who)
            if self.bitmap and self.bit_runs and not who.startswith("bitmap"):
                free = self.marked(a, n)
                if free is not None:
                    add("EXFAT-DMG-BITMAP-008", who if who.startswith("/") else "/", f"{free} of {who}")


# ---- the right reader

class Reader:
    """What a right reader shows. For a broken form that is what rules.md section 7 says: refused for the boot sector, else what the reference reader reads."""
    def __init__(self, vol):
        self.v = v = vol
        self.why = self.refuses()
        if self.why:
            return
        self.label = self.volume_label()
        self.guid = self.volume_guid()
        self.free = v.boot.count - v.used() - (v.marked(v.boot.root, 1) is not None)   # the reference reader marks the root's first cluster in memory

    def refuses(self):
        v = self.v
        if v.refusal:
            return v.refusal
        if v.root_why:
            return f"the root's chain: {v.root_why}"
        if not v.bitmap or v.bit_how in ("first", "value", "bad", "loop") or v.bit_size < v.bit_need:
            return "no allocation bitmap"
        if v.why_default == "first-cluster" or v.why_default == "size" and not v.table_size % 2:
            return "the up-case table cannot be read"
        return None

    def volume_label(self):
        """The text, None for no label; Fault for an entry that says more than the field holds."""
        if not self.v.labels:
            return None
        e = self.v.labels[0][1]
        if e[1] > 11:
            return Fault("EIO")
        u = list(struct.unpack("<11H", e[2:24])[:e[1]])
        if 0 in u:
            u = u[:u.index(0)]
        return text(u) or None

    def volume_guid(self):
        for k, e in self.v.guids[:1]:
            if e[6:22] != bytes(16) and sum16(b"".join(self.v.root.entries[k:k + 1 + e[1]])) == struct.unpack_from("<H", e, 2)[0]:
                a, b, c = struct.unpack("<IHH", e[6:14])
                return f"{a:08x}-{b:04x}-{c:04x}-{e[14:16].hex()}-{e[16:22].hex()}"
        return None

    def children(self, folder):
        """[Set] that the directory lists, in the order of the disk. Fault when it cannot be read."""
        f = folder
        if f.cut:
            raise Fault("EIO")
        s = getattr(f, "set", None)
        if s is not None:
            if s.size > MAX_DIR:
                raise Fault("EIO")
            if f.end is None or f.end >= s.need * (self.v.cluster // 32):     # no end marker within the size
                if s.have < s.need or s.have > s.need or s.how not in ("end", "mark", "run"):
                    raise Fault("EIO")
        return [x for x in f.sets if not x.fault and x.listed]

    def folder_of(self, s):
        """The directory's Folder, None for an empty one; Fault for one that leads back to a directory above it."""
        if s.loops:
            raise Fault("ELOOP")
        return s.folder_of

    def lookup(self, folder, name):
        """The set that opens by this name, or None: the volume's own table decides what is the same name."""
        up = self.v.up
        key = [up[u] for u in units_of(name)]
        for s in self.children(folder):
            if s.opens and [up[u] for u in s.units] == key:
                return s
        return None

    def size(self, s):
        return 0 if s.how == "first" else s.size

    def pieces(self, s):
        """[(disk offset or None for zeros, length)] of a file's content. Fault when a part of it cannot be reached."""
        v, size = self.v, self.size(s)
        if s.size > 1 << 62 or s.valid > 1 << 62:
            raise Fault("EIO")
        valid = min(s.valid, size)
        runs, have = s.runs, s.have
        if s.how == "loop":                                    # the reference reader goes round as often as the size asks
            order = [c for a, n in runs for c in range(a, a + n)]
            back = order.index(v.fat(order[-1]))
            while len(order) < s.need:
                order.append(order[back + (len(order) - back) % (have - back)])
            runs, have = [(c, 1) for c in order], len(order)
        if have * v.cluster < valid:
            raise Fault("EIO")
        out, left = [], valid
        for a, n in runs:
            k = min(left, n * v.cluster)
            if k <= 0:
                break
            if v.lacking(v.place(a), k):
                raise Fault("EIO")
            out.append((v.place(a), k))
            left -= k
        return out + ([(None, size - valid)] if size > valid else [])

    def times(self, s):
        return {"btime": moment(s.created, s.cs[0], s.zones[0]), "mtime": moment(s.modified, s.cs[1], s.zones[1]), "atime": moment(s.accessed, 0, s.zones[2])}

    def walk(self):
        """(path, set, Fault or None) of every object below the root."""
        todo = [("", self.v.root, frozenset())]
        while todo:
            at, folder, spots = todo.pop()
            for s in self.children(folder):
                p = f"{at}/{text(s.listed)}"
                if not s.opens:
                    yield p, s, Fault("ENOENT")
                    continue
                if not s.is_dir:
                    yield p, s, None
                    continue
                try:
                    if s.loops and s.offs[0] not in spots:     # one round is shown: the entry is met for the first time on this path
                        yield p, s, None
                        todo.append((p, self.v.folders[next(q for q, f in self.v.folders.items() if f.runs and f.runs[0][0] == s.first)], spots | {s.offs[0]}))
                        continue
                    f = self.folder_of(s)
                    if f is not None:
                        self.children(f)
                    yield p, s, None
                    if f is not None:
                        todo.append((p, f, spots | {s.offs[0]}))
                except Fault as e:
                    yield p, s, e


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    v = Vol(a.image)
    if a.check:
        found = v.check()
        for x in found:
            print(*x, sep="\t")
        return 1 if found else 0
    r = Reader(v)
    if r.why:
        print("refused:", r.why)
        return 1
    print(f"label {r.label!r} guid {r.guid} serial {v.boot.serial:08x} cluster {v.cluster} clusters {v.boot.count} free {r.free}")
    for p, s, fault in r.walk():
        what = f"fails {fault}" if fault else "dir" if s.is_dir else f"file {r.size(s)}"
        print(f"{p}\t{what}\t{'nofat' if s.flags & 2 else 'chain'} {s.runs[:8]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
