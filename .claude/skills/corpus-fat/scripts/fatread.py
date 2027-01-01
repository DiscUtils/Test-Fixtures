#!/usr/bin/env python3
"""A plain FAT reader that does what linux v7.3 fs/fat does, and the same reader with one mistake: whether an image shows a careless reader's mistake
is measured by reading it with both (wrongreaders.py). Right follows fs/fat (inode.c fat_fill_super, fat_read_bpb, fat_fill_inode; cache.c
fat_get_cluster, fat_bmap; fatent.c; dir.c __fat_readdir, fat_parse_long, fat_parse_short, fat_search_long; misc.c fat_time_fat2unix);
against-linux.py holds its results against every stored view. The label, which that driver does not read, is the root's
label entry alone, as fatlabel, mlabel and blkid have it (labels.py).

    fatread.py IMG [OPTIONS] [MISTAKE...]    print what the reader shows (OPTIONS: mount options, `-t msdos` as `msdos`)

A mistake is a word of MISTAKES; `self.m` holds the ones in force. Python 3.9+, standard library only."""
import hashlib
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fatvol import FLOPPY, checksum, num, slot_units  # noqa: E402

RO, HIDDEN, SYS, VOLUME, DIR, ARCH, EXT = 1, 2, 4, 8, 16, 32, 15
DAYS = [0, 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 0, 0, 0]   # misc.c days_in_year
DEVICES = {b"CON", b"PRN", b"AUX", b"NUL", *(b"COM%d" % i for i in range(1, 10)), *(b"LPT%d" % i for i in range(1, 10))}
LIMIT = 1 << 26       # bytes of one file that are hashed one by one; what lies behind is hashed by its parts


class Refused(Exception):
    pass


class Eio(Exception):
    pass


class Endless(Exception):
    """A reader that does not come back."""


MISTAKES = {}
# the bytes from 0x80 on for which nls_cp936.c, nls_cp949.c and nls_cp950.c have no table of second bytes
NO_LEAD = {"cp936": {0x80, 0xFF}, "cp949": {0x80, 0xC9, 0xFE, 0xFF}, "cp950": {*range(0x80, 0xA1), 0xC7, 0xC8, *range(0xFA, 0x100)}}


def mistake(name, text):
    MISTAKES[name] = text
    return name


class Reader:
    lax = False               # True: without the right reader's checks of the layout and of the root's chain, for a mistake that ran into one (siblings.py)
    keep = False              # True: a file's bytes are kept beside their hash (make-designs.py)

    def __init__(self, img, opts="", mistakes=()):
        self.f = open(img, "rb")
        self.f.seek(0, 2)
        self.disk = self.f.tell()
        self.m = set(mistakes)
        unknown = self.m - set(MISTAKES)
        if unknown:
            raise ValueError(f"no such mistake: {', '.join(sorted(unknown))}")
        self.options(opts)
        self.cache = {}

    def options(self, opts):
        """Mount options, as a list or in one text; `msdos` stands for that driver."""
        words = [o for o in (opts.split(",") if isinstance(opts, str) else opts) if o]
        self.o = {k: (v if _ else True) for k, _, v in (w.partition("=") for w in words)}
        self.vfat = "msdos" not in self.o
        self.utf8 = str(self.o.get("utf8", "0")) in ("True", "1", "true", "yes") and "uni_xlate" not in self.o
        self.codepage = "cp" + str(self.o.get("codepage", "437"))
        self.charset = self.o.get("iocharset", "iso8859-1")
        self.shortname = self.o.get("shortname", "mixed")

    @classmethod
    def names(cls, opts):
        """A reader without a disk: its options, for the names and times of entries that a caller has (phase2.py's oracle)."""
        r = cls.__new__(cls)
        r.m, r.fat32, r.cache = set(), False, {}
        r.options(opts)
        return r

    def has(self, *names):
        for n in names:
            if n not in MISTAKES:
                raise KeyError(n)
        return any(n in self.m for n in names)

    def rd(self, off, n):
        if off < 0 or off >= self.disk:
            return b""
        self.f.seek(off)
        return self.f.read(n)

    # ---- the volume
    def mount(self):
        b = self.rd(0, 512)
        if len(b) < 512:
            if self.has("short-disk-zeros"):
                b = b.ljust(512, b"\0")
            else:
                raise Refused("no boot sector")
        w = lambda o, n: num(b[o:o + n])  # noqa: E731
        if self.has("backup-boot-read") and not w(22, 2) and 0 < w(50, 2) < w(14, 2):
            b = self.rd(w(50, 2) * w(11, 2), 512)
        if self.has("mbr-first") and any(b[446:462]) and b[446] in (0, 0x80) and b[450] in (1, 4, 6, 0xB, 0xC, 0xE):
            raise Refused("a partition table")
        if self.has("no-bpb-refused") and not any(b[11:28]):
            raise Refused("no BPB")
        ss, spc, rsvd, fats, ents, t16, media, len16 = w(11, 2), w(13, 1), w(14, 2), w(16, 1), w(17, 2), w(19, 2), w(21, 1), w(22, 2)
        t32, len32 = w(32, 4), w(36, 4)
        pow2 = lambda x: x > 0 and not x & (x - 1)  # noqa: E731
        why = ("reserved" if not rsvd and not self.has("reserved-any") else "fats" if not fats and not self.has("fats-any") else
               "media" if not (media == 0xF0 or media >= 0xF8) and not self.has("media-any") else
               "sector size" if not (pow2(ss) and 512 <= ss <= 4096) and not self.has("sector-any") else
               "cluster size" if not pow2(spc) and not self.has("cluster-any") else
               "no FAT" if not len16 and not len32 and not self.has("fatlen-any") else None)
        static = False
        if why and "dos1xfloppy" in self.o and (b[0] == 0xEB and b[2] == 0x90 or b[0] == 0xE9) and not any(b[11:28]) and self.disk // 512 in FLOPPY:
            spc, ents, len16 = FLOPPY[self.disk // 512]
            ss, rsvd, fats, t16, why, static = 512, 1, 2, self.disk // 512, None, True
            if self.has("no-bpb-as-160k", "no-bpb-as-320k"):
                spc, ents, len16 = FLOPPY[320 if self.has("no-bpb-as-160k") else 640]
        if self.has("dos1x-any-size") and not any(b[11:28]):
            spc, ents, len16 = FLOPPY[max(k for k in FLOPPY if k <= self.disk // 512)]
            ss, rsvd, fats, t16, why = 512, 1, 2, max(k for k in FLOPPY if k <= self.disk // 512), None
        if self.has("jump-eb-only") and not (b[0] == 0xEB and b[2] == 0x90):
            why = why or "jump"
        if self.has("jump-known-only") and not (b[0] == 0xEB and b[2] == 0x90 or b[0] == 0xE9):
            why = why or "jump"
        if self.has("needs-55aa") and self.rd(510, 2) != b"\x55\xaa":
            why = why or "no 55 aa at 510"
        if self.has("needs-55aa-at-sector-end") and ss and self.rd(ss - 2, 2) != b"\x55\xaa":
            why = why or "no 55 aa at the sector's end"
        if self.has("oem-known-only") and b[3:8] not in (b"mkfs.", b"MSDOS", b"MSWIN"):
            why = why or "OEM name"
        fat32 = not len16
        for name, wrong in (("jump-3c-only", b[:3] != b"\xeb\x3c\x90"), ("oem-ms-only", b[3:8] not in (b"MSDOS", b"MSWIN")), ("fatlen-16-only", fat32), ("backup-6-only", fat32 and w(50, 2) != 6),
                            ("total-both-refused", t16 and t32), ("reserved-bytes-checked", fat32 and any(b[52:64])), ("flags-reserved-checked", fat32 and w(40, 2) & ~0x8F), ("info-zero-refused", fat32 and not w(48, 2))):
            if self.has(name) and wrong:
                why = why or name
        if self.has("media-f8-only") and media != 0xF8:
            why = why or "media"
        if self.has("media-matches-fat0"):
            at = rsvd * ss
            if self.rd(at, 1) != bytes([media]):
                why = why or "media and FAT[0]"
        if self.has("chs-needed") and not (w(24, 2) and w(26, 2)):
            why = why or "geometry"
        if self.has("reserved-1-on-16") and len16 and rsvd != 1:
            why = why or "reserved sectors"
        if self.has("two-fats-only") and fats != 2:
            why = why or "FATs"
        if self.has("reserved-32-on-32") and not len16 and rsvd < 32:
            why = why or "reserved sectors"
        if self.has("version-checked") and not len16 and w(42, 2):
            why = why or "version"
        if self.has("bootsig-needed") and b[66 if not len16 else 38] != 0x29:
            why = why or "no extended boot signature"
        if self.has("type-text-needed") and b[(82 if not len16 else 54):][:3] != b"FAT":
            why = why or "no type text"
        if why and not (self.lax and why == "reserved"):
            raise Refused(why)
        if not ss:
            raise ZeroDivisionError                            # the root's sectors, divided by the size of one
        if self.has("sector-512"):
            ss = 512
        if self.has("cluster-any") and not spc:
            spc = 256
        if self.has("cluster-signed") and spc >= 128:
            spc = 1
        if self.has("reserved-is-1"):
            rsvd = 1
        if self.has("reserved-is-32") and not len16:
            rsvd = 32
        if self.has("fats-is-2"):
            fats = 2
        if self.has("fats-is-1"):
            fats = 1
        self.fat32 = not len16 and (bool(len32) or self.has("fatlen-any"))
        if self.has("fat32-by-root-entries"):
            self.fat32 = not ents
        if self.has("fat32-by-text"):
            self.fat32 = b[82:87] == b"FAT32"
        if self.has("fat32-by-version-field"):
            self.fat32 = b[66] in (0x28, 0x29)
        if self.has("fatlen-16-first"):
            self.fat32 = not ents
        self.fatlen = len32 if self.fat32 and not (self.has("fatlen-16-first") and len16) else len16
        if self.has("fatlen-32-first") and len32:
            self.fatlen = len32
        if self.has("fatlen-low-16") and self.fat32:
            self.fatlen = len32 & 0xFFFF
        if self.has("root-512"):
            ents = 0 if self.fat32 else 512
        if self.has("root-count-signed") and ents >> 15:
            ents -= 1 << 16
        if self.has("root-224"):
            ents = 0 if self.fat32 else 224
        if self.has("root-entries-byte"):
            ents &= 0xFF
        self.ss, self.spc, self.cs = ss, spc, ss * spc
        self.fat_at = rsvd * ss
        if self.has("hidden-added"):
            self.fat_at += w(28, 4) * ss
        self.root_at = self.fat_at + fats * (self.fatlen * ss & (0xFFFFFFFF if self.has("fat-bytes-32-bit") else -1))
        self.ents = ents
        if self.has("root-entries-any"):
            rootsec = ents * 32 // ss
        elif self.has("root-entries-rounded-up"):
            rootsec = -(-ents * 32 // ss)
        elif ents & (ss // 32 - 1) and not self.lax:
            raise Refused("root entries")
        else:
            rootsec = ents * 32 // ss
        if self.has("root-size-one-sector-more"):
            rootsec += 1
        if self.has("root-on-32-ignored") and self.fat32:
            rootsec = 0
        self.data_at = self.root_at + rootsec * ss
        if self.has("data-sector-32-bits"):
            self.data_at = (self.data_at // ss & 0xFFFFFFFF) * ss
        total = t16 or t32
        if self.has("total-32-needs-signature") and not t16 and not fat32 and b[38] not in (0x28, 0x29):
            raise Refused("no number of sectors")
        if self.has("total-16-only"):
            total = t16
        if self.has("total-32-first"):
            total = t32 or t16
        if self.has("total-32-only"):
            total = t32
        if self.has("total-from-disk"):
            total = self.disk // ss
        if self.has("total-signed") and total >= 1 << 31:
            total -= 1 << 32
        if self.has("total-within-disk") and total * ss > self.disk:
            raise Refused("larger than the disk")
        if total * ss < self.data_at and not self.has("clusters-below-zero"):
            if self.lax:
                pass
            elif not self.has("total-any"):
                raise Refused("data starts behind the volume")
            total = self.disk // ss if not self.lax else total
        self.bytes = total * ss
        self.clusters = (total * ss - self.data_at) // self.cs
        if self.has("clusters-rounded-up"):
            self.clusters = -(-(total * ss - self.data_at) // self.cs)
        self.clusters &= 0xFFFFFFFF if self.clusters < 0 else -1
        cut = 0xFF4 if not self.has("fat12-up-to-4086") else 4086
        if self.has("fat12-below-4078"):
            cut = 4077
        self.bits = 32 if self.fat32 else 16 if self.clusters > cut else 12
        if self.has("type-by-text"):
            text = b[54:62] if not self.fat32 else b[82:90]
            self.bits = {b"FAT12": 12, b"FAT16": 16, b"FAT32": 32}.get(text[:5], self.bits)
        if self.has("type-by-size") and not self.fat32:
            self.bits = 12 if self.disk < 16 << 20 else 16
        if self.has("fat32-by-count"):
            self.bits = 32 if self.clusters > 0xFFF4 else 16 if self.clusters > cut else 12
        if self.has("fat16-up-to-65526") and self.fat32 and self.clusters <= 65526:
            self.bits = 16
        if self.has("fat0-checked") and num(self.rd(self.fat_at, 4)) & ((1 << self.bits) - 1 & 0x0FFFFFFF) != (1 << self.bits) - 1 & 0x0FFFFF00 | media:
            raise Refused("FAT[0]")
        if self.has("type-text-is-type") and b[82 if self.fat32 else 54:][:5] != b"FAT%d" % self.bits:
            raise Refused("type text")
        if self.has("media-f0-is-12") and not self.fat32 and media == 0xF0:
            self.bits = 12
        room = self.fatlen * ss * 8 // self.bits & 0xFFFFFFFF     # the driver counts the entries and the clusters in 32 bits
        if self.has("fat12-entries-per-sector") and self.bits == 12:
            room = self.fatlen * (ss * 8 // 12)
        most = min(self.clusters, room - 2 & 0xFFFFFFFF) if not self.has("fat-room-unchecked", "fatlen-any") else self.clusters
        if self.has("fat-room-needed") and room - 2 < self.clusters:
            raise Refused("the FAT is too short")
        if most > {12: 0xFF4, 16: 0xFFF4, 32: 0x0FFFFFF6}[self.bits] and not self.has("count-any") and not self.lax:
            raise Refused("too many clusters")
        self.max = most + 2
        self.first = 3 if self.has("cluster-2-outside") else 2
        self.last = self.max - (1 if self.has("last-cluster-outside") else 0)
        self.bad, self.eoc = {12: (0xFF7, 0xFF8), 16: (0xFFF7, 0xFFF8), 32: (0x0FFFFFF7, 0x0FFFFFF8)}[self.bits]
        self.copy = 0
        if self.has("second-fat"):
            self.copy = fats - 1
        flags = w(40, 2) if self.fat32 else 0
        if self.has("active-fat-by-flags") and flags & 0x80:
            self.copy = flags & 0xF
        if self.has("active-fat-number-only"):
            self.copy = flags & 0xF
        if self.has("flags-on-16") and not self.fat32 and w(40, 2) & 0x80:
            self.copy = w(40, 2) & 0xF
        self.root = w(44, 4) if self.fat32 else 0
        if self.has("root-is-2") and self.fat32:
            self.root = 2
        if self.has("root-low-16") and self.fat32:
            self.root &= 0xFFFF
        if self.has("root-zero-is-2") and self.fat32:
            self.root = self.root or 2
        at = 67 if self.fat32 else 39
        first = num(self.rd(self.fat_at + self.bits // 8, self.bits // 8)) if self.bits > 12 else num(self.rd(self.fat_at + 1, 2)) >> 4
        self.serial, self.state, sig = w(at, 4), b[at - 2], b[at - 1]
        if static:
            self.serial = 0                                    # fat_read_static_bpb sets none
        if self.has("dirty-refused") and self.state & 1 and not static:
            raise Refused("dirty")
        if self.has("unclean-refused") and self.bits > 12 and not first >> self.bits - (1 if self.bits == 16 else 5) & 1:
            raise Refused("not clean")
        if self.has("dirty-not-read"):
            self.state = 0
        if self.has("dirty-any-bit"):
            self.state = bool(self.state)
        if self.bits > 12 and (self.has("dirty-from-fat") and not first >> self.bits - (1 if self.bits == 16 else 5) & 1 or
                               self.has("dirty-from-fat-error") and first >> self.bits - (2 if self.bits == 16 else 6) & 3 != 3):
            self.state = 1
        if self.bits == 12 and self.has("dirty-from-fat12") and not first >> 11 & 1:
            self.state = 1
        if self.has("fat1-unmasked") and self.bits == 32 and first != 0x0FFFFFFF:
            self.state = 1
        if self.has("serial-0-is-none") and not self.serial:
            self.serial = None
        if self.has("serial-needs-29") and sig != 0x29:
            self.serial = None
        if self.has("serial-needs-28-or-29") and sig not in (0x28, 0x29):
            self.serial = None
        if self.has("serial-at-39"):
            self.serial = w(39, 4)
        self.boot_label = b[at + 4:at + 15] if sig == 0x29 or self.has("label-any-bootsig") else None
        if self.has("label-at-43"):
            self.boot_label = b[43:54]
        self.info_free = self.info_next = None
        if self.has("info-on-16") and not self.fat32 and num(self.rd(w(48, 2) * ss, 4)) != 0x41615252:
            raise Refused("FSInfo signature")
        if self.fat32:
            info = w(48, 2) or 1
            if self.has("info-is-1"):
                info = 1
            if self.has("info-zero-is-none") and not w(48, 2):
                info = None
            if self.has("info-ffff-is-none") and w(48, 2) == 0xFFFF:
                info = None
            s = self.rd(info * ss, 512) if info is not None else b""
            if info is not None and len(s) < 512:
                if not self.has("info-optional"):
                    raise Refused("FSInfo is not on the disk")
                s = b""
            good = num(s[0:4]) == 0x41615252 and num(s[484:488]) == 0x61417272 if s else False
            if self.has("info-needs-trail") and num(s[508:512]) != 0xAA550000:
                good = False
            if self.has("info-lead-only"):
                good = num(s[0:4]) == 0x41615252
            if self.has("info-struct-only"):
                good = num(s[484:488]) == 0x61417272
            if self.has("info-unchecked"):
                good = bool(s)
            if self.has("info-signatures-required") and not good:
                raise Refused("FSInfo signature")
            if self.has("info-1-required") and num(self.rd(ss, 4)) != 0x41615252:
                raise Refused("FSInfo signature")
            if good and (self.has("info-hint-checked") and not 2 <= num(s[492:496]) < self.max or self.has("info-reserved-checked") and (any(s[4:484]) or any(s[496:508]))):
                raise Refused("FSInfo")
            spare = self.rd((w(50, 2) + info) * ss, 512) if info is not None else b""
            if self.has("info-backup-needed") and num(spare[:4]) != 0x41615252:
                raise Refused("the copy of FSInfo")
            if good and self.has("info-backup-trusted"):
                self.info_free = num(spare[488:492])
            elif good:
                self.info_free, self.info_next = num(s[488:492]), num(s[492:496])
        if self.fat32 and self.root and not self.lax:           # fat_calc_dir_size: 0 is a root without a cluster
            self.chain(self.root, None)                         # fat_read_root: a chain with an error refuses the mount
        return self

    # ---- the FAT
    def fat(self, n):
        if not self.first <= n < self.last and not self.has("cluster-number-unchecked"):
            raise Eio("cluster number")
        at = self.fat_at + self.copy * self.fatlen * self.ss
        if self.has("fat-sector-lost") and self.bits > 12:
            n %= self.ss * 8 // self.bits
        if self.has("fat-first-64m") and n * self.bits // 8 >= 64 << 20 or self.has("fat12-pairs-only") and self.bits == 12 and n >= self.fatlen * self.ss // 3 * 2:
            return 0
        if self.bits == 12:
            d = self.rd(at + n * 3 // 2, 2)
            if self.has("fat12-within-sector") and (at + n * 3 // 2) % self.ss == self.ss - 1:
                d = d[:1] + b"\0"
            v = num(d)
            v = v >> 4 if (n & 1) != self.has("fat12-odd-even-swapped") else v & 0xFFF
        else:
            v = num(self.rd(at + n * self.bits // 8, self.bits // 8))
            if self.bits == 32 and self.has("fat32-end-unmasked") and v >> 28 and v & 0x0FFFFFFF >= self.eoc:
                return v
            if self.bits == 32 and not self.has("fat32-all-32-bits"):
                v &= 0x0FFFFFFF
            if self.bits == 32 and self.has("fat32-low-16"):
                v &= 0xFFFF
        if self.has("end-is-ff-only", "end-ff-only-whole"):
            return None if v == (self.eoc | 7) else v
        if self.has("end-from-f8") and v == self.bad:
            return v
        if self.has("end-from-f0") and v >= self.bad - 7:
            return None
        if self.bits == 32 and self.has("end-ffffff0-too") and v == 0x0FFFFFF0:
            return None
        return None if v >= self.bad else v

    def chain(self, start, need):
        """The clusters of a chain: `need` of them, or None: all to the end mark. Eio when it is broken; a chain that ends before `need` too."""
        out, c, seen = [], start, set()
        most = 0xFFFFFFFF // self.cs + 1
        while True:
            if (not out or self.has("last-cluster-outside", "cluster-2-outside")) and not self.first <= c < self.last:       # the first cluster is looked at; a link only when its own entry is read
                if self.has("cluster-number-unchecked") and self.data_at + (c - 2) * self.cs >= 0 and c not in seen:
                    pass
                else:
                    raise Eio("cluster number")
            if c in seen:
                if self.has("loop-is-end"):
                    return out
                if self.has("loop-unchecked") and need is None:
                    raise Endless
                if need is None or len(out) > most:
                    raise Eio("loop")
            seen.add(c)
            out.append(c)
            if need is not None and len(out) >= need:              # the entry of the last cluster that the file needs is not read
                return out
            if self.has("contiguous"):
                if need is None:
                    return out
                c += 1
                continue
            if self.has("no-chain-behind-first") and need is None:
                return out
            c = self.fat(c)
            if c is not None and self.has("bad-link-is-end") and not self.first <= c < self.last:
                return out
            if c is None:
                if need is not None and len(out) < need:
                    if self.has("short-chain-is-end"):
                        return out
                    raise Eio("the chain is too short")
                return out
            if c == 0 and self.has("free-link-is-end"):
                return out
            if c == 0 and not self.has("cluster-number-unchecked"):
                raise Eio("a free cluster")

    def at(self, c):
        if self.has("data-from-cluster-0"):
            return self.data_at + c * self.cs
        off = self.data_at + (c - 2) * self.cs
        return -1 if self.has("sector-number-signed") and off // self.ss >= 1 << 31 else off      # rd() reads nothing there

    # ---- folders
    def slots(self, clus):
        """The slots of a folder, up to the end marker."""
        if clus is None:
            d = self.rd(self.root_at, max(0, self.ents) * 32)
            if self.has("root-last-slot-lost"):
                d = d[:-32]
            if self.has("root-region-as-cluster"):
                d = self.rd(self.root_at, self.cs)
        elif not clus:
            return []
        elif self.fat32 and clus == self.root and self.has("root-one-cluster"):
            d = self.rd(self.at(clus), self.cs)
        else:
            d = b"".join(self.rd(self.at(c), self.cs) for c in self.chain(clus, None))
            if self.has("dir-slots-16-bits"):
                d = d[:(len(d) // 32 & 0xFFFF) * 32]
        out = []
        for i in range(0, len(d) - 31, 32):
            e = d[i:i + 32]
            if e[0] == 0 and not self.has("zero-is-free"):
                break
            if e[0] == 0xE5 and self.has("deleted-is-end"):
                break
            out.append(e)
        return out

    def free(self, e):
        if self.has("deleted-shown") and e[0] == 0xE5:
            return False
        if self.has("kanji-05-deleted") and e[0] == 5 or self.has("attr-zero-skipped") and not e[11] or self.has("e5-anywhere-deleted") and 0xE5 in e[:11] and not self.ext(e):
            return True
        return e[0] in (0, 0xE5)

    def ext(self, e):
        if self.has("long-type-checked") and e[12]:
            return False
        if self.has("slot-by-mask-3f"):
            return e[11] & 0x3F == EXT
        if self.has("slot-by-low-bits"):
            return e[11] & EXT == EXT
        return e[11] == EXT

    def units(self, u):
        """UTF-16 units as the name the reader shows (dir.c fat_uni_to_x8), bytes."""
        u = u[:u.index(0)] if 0 in u and not self.has("name-zero-ignored") else [x for x in u if x]
        if self.has("name-ends-at-ffff") and 0xFFFF in u:
            u = u[:u.index(0xFFFF)]
        if self.has("name-ascii"):
            u = [x if x < 128 else 0x3F for x in u]
        if self.has("long-short-rules"):
            u = [0x5F if x < 128 and chr(x) in " +,;=[]" else x for x in u]
        if self.has("name-low-byte"):
            u = [x & 0xFF for x in u]
        if self.utf8:
            out, i = b"", 0
            while i < len(u):
                x = u[i]
                i += 1
                if 0xD800 <= x < 0xE000:
                    if self.has("surrogates-one-by-one"):
                        out += bytes([0xE0 | x >> 12, 0x80 | x >> 6 & 63, 0x80 | x & 63])
                        continue
                    if self.has("lone-surrogate-replaced") and (x >= 0xDC00 or i >= len(u) or not 0xDC00 <= u[i] < 0xE000):
                        out += b"\xef\xbf\xbd"
                        continue
                    if self.has("high-half-pair-unbounded") and x < 0xDC00 and i >= len(u):
                        x = 0x10000 + ((x & 0x3FF) << 10)        # what lies behind the name: taken as 0
                    elif x >= 0xDC00 or i >= len(u) or not 0xDC00 <= u[i] < 0xE000:
                        continue
                    else:
                        x = 0x10000 + ((x & 0x3FF) << 10) + (u[i] & 0x3FF)
                        i += 1
                out += chr(x).encode("utf-8", "surrogatepass")
            return out
        out = b""
        for x in u:
            try:
                c = chr(x).encode(self.charset if self.charset != "utf8" else "utf-8") if not 0xD800 <= x < 0xE000 else None
            except UnicodeEncodeError:
                c = None
            out += c if c is not None else b":%04x" % x if "uni_xlate" in self.o else chr(x).encode("utf-8", "replace") if self.has("charset-utf8") else b"?"
        return out

    def lower_byte(self, c):
        """The lower case of a single byte of the disk's code page (nls charset2lower)."""
        try:
            low = bytes([c]).decode(self.codepage).lower().encode(self.codepage)
            return low[0] if len(low) == 1 else c
        except UnicodeError:
            return c

    def short(self, e):
        """The short name as the reader shows it; b"" for none (dir.c fat_parse_short)."""
        raw = bytearray(e[:11])
        if raw[0] == 5 and not self.has("kanji-05-kept"):
            raw[0] = 0xE5
        if not self.vfat:
            fold = (lambda c: c) if "nocase" in self.o else (lambda c: c + 32 if 65 <= c <= 90 else c)
            base = bytes(raw[:8]).split(b"\0")[0].rstrip(b" ")
            extn = bytes(raw[8:]).split(b"\0")[0].rstrip(b" ")
            dot = b"." if str(self.o.get("dotsOK", "no")) in ("True", "yes") and e[11] & HIDDEN else b""
            return dot + bytes(map(fold, base)) + (b"." + bytes(map(fold, extn)) if extn else b"") if base or extn else b""

        if self.has("short-raised"):
            raw = bytearray(c - 32 if 97 <= c <= 122 else c for c in raw)

        def part(b, low, whole):
            uni, keep, i = [], 0, 0
            if self.has("case-bits-before-decoding") and low:
                b, low = bytes(c + 32 if 65 <= c <= 90 else c for c in b), False
            if self.has("case-bits-added") and low:
                b = bytes(c + 32 if c < 96 else c for c in b)
            while i < len(b):
                c = b[i]
                if not c and self.has("short-zero-skipped"):
                    i += 1
                    continue
                if not c and not self.has("short-zero-kept"):
                    break
                n = 2 if self.codepage in ("cp932", "cp936", "cp949", "cp950") and i + 1 < len(b) and not self.has("codepage-single-byte") and (self.double(bytes(b[i:i + 2])) or self.has("codepage-pair-unchecked") and c > 0x80 and self.double(bytes([c, 0xA1]))) else 1
                if n == 1 and low:
                    c = self.lower_byte(c) if not self.has("lower-ascii-only") else c + 32 if 65 <= c <= 90 else c
                raw2 = bytes(b[i:i + 2]) if n == 2 else bytes([c])
                try:
                    u = raw2.decode("cp437" if self.has("codepage-437") else "latin-1" if self.has("codepage-latin1") else "shift_jis" if self.codepage == "cp932" and self.has("codepage-932-plain-sjis") else self.codepage)
                    uni += [ord(x) for x in u]
                except UnicodeError:                          # a byte that this page has no table for stands for itself
                    own = n == 1 and c in NO_LEAD.get(self.codepage, ()) and not self.has("codepage-437", "codepage-latin1")
                    uni.append(0x20AC if own and (self.codepage, c) == ("cp936", 0x80) else c if own else 0x3F)
                i += n
                if n == 2 or c != 32 or self.has("short-spaces-kept"):
                    keep = len(uni)
            if self.has("short-trimmed-after-decoding"):
                keep = len("".join(map(chr, uni)).rstrip())
            return uni[:keep]
        if self.has("short-special-replaced"):
            raw = bytearray(c if c > 127 or c == 32 or bytes([c]).isalnum() else 0x5F for c in raw)
        if self.has("pair-over-fields"):
            u = part(raw, False, 11)
            return self.units(u[:8] + [46] + u[8:] if len(u) > 8 else u)
        nt = e[12] if not self.has("case-bits-ignored", "short-never-lower") else 0
        if self.has("case-byte-as-value") and nt not in (8, 16, 24) or self.has("case-byte-one-bit") and nt not in (8, 16):
            nt = 0
        if self.has("ntres-nonzero-lower") and nt:
            nt = 24
        if self.has("case-bits-swapped"):
            nt = (nt & 8) << 1 | (nt & 16) >> 1
        if self.has("case-bits-any"):
            nt = 24 if nt & 24 else 0
        winnt = self.shortname in ("winnt", "mixed")
        lower = self.shortname == "lower" and not self.has("short-never-lower") or self.has("short-always-lower")
        base = part(raw[:8], lower or winnt and nt & 8, 8)
        extn = part(raw[8:], lower or winnt and nt & 16, 3)
        if self.has("short-stops-at-space"):
            base = base[:base.index(32)] if 32 in base else base
        if not base and not extn:
            return b""
        if self.has("short-full-base-no-dot") and len(base) == 8:
            return self.units(base + extn)
        if self.has("short-dot-always"):
            return self.units(base + [46] + extn)
        return self.units(base + ([46] + extn if extn else []))

    def double(self, two):
        try:
            return len(two.decode(self.codepage)) == 1
        except UnicodeError:
            return False

    def entries(self, clus):
        """The entries of a folder: [{"raw", "short", "long"}]. dir.c __fat_readdir and fat_parse_long."""
        s = self.slots(clus)
        if self.has("long-set-in-cluster") and clus is not None:
            n = self.cs // 32
            return [x for i in range(0, len(s), n) for x in self.parse(s[i:i + n])]
        return self.parse(s)

    def parse(self, s):
        out, i, n, last = [], 0, len(s), None
        while i < n:
            e, long, first = s[i], None, i
            if self.has("slots-shown") and self.ext(e) and not self.free(e):
                out.append({"raw": e[:11] + b"\0" + bytes(20), "short": b"slot %d" % i, "long": None})
            if self.has("long-from-deleted", "long-over-deleted", "orphan-set-shown") and self.ext(e):
                j = i
                while j < n and (self.ext(s[j]) or self.has("long-over-deleted") and s[j][0] == 0xE5):
                    j += 1
                live = j < n and not self.free(s[j]) and not s[j][11] & VOLUME
                parts = [x for x in s[i:j] if self.ext(x) and (x[0] != 0xE5 or self.has("long-from-deleted"))]
                raw = b"".join(map(slot_units, reversed(parts)))
                u = list(struct.unpack(f"<{len(raw) // 2}H", raw))
                if self.has("orphan-set-shown") and not live and parts and parts[0][0] & 0x40 and parts[0][0] != 0xE5:
                    out.append({"raw": b"ORPHAN     " + bytes(21), "short": b"ORPHAN", "long": u})
                    i = j
                    continue
                if live and u and not self.has("orphan-set-shown") and any(x[0] == 0xE5 for x in s[i:j]):
                    out.append({"raw": s[j], "short": self.short(s[j]), "long": u})
                    i = j + 1
                    continue
            if e[0] == 0xE5 and not self.has("deleted-shown") or not self.ext(e) and (e[11] & VOLUME and not self.has("label-shown") or self.free(e)):
                i += 1
                continue
            if self.ext(e) and not self.vfat:
                i += 1
                continue
            if self.ext(e):
                status, i, long = self.parse_long(s, i)
                if status == "invalid":
                    i += 1
                    continue
                if status == "again":
                    continue
                if status == "end":
                    break
                e = s[i]
            i += 1
            short = self.short(e)
            if long is not None:
                long = self.long_mistakes(long, e, s[first:i - 1])
            if self.has("long-carried-over"):
                long, last = long if long is not None else last, long
            if not short and long is None and not self.has("name-any-character"):
                continue
            if (self.has("short-bad-hidden") and long is None or self.has("short-bad-hides-long")) and any(c < 32 and (i or c != 5) or c in b'"*+,/:;<=>?[\\]|' for i, c in enumerate(e[:11])):
                continue
            if self.has("short-decoded-checked") and long is not None and (short[:1] == b" " or any(c < 32 or c in b'"*+,/:;<=>?[\\]|' for c in short)):
                continue
            if self.has("dos-device-names-left-out") and short.split(b".")[0].upper() in DEVICES:
                continue
            if self.has("hidden-skipped") and e[11] & (HIDDEN | SYS) or self.has("tail-is-generated") and long is None and len(short) > 1 and b"~" in short.split(b".")[0]:
                continue
            if self.has("long-twice") and long is not None:
                out.append({"raw": e, "short": short, "long": None})
            if self.has("dot-names-skipped") and long and long[0] == 46:
                continue
            out.append({"raw": e, "short": short, "long": long})
        return out

    def long_mistakes(self, u, e, slots):
        """The units of a long name as a reader with one of these mistakes has them; None: the short name."""
        end = u.index(0) if 0 in u else None
        name = u[:end]
        if self.has("long-last-dot-cut") and name[-1:] == [46]:
            return name[:max(i for i, x in enumerate(name) if x != 46) + 1]
        if self.has("long-trimmed") and name[:1] == [32]:
            return u[next((i for i, x in enumerate(u) if x != 32), len(u)):]
        if self.has("long-end-by-zero-only") and end is None or self.has("long-for-files-only") and e[11] & DIR or self.has("long-254-most") and len(name) > 254:
            return None
        if self.has("long-padding-checked") and end is not None and any(x != 0xFFFF for x in u[end + 1:]):
            return None
        if self.has("long-case-only-ignored") and "".join(map(chr, name)).upper().encode("utf-8", "replace") == self.short(e).upper():
            return None
        if self.has("case-bits-over-long") and e[12] & 8:
            return [x + 32 if 65 <= x <= 90 else x for x in u]
        if self.has("long-middle-field-lost"):
            return [x for i, x in enumerate(u) if not 5 <= i % 13 <= 10]
        return u

    def parse_long(self, s, i):
        """(status, index of the slot it stopped at, the units of the name or None): `ok` with the short entry at the index."""
        n = len(s)
        if self.has("long-names-ignored"):
            while i < n and self.ext(s[i]):
                i += 1
            return ("end", i, None) if i >= n else ("invalid", i - 1, None) if self.free(s[i]) or s[i][11] & VOLUME else ("ok", i, None)
        if self.has("long-any-order", "long-stored-order"):
            j, parts = i, []
            while j < n and self.ext(s[j]):
                parts.append(s[j])
                j += 1
            if j >= n:
                return "end", j, None
            if self.free(s[j]) or s[j][11] & VOLUME:
                return "invalid", j, None
            parts = sorted(parts, key=lambda x: x[0] & 0x3F) if self.has("long-any-order") else parts[::-1]
            raw = b"".join(map(slot_units, parts))
            return "ok", j, list(struct.unpack(f"<{len(raw) // 2}H", raw))
        while True:                                              # parse_long:
            e = s[i]
            if not e[0] & 0x40 and not self.has("long-first-bit-ignored"):
                return "invalid", i, None
            count = e[0] & ~0x40 & 0xFF
            if self.has("long-ordinal-5-bits"):
                count &= 0x1F
            if self.has("long-ordinal-4-bits"):
                count &= 0x0F
            if self.has("name-buffer-255") and (count - 1) * 13 > 255 or self.has("slot-count-less-one") and not count:
                raise IndexError("the place of a slot's characters")
            if not count or count > 20 and not self.has("long-count-unchecked"):
                return "invalid", i, None
            total, sum_, names, k, again = count, e[13], {}, count, False
            while True:
                k -= 1
                names[k] = slot_units(e)
                if e[0] & 0x40:
                    names.pop(k + 1, None)                     # the kernel puts a zero behind these characters
                i += 1
                if i >= n:
                    return "end", i, None
                if k == 0:
                    break
                e = s[i]
                if not self.ext(e):
                    return "again", i, None
                if e[0] & ~0x40 & (0x1F if self.has("long-ordinal-5-bits") else 0xFF) != k and not self.has("long-order-unchecked"):
                    again = True
                    break
                if e[13] != sum_ and not self.has("long-first-sum-only", "long-sum-ignored"):
                    again = True
                    break
            if again and self.has("long-no-restart"):
                while i < n and self.ext(s[i]):
                    i += 1
                return ("end", i, None) if i >= n else ("invalid", i, None) if self.free(s[i]) or s[i][11] & VOLUME else ("ok", i, None)
            if again:
                continue
            e = s[i]
            if e[0] == 0xE5:
                return "invalid", i, None
            if self.ext(e):
                if self.has("long-set-over-set"):
                    i += 1
                    while i < n and self.ext(s[i]):
                        i += 1
                    if i >= n:
                        return "end", i, None
                    e = s[i]
                else:
                    continue
            if self.free(e) or e[11] & VOLUME:
                return "invalid", i, None
            name = e[:11]
            if self.has("sum-of-shown-byte") and name[0] == 5:
                name = b"\xe5" + name[1:]
            want = sum(name) & 0xFF if self.has("sum-plain") else checksum(name)
            if self.has("sum-carry-dropped"):
                want = 0
                for c in name:
                    want = ((want >> 1) + c) & 0xFF
            if want != sum_ and not self.has("long-sum-ignored"):
                return "ok", i, None
            raw = b"".join(names[j] if j in names else bytes(26) for j in range(total))
            u = list(struct.unpack(f"<{len(raw) // 2}H", raw))
            if self.has("long-one-slot"):
                u = u[:13]
            if self.has("long-name-field-swapped"):
                u = [x >> 8 | (x & 0xFF) << 8 for x in u]
            return "ok", i, u

    def text(self, x):
        t = self.units(x["long"]) if x["long"] is not None else x["short"]
        return t[:255] if self.has("name-255-bytes") else t

    def fold(self, name):
        """nls_strnicmp's folding: each byte by the I/O charset's table."""
        if self.o.get("check") in ("s", "strict"):
            return name
        cs = "latin-1" if self.charset in ("iso8859-1", "utf8") else self.charset
        out = bytearray(name)
        for i, c in enumerate(out):
            if c < 128:
                out[i] = c + 32 if 65 <= c <= 90 else c
            elif self.charset != "utf8":
                low = bytes([c]).decode(cs, "replace").lower().encode(cs, "replace")
                out[i] = low[0] if len(low) == 1 and low != b"?" else c
        return bytes(out)

    def lookup(self, entries, name):
        """The entry that a name opens: the first whose short or long name it is, dots at its end left out (namei_vfat.c vfat_find)."""
        if self.has("last-of-a-name"):
            return next((x for x in entries[::-1] if self.text(x) == name), None)
        if self.has("lookup-folds"):
            return next((x for x in entries if self.text(x).lower() == name.lower()), None)
        if self.has("lookup-is-listing") or name == b"." and self.has("dots-by-attr"):
            return next((x for x in entries if self.text(x) == name), None)
        if self.vfat:
            name = name.rstrip(b".")
            want = self.fold(name)
            return next((x for x in entries if name and (self.fold(x["short"]) == want or x["long"] is not None and self.fold(self.units(x["long"])) == want)), None)
        return next((x for x in entries if x["short"].lower() == name.lower()), None)

    # ---- an object
    def start(self, e):
        return num(e[26:28]) | (num(e[20:22]) << 16 if self.fat32 and not self.has("start-low-16") or self.has("start-high-always") else 0)

    def time(self, t, d, cs=0, access=False):
        """misc.c fat_time_fat2unix as nanoseconds since 1970, tz=UTC."""
        y, mo, da = d >> 9, d >> 5 & 15, d & 31
        if self.has("month-0-is-none") and (not mo or not da):
            return None
        if self.has("year-6-bits"):
            y &= 63
        if self.has("time-min-is-none") and d == 0x21 and not t or self.has("time-0-is-none") and not t and d:
            return None
        if self.has("date-checked") and da > (29 if mo == 2 and not y & 3 and y != 120 else 28 if mo == 2 else 30 if mo in (4, 6, 9, 11) else 31):
            return None
        back = (31 if not mo else 0) + (1 if not da else 0) if self.has("month-0-counted-back") else 0
        mo, da = max(1, mo), max(1, da) - 1 - back
        leap = (y + 3) // 4 - (1 if y > 120 and not self.has("leap-2100") else 0) + (1 if not y & 3 and (y != 120 or self.has("leap-2100")) and mo > 2 else 0)
        if self.has("leap-2000-none") and (y > 20 or y == 20 and mo > 2):
            leap -= 1
        if self.has("month-clamped"):
            mo = min(mo, 12)
        s = (t & 31) * (2 if not self.has("seconds-plain") else 1)
        mi, h = t >> 5 & 63, t >> 11
        if self.has("time-clamped"):
            s, mi, h = min(s, 58), min(mi, 59), min(h, 23)
        s += mi * 60 + h * 3600 + (y * 365 + leap + DAYS[mo] + da + 3652) * 86400
        offset = 0 if self.has("zone-ignored") or access and self.has("zone-not-for-access") else int(self.o.get("time_offset", 0)) * (-1 if self.has("zone-reversed") else 1)
        if self.has("zone-day-kept"):
            s = s // 86400 * 86400 + (s - offset * 60) % 86400
        else:
            s -= offset * 60
        if self.has("time-ends-2107"):
            s = min(s, 4354819199)
        if self.has("tenths-checked") and cs > 199:
            cs = 0
        if self.has("tenths-ignored"):
            cs = 0
        if self.has("tenths-as-tenths"):
            return s * 10 ** 9 + cs * 10 ** 8
        if self.has("tenths-below-100"):
            cs %= 100
        return (s + cs // 100) * 10 ** 9 + cs % 100 * 10 ** 7

    def object(self, x, above=(), entries=()):
        """What the reader shows of an entry: a dict; its `error` where the driver refuses it. above: the clusters of the folders that it lies in; entries: theirs, as
        (the folder's cluster, the entry)."""
        e = x["raw"]
        attr, start, size = e[11], self.start(e), num(e[28:32])
        if self.has("keyed-by-first-cluster") and start and not attr & DIR:
            e = self.cache.setdefault("records", {}).setdefault(start, e)
            attr, size = e[11], num(e[28:32])
        if self.has("size-signed") and size >> 31:
            size = 0                                            # below zero: nothing to read
        if self.has("attr-high-bits-dir") and attr & 0xC0:
            attr |= DIR
        if self.has("attr-ro-hidden-swapped"):
            attr = attr & ~3 | (attr & 1) << 1 | (attr & 2) >> 1
        if self.has("attr-low-5-bits"):
            attr &= 0x1F
        folder = attr == DIR if self.has("dir-by-equality") else attr & DIR
        o = {"type": "dir" if folder else "file", "short": x["short"].decode("utf-8", "surrogateescape"), "attr": attr & (0x3F if not self.has("attr-all-bits") else 0xFF)}
        o["mtime"] = self.time(num(e[22:24]), num(e[24:26]))
        o["atime"] = self.time(0, num(e[18:20]), access=True) if self.vfat else o["mtime"] // (86400 * 10 ** 9) * 86400 * 10 ** 9 if o["mtime"] is not None else None
        o["btime"] = self.time(num(e[14:16]), num(e[16:18]), e[13]) if self.vfat else None
        if self.has("msdos-access-date"):
            o["atime"] = self.time(0, num(e[18:20]))
        if self.has("created-from-written"):
            o["btime"] = o["mtime"]
        if self.has("access-is-written"):
            o["atime"] = self.time(0, num(e[24:26]), access=True)
        if self.has("access-0-is-written") and not num(e[18:20]):
            o["atime"] = o["mtime"]
        if o["type"] == "dir":
            try:
                if start == 0 or self.fat32 and start == self.root:
                    if not self.has("dir-start-unchecked"):
                        raise Eio("no cluster")
                    o["clus"] = self.root if self.fat32 else None
                    return o
                if above and (above[-1], e) in entries and not self.has("folder-loop-unchecked"):    # an inode is an entry's place; d_splice_alias: a folder that lies in itself, ELOOP
                    raise Eio("a folder above it")
                o["clus"] = start
                chain = self.chain(start, None)
                o["size"] = len(chain) * self.cs
                if sum(1 for s in self.slots(start) if not self.free(s) and not s[11] & VOLUME and s[11] & DIR) < 2 and not self.has("dots-unchecked", "dots-by-attr"):
                    raise Eio("no . and ..")
                if self.has("dotdot-checked"):
                    dd = next((s for s in self.slots(start) if s[:11] == b"..         "), None)
                    if dd is None or self.start(dd) != (0 if len(above) < 2 else above[-1]):
                        raise Eio("..")
                if self.has("dotdot-root-cluster") and len(above) == 1 and self.fat32:
                    dd = next((s for s in self.slots(start) if s[:11] == b"..         "), None)
                    if dd is None or self.start(dd) != self.root:
                        raise Eio("..")
                if self.has("end-marker-needed") and len(self.slots(start)) == o["size"] // 32:
                    raise Eio("no end marker")
                if self.has("folder-once"):
                    if start in self.cache.setdefault("opened", set()):
                        o["clus"] = 0
                    self.cache["opened"].add(start)
                if self.has("dir-size-is-end") and size:
                    o["cut"] = size
                if self.has("dir-time-from-dot"):
                    dot = self.slots(start)[0]
                    o["mtime"], o["atime"] = self.time(num(dot[22:24]), num(dot[24:26])), self.time(0, num(dot[18:20]))
                if self.has("dir-size-field"):
                    o["limit"] = size
            except Eio as err:
                return {"type": o["type"], "error": str(err)}
            except Endless:
                return {"type": o["type"], "endless": True}
            return o
        o["size"] = size
        o.update(self.content(start, size))
        return o

    def content(self, start, size):
        """{"sha": of the bytes} or {"sha": None, "error"}."""
        if self.has("size-from-chain") and start:
            size = len(self.chain(start, None)) * self.cs
            return {"size": size, **self.read(self.chain(start, None), size)}
        if start and not size and self.has("size-0-from-chain"):
            size = len(self.chain(start, None)) * self.cs
            return {"size": size, **self.read(self.chain(start, None), size)}
        if not start and self.has("start-0-is-error"):
            return {"sha": None, "error": "cluster number"}
        if not size:
            return {"sha": hashlib.sha256().hexdigest(), **({"bytes": b""} if self.keep else {})}
        if not start and not self.has("start-0-unchecked"):       # cache.c fat_bmap_cluster: no block, so it reads as a hole
            if self.has("start-0-is-empty"):
                return {"size": 0, "sha": hashlib.sha256().hexdigest()}
            return self.read(None, size)
        if self.has("start-end-is-empty") and start >= self.eoc:
            return {"size": 0, "sha": hashlib.sha256().hexdigest()}
        try:
            if self.has("whole-chain-needed", "bad-end-is-error", "end-ff-only-whole"):
                last = self.chain(start, None)[-1]
                if self.has("bad-end-is-error") and (self.raw12(self.fat_at, last) if self.bits == 12 else num(self.rd(self.fat_at + last * self.bits // 8, self.bits // 8)) & 0x0FFFFFFF) == self.bad:
                    raise Eio("a bad cluster")
            if self.has("longer-chain-refused") and len(self.chain(start, None)) > -(-size // self.cs) or self.has("first-cluster-bad-mark") and start == self.bad:
                raise Eio("the chain")
            c = self.chain(start, -(-size // self.cs) if not self.has("cluster-one-more") else size // self.cs + 1)
            me = self.cache["entry"] = self.cache.get("entry", 0) + 1
            if self.has("shared-refused") and {self.cache.setdefault("owner", {}).setdefault(n, me) for n in c} != {me}:
                raise Eio("a cluster of two files")
            return self.read(c, size)
        except Eio as err:
            return {"sha": None, "error": str(err)}

    def read(self, clusters, size):
        h, left, kept = hashlib.sha256(), size, [] if self.keep and size <= 1 << 22 else None
        zeros = bytes(1 << 20)
        i = 0
        while left > 0:
            if clusters is None or i >= len(clusters):
                if clusters is not None:                          # a reader that ends with the chain
                    return {"size": size - left, "sha": h.hexdigest()}
                n = min(left, len(zeros))
                h.update(zeros[:n])
                if kept is not None:
                    kept.append(zeros[:n])
                left -= n
                continue
            j = i
            while j + 1 < len(clusters) and clusters[j + 1] == clusters[j] + 1 and (j - i + 1) * self.cs < 1 << 20:
                j += 1
            n = min(left, (j - i + 1) * self.cs)
            d = self.rd(self.at(clusters[i]), n)
            if len(d) < n:
                if not self.has("disk-end-zeros"):
                    return {"sha": None, "error": "behind the end of the disk"}
                d = d.ljust(n, b"\0")
            h.update(d)
            if kept is not None:
                kept.append(d)
            left -= n
            i = j + 1
        return {"sha": h.hexdigest(), **({"bytes": b"".join(kept)} if kept is not None else {})}

    # ---- all of it
    def tree(self):
        """{path: object} of everything that a listing from the root shows and a name opens."""
        out, todo = {}, [("", self.root if self.fat32 else None, (self.root,), (), None)]
        seen = 0
        while todo:
            at, clus, above, entries, cut = todo.pop()
            try:
                found = self.entries(clus) if cut is None else self.parse(self.slots(clus)[:cut // 32])
                if self.has("dots-by-place") and at:
                    found = self.parse(self.slots(clus)[2:])
            except Eio as err:
                out[at + "/"] = {"type": "dir", "error": str(err)}
                continue
            names = [self.text(x) for x in found if x["raw"][:11] not in (b".          ", b"..         ") or self.has("dots-shown", "dots-by-place") or self.has("dots-by-attr") and not x["raw"][11] & DIR]
            if any(not n or b"/" in n for n in names) and not self.has("name-any-character"):   # fs/readdir.c verify_dirent_name: the listing fails
                out[at + "/"] = {"type": "dir", "error": "a name"}
                continue
            if self.has("one-per-folded-name"):
                names = list({n.lower(): n for n in reversed(names)}.values())[::-1]
            labels = {s[:11] for s in self.slots(clus) if s[11] & VOLUME and not self.ext(s) and not self.free(s)} if self.has("lookup-finds-label") else ()
            for n in dict.fromkeys(names):
                p = at + "/" + n.decode("utf-8", "surrogateescape")
                x = self.lookup(found, n)
                if self.has("path-split-at-backslash") and b"\\" in n:
                    head, _, rest = n.partition(b"\\")
                    under = self.lookup(found, head)
                    x = under and self.lookup(self.entries(self.start(under["raw"])), rest) or x
                o = {"type": "none", "error": "not found"} if x is None else self.object(x, above, entries)
                listed = next((y for y in found if self.text(y) == n), x)
                if x is not None and x["raw"][:11] in labels:
                    o = {"type": "file", "size": 0, "sha": hashlib.sha256().hexdigest()}
                if "short" in o and listed is not None:
                    o["short"] = listed["short"].decode("utf-8", "surrogateescape")      # of the entry that the listing shows (VFAT_IOCTL_READDIR_BOTH), not of the one that opens
                if self.has("path-64-most") and len(p) > 64:
                    o = {"type": o["type"], "error": "a path of more than 64 characters"}
                out[p] = o
                seen += 1
                if o["type"] == "dir" and "error" not in o and "endless" not in o and len(above) < 41 and seen < 20000:
                    c = o.pop("clus")
                    todo.append((p, c, (*above, c), (*entries, (above[-1], x["raw"])), o.pop("cut", None)))
                o.pop("clus", None)
                o.pop("cut", None)
            for n in {n for n in names if names.count(n) > 1}:
                out[at + "/" + n.decode("utf-8", "surrogateescape")]["times"] = names.count(n)
        return out

    def label(self):
        root = self.root if self.fat32 else None
        try:
            slots = self.slots(root)[:self.cs // 32 if root and self.has("label-in-first-cluster") else None]
            for e in (slots if not self.has("label-last-wins") else slots[::-1]) if not self.has("label-boot-only") else []:
                if e[11] & VOLUME and not e[11] & 0x10 and (not self.ext(e) or self.has("label-from-slot")) and (not self.free(e) or self.has("label-deleted-counts")):
                    if self.has("label-attr-08-only") and e[11] != 8 or self.has("label-first-slot") and e != self.slots(root)[0]:
                        continue
                    raw = e[:11] if not (self.has("ntres-nonzero-lower") and e[12]) else e[:11].lower()
                    if self.has("label-case-bits"):
                        raw = (raw[:8].lower() if e[12] & 8 else raw[:8]) + (raw[8:].lower() if e[12] & 16 else raw[8:])
                    if raw[0] == 5 and not self.has("label-05-kept"):
                        raw = b"\xe5" + raw[1:]
                    if self.has("no-name-root-is-none") and raw == b"NO NAME    ":
                        return None
                    if self.has("label-as-name"):              # 8 and 3 with a dot, in capitals, and none that begins with a space
                        raw = bytes(95 if c < 32 or c in b'"*+,/:;<=>?[\\]|' else c - 32 if 97 <= c <= 122 else c for c in raw)
                        raw = (raw[:8].rstrip(b" ") + b"." + raw[8:]).rstrip(b" .") if raw[0] != 32 else b""
                    if self.has("label-ascii-only"):
                        raw = bytes(c if c < 128 else 63 for c in raw)
                    if self.has("label-trimmed"):
                        raw = raw.strip(b" ")
                    return raw.rstrip(b" ").hex() or None if not self.has("label-spaces-kept") else raw.hex()
        except Eio:
            pass
        if self.boot_label is None or not self.has("label-from-boot", "label-boot-only", "label-any-bootsig", "label-at-43", "no-name-is-a-name", "blank-is-a-name"):
            return None                                        # fatlabel, mlabel, blkid and DOS read the root's label alone
        b = self.boot_label
        if b == b"NO NAME    " and not self.has("no-name-is-a-name") or not b.strip(b" \0") and not self.has("blank-is-a-name"):
            return None
        return b.rstrip(b" ").hex()

    def free_count(self):
        if ("usefree" in self.o or self.has("info-count-trusted", "info-backup-trusted")) and self.info_free is not None and self.info_free <= self.max - 2:
            return self.info_free
        if self.has("info-count-unchecked") and self.info_free is not None:
            return self.info_free
        if self.has("free-from-chains"):
            def walked(s):                                        # a chain that cannot be walked holds nothing
                try:
                    return set(self.chain(s, None))
                except Eio:
                    return set()
            held, todo = walked(self.root) if self.fat32 else set(), [self.root if self.fat32 else None]
            while todo:
                try:
                    found = self.entries(todo.pop())
                except Eio:
                    continue
                for x in found:
                    s = self.start(x["raw"])
                    if s and x["raw"][:11] not in (b".          ", b"..         ") and s not in held:
                        held |= walked(s)
                        todo += [s] if x["raw"][11] & DIR else []
            return self.max - 2 - len(held)
        at, n = self.fat_at + self.copy * self.fatlen * self.ss, self.max
        if self.has("used-over-fat"):
            w = self.bits // 8 if self.bits > 12 else 0
            all_ = range(2, self.fatlen * self.ss * 8 // self.bits)
            return max(0, n - 2 - sum(1 for c in all_ if (num(self.rd(at + c * w, w)) & 0x0FFFFFFF if w else self.raw12(at, c))))
        if self.has("free-over-fat"):
            n = self.fatlen * self.ss * 8 // self.bits
        if self.has("bad-is-free"):
            return n - 2 - sum(1 for c in range(2, n) if (self.raw12(at, c) if self.bits == 12 else num(self.rd(at + c * self.bits // 8, self.bits // 8)) & 0x0FFFFFFF) not in (0, self.bad))
        if self.bits == 12:
            return sum(1 for c in range(2, n) if self.raw12(at, c) == 0)
        w, used, pos = self.bits // 8, 0, 2 * (self.bits // 8)
        mask = 0xFFFFFFFF if self.has("fat32-all-32-bits") else 0x0FFFFFFF
        while pos < n * w:
            if (n * w - pos) > 1 << 28:                           # a FAT of gigabytes: not counted
                return None
            d = self.rd(at + pos, min(1 << 20, n * w - pos))
            if not d:
                break
            if d.strip(b"\0"):
                used += sum(1 for v in struct.unpack(f"<{len(d) // w}{'I' if w == 4 else 'H'}", d[:len(d) // w * w]) if v & mask)
            pos += len(d)
        return n - 2 - used

    def raw12(self, at, n):
        if "t" not in self.cache:
            self.cache["t"] = self.rd(at, self.fatlen * self.ss) + b"\0\0"
        d = self.cache["t"]
        p = n * 3 // 2
        if p + 1 >= len(d):
            return 0
        v = d[p] | d[p + 1] << 8
        return v >> 4 if n & 1 else v & 0xFFF

    def all(self):
        """The whole result: {"refused": why} or {"volume": {...}, "tree": {...}}."""
        try:
            self.mount()
        except (Refused, Eio) as e:
            return {"refused": str(e) or type(e).__name__}
        except (ZeroDivisionError, struct.error, KeyError) as e:
            return {"refused": f"stops: {type(e).__name__}", "stops": True}
        except Endless:
            return {"refused": "does not come back", "stops": True}
        return {"volume": {"serial": self.serial, "label": self.label(), "cluster_size": self.cs, "clusters": self.max - 2, "free": self.free_count(),
                           "dirty": bool(self.state & 1), "bits": self.bits}, "tree": self.tree()}


for _n, _t in (x.split(": ", 1) for x in (Path(__file__).with_name("mistakes.txt")).read_text(encoding="utf-8").splitlines() if x and x[0] != "#"):
    mistake(_n, _t)


def main():
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    opts = sys.argv[2] if len(sys.argv) > 2 else ""
    r = Reader(sys.argv[1], opts, sys.argv[3:]).all()
    if "refused" in r:
        print("refused:", r["refused"])
        return 0
    print(r["volume"])
    for p, o in r["tree"].items():
        print(p, {k: (v[:12] if k == "sha" and v else v) for k, v in o.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
