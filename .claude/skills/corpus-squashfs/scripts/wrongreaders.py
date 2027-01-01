#!/usr/bin/env python3
"""A SquashFS reader that does what linux v7.3 fs/squashfs does, and readers with one mistake each on top of it.

Two uses. `predict`: the reader word (record-format section 7) that the driver's source gives for an image, to be held against what the VM
shows. And the proof of a line of catalog/squashfs/case-shows.tsv (break-shows.tsv for the breaks): the line's third column names a
mistake, and with it the case must read differently than without. It shares only the decompressors with the tally's parser.

What is compared is what a user of the reader sees (`shown`): under the case's own folder (/cases/<ID>), or for a case without one on the whole
volume, every path with its type, owner, mode, time, links, size, target, device, blocks, attributes and bytes, what an NFS handle opens, and
which calls fail. Which error it is does not count. Each pair of image and mistake gets a verdict: "other data", "right data" (what the volume
gives without the damage: the image is weak), "refuses what Linux reads", or "nothing". An error against an empty answer is nothing. A mistake
must also agree with the right reader on an image without the case (`agrees`; `make-designs.py check` looks for one).

Usage: wrongreaders.py IMAGE...                   the verdicts of the images' own cases; the slug is the file's name up to `-img0` or the suffix. Exit 1 when no
                                                  named reader shows anything
       wrongreaders.py --predict IMAGE...         the word the driver's source gives, and why
       wrongreaders.py --every IMAGE...           which of the mistakes read the image differently
"""
import bisect
import hashlib
import os
import re
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE / "buildcheck"))
sys.path.insert(1, str(ROOT / "tools" / "corpus" / "common"))
if __name__ == "__main__":
    os.environ.setdefault("CORPUS_MEMORY_GB", "3")
import memlimit  # noqa: E402,F401: a mistake here must not take the host's memory
import breaks  # noqa: E402
import casebook  # noqa: E402
from sqfs import SqfsError, decompress  # noqa: E402

SHOWS = ROOT / "catalog" / "squashfs" / "case-shows.tsv"
CATALOG = SHOWS.parent
BREAKS = SHOWS.with_name("break-shows.tsv")                    # the same of the breaks: the reader is the fourth column
META, NAME_LEN, PAGE = 8192, 256, 4096
NONE32, NONE64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF
KINDS = ("?", "dir", "file", "symlink", "blockdev", "chardev", "fifo", "socket")
PREFIX = {0: b"user.", 1: b"trusted.", 2: b"security."}
MOST = 200000                                                  # paths, before a tree that goes round is given up
READ_MOST = 64 << 20                                           # stored bytes of one file that are decoded


class Fault(Exception):
    """An error of a reader; `reading` is the one at work, and keeps where its errors were (`place`)"""
    reading = None

    def __init__(self, *a):
        super().__init__(*a)
        if Fault.reading is not None:
            Fault.reading.faults.append(Fault.reading.place)


class Refused(Fault):
    """The mount fails."""


class Bad(Fault):
    """A read the driver refuses, by its errno name."""


FAILS = (Refused, Bad, struct.error, IndexError, ValueError, KeyError, OverflowError, RecursionError, ZeroDivisionError)   # not MemoryError: that one ends the run


def superblock_at(path):
    """0, or where the design's image has its superblock: the first 4096-byte step with the magic"""
    with open(path, "rb") as f:
        head = f.read(1 << 20)
    if head[28:32] == b"\4\0\0\0" or head[:4] in (b"hsqs", b"HSQS"):
        return 0
    return next((n for n in range(0, len(head), 4096) if head[n:n + 4] == b"hsqs" and head[n + 28:n + 32] == b"\4\0\0\0"), 0)


class Right:
    """The driver. A mistake overrides one method or one value."""
    AT = 0                                                     # where the superblock is
    FIRST, MORE, NAME_MORE, INDEX_NAME_MORE = 3, 1, 1, 1       # a listing's length starts at 3; a header's count and a name's size say one less
    NAMES, LINK_MAX = NAME_LEN, PAGE
    HOLE = 0                                                   # bytes on the disk of a hole
    SAMPLE = 1 << 17                                           # bytes of a listing up to which every name is opened; of a longer one a part of them
    LAX = False                                                # without the checks of where the tables lie: a reader with a mistake seldom has them

    def __init__(self, path):
        self.AT = superblock_at(path)
        self.f = open(path, "rb")
        self.size = os.fstat(self.f.fileno()).st_size
        self.sb, self.place, self.faults, self.starts = None, ("superblock", 0), [], []
        self.labels = {}
        self.log, self.cache, self.icache, self.blocks, self.indexes, self.scans = [], {}, {}, {}, {}, {}

    def table_of(self, pos):
        """The structure that a byte of the volume is in"""
        if self.sb is None or pos < 96:
            return "superblock"
        if pos == 96 and self.sb["flags"] & 0x400:
            return "options"
        return next((n for at, n in reversed(self.starts) if pos >= at), "data")

    def know(self, name, *at):
        self.labels = {}                                       # block: its table, until another table is known
        self.starts = sorted([*self.starts, *((x, name) for x in at if x < NONE64)])

    # ---- bytes: block.c, cache.c
    def raw(self, pos, n):
        self.f.seek(self.AT + pos)
        b = self.f.read(n)
        if len(b) != n:
            raise Bad("EIO")
        return b

    def end(self):
        return self.used

    def table_bytes(self, pos, n):
        """squashfs_read_table"""
        self.place = self.table_of(pos), pos
        if n <= 0 or pos + n > self.end():
            raise Bad("EIO")
        return self.raw(pos, n)

    def header(self, h):
        """(compressed, length) of a metadata header"""
        return not h & 0x8000, h & 0x7FFF or 0x8000

    def next_block(self, pos, length):
        return pos + 2 + length

    xz_most = 1 << 32

    def dictionary(self, data):
        """xz_dec_lzma2_reset: a stream's dictionary is no larger than what the decoder was given (xz_wrapper.c: the option, else the block)"""
        if len(data) < 24 or data[:6] != b"\xfd7zXZ\0":
            return
        at, flags = 14, data[13]
        for _ in range(bool(flags & 0x40) + bool(flags & 0x80)):   # two sizes, each up to its first byte below 0x80
            while data[at] & 0x80:
                at += 1
            at += 1
        for _ in range((flags & 3) + 1):                       # x86 and its like come before lzma2
            if data[at] == 0x21 and 2 + (data[at + 2] & 1) << (data[at + 2] // 2 + 11) > self.xz_most:
                raise Bad("EIO")
            at += 2 + data[at + 1]

    def unpack(self, data, limit):
        if self.comp == 4:
            self.dictionary(data)
        try:
            return decompress(self.comp, data, limit)
        except SqfsError:
            raise Bad("EIO") from None

    def meta(self, pos):
        """(payload, position of the next block)"""
        got = self.cache.get(pos)
        if type(got) is tuple:
            if pos not in self.labels:
                self.labels[pos] = self.table_of(pos)
            self.place = self.labels[pos], pos
            return got
        self.place = self.table_of(pos), pos
        if pos not in self.cache:
            try:
                if pos + 2 > self.end():
                    raise Bad("EIO")
                compressed, n = self.header(struct.unpack("<H", self.raw(pos, 2))[0])
                if n > META or pos + 2 + n > self.end():
                    raise Bad("EIO")
                data = self.raw(pos + 2, n)
                self.cache[pos] = self.unpack(data, META) if compressed else data, self.next_block(pos, n)
            except Bad as e:
                self.log.append(f"metadata block {pos}")
                self.cache[pos] = e
        got = self.cache[pos]
        if isinstance(got, Bad):
            raise Bad(str(got))
        return got

    def read(self, at, n):
        """squashfs_read_metadata: (bytes, the place behind them); at: (block position, offset)"""
        pos, off = at
        if not 0 <= off < META:
            self.place = self.table_of(pos), pos
            raise Bad("EIO")
        out = b""
        while n:
            data, behind = self.meta(pos)
            if off >= len(data):
                raise Bad("EIO")
            part = data[off:off + n]
            out, off, n = out + part, off + len(part), n - len(part)
            if off == len(data):
                pos, off = behind, 0
        return out, (pos, off)

    def fields(self, at, fmt):
        b, at = self.read(at, struct.calcsize("<" + fmt))
        return struct.unpack("<" + fmt, b), at

    # ---- the mount: super.c, id.c, export.c, fragment.c, xattr_id.c
    def checks(self, sb):
        if sb["magic"] != 0x73717368:
            raise Refused("magic")
        minor = sb["minor"] - (1 << 16) if sb["minor"] >> 15 else sb["minor"]
        if sb["major"] != 4 or minor > 0:
            raise Refused("version")
        if sb["comp"] not in (1, 3, 4, 5, 6):
            raise Refused("compressor")
        if sb["used"] >> 63 or sb["used"] > self.size - self.AT:
            raise Refused("bytes_used")
        self.block_size(sb)
        self.layout(sb["root"] & 0xFFFF > META, "root offset")

    def block_size(self, sb):
        if sb["bs"] > 1 << 20 or sb["bs"] < PAGE or sb["log"] > 20 or sb["bs"] != 1 << sb["log"]:
            raise Refused("block size")

    def spot(self, pos):
        """A position on the disk, as it is stored or as the sum of a table's start and a place in the table"""
        return pos

    def words(self, start, n):
        """n index words"""
        return tuple(self.spot(x) for x in struct.unpack(f"<{n}Q", self.table_bytes(start, 8 * n)))

    def options(self, sb):
        """decompressor.c squashfs_decompressor_setup: the options block, parsed for xz and lz4 only"""
        data, self.xz_most = None, max(sb["bs"], META)
        if sb["flags"] & 0x400:
            data = self.meta(96)[0]
        if self.comp == 4 and data is not None:
            d = struct.unpack_from("<i", data)[0] if len(data) >= 8 else 0
            low = d & -d
            if d <= 0 or d not in (low, 3 * low):
                raise Refused("xz dictionary")
            self.xz_most = d
        if self.comp == 5 and (data is None or len(data) < 8 or struct.unpack_from("<I", data)[0] != 1):
            raise Refused("lz4 options")

    def index(self, start, count, size, what):
        """The words of an index array, and the checks every table but the fragments' has"""
        n = (count * size + META - 1) // META
        t = self.words(start, n)
        self.know(what, start, *t)
        for a, b in zip(t, [*t[1:], start]):
            self.layout(a >= b or b - a > META + 2, f"{what} index")
        return t

    def layout(self, wrong, what):
        """A check of where the tables lie"""
        if wrong and not self.LAX:
            raise Refused(what)

    def exact(self, what, start, count, size, end):
        self.layout(((count * size + META - 1) // META) * 8 != end - start, f"{what} length")

    def mount(self):
        k = ("magic", "inodes", "mtime", "bs", "fragments", "comp", "log", "flags", "ids", "major", "minor", "root", "used", "id_at", "xattr_at", "inode_at",
             "dir_at", "frag_at", "export_at")
        self.sb = sb = dict(zip(k, struct.unpack("<5I6H8Q", self.raw(0, 96))))
        self.asked = sb["inodes"]
        self.checks(sb)
        for x in k[13:]:
            sb[x] = sb[x] if sb[x] == NONE64 else self.spot(sb[x])
        self.used, self.bs, self.comp = sb["used"], sb["bs"], sb["comp"]
        self.know("inode", sb["inode_at"])
        self.know("dir", sb["dir_at"])
        try:
            self.options(sb)
            self.xattr_ids, self.xattr_index, self.frag_index, self.export_index = 0, None, None, None
            after = self.used
            if sb["xattr_at"] != NONE64:
                self.kv_at, self.xattr_ids, _ = struct.unpack("<QII", self.table_bytes(sb["xattr_at"], 16))
                self.kv_at = self.spot(self.kv_at)
                if not self.xattr_ids:
                    self.none_of("xattr ids")
            if self.xattr_ids:
                self.exact("xattr", sb["xattr_at"] + 16, self.xattr_ids, 16, self.used)
                n = (self.xattr_ids * 16 + META - 1) // META
                self.xattr_index = t = self.words(sb["xattr_at"] + 16, n)
                self.know("xattr", self.kv_at, sb["xattr_at"], *t)
                self.layout(any(a >= b or b - a > META + 2 for a, b in zip(t, [*t[1:], sb["xattr_at"]])) or self.kv_at >= t[0], "xattr index")
                after = self.kv_at
            if not sb["ids"]:
                self.none_of("ids")
            self.exact("id", sb["id_at"], sb["ids"], 4, after)
            self.id_index = self.index(sb["id_at"], sb["ids"], 4, "id")
            after = self.id_index[0] if self.id_index else after
            if sb["export_at"] != NONE64:
                if not sb["inodes"]:
                    raise Refused("inodes")
                self.exact("export", sb["export_at"], sb["inodes"], 8, after)
                self.export_index = self.index(sb["export_at"], sb["inodes"], 8, "export")
                after = self.export_index[0]
            if sb["fragments"]:
                n = (sb["fragments"] * 16 + META - 1) // META
                self.layout((sb["frag_at"] + 8 * n) % (1 << 64) > after, "fragment length")
                self.frag_index = self.words(sb["frag_at"], n)
                self.know("fragment", sb["frag_at"], *self.frag_index)
                self.layout(self.frag_index[0] >= sb["frag_at"], "fragment index")
                after = self.frag_index[0]
            self.layout(sb["dir_at"] > after or sb["inode_at"] >= sb["dir_at"], "table order")
            self.root = self.inode(sb["root"], None)
            if self.root["type"] != "dir":
                raise Refused("the root is no folder")
        except Bad as e:
            raise Refused(str(e)) from None

    def none_of(self, what):
        """A count that must not be 0"""
        raise Refused(what)

    # ---- inodes: inode.c
    def inode_ref(self, ref):
        return self.spot(self.sb["inode_at"] + (ref >> 16 & NONE32)), ref & 0xFFFF

    def owner(self, i):
        if i >= self.sb["ids"]:
            raise Bad("EINVAL")
        return self.fields((self.id_index[i // 2048], i % 2048 * 4), "I")[0][0]

    def fragment(self, n):
        if n >= self.sb["fragments"]:
            raise Bad("EIO")
        (at, size, _), _ = self.fields((self.frag_index[n // 512], n % 512 * 16), "QII")
        self.high_bits(size)
        return self.spot(at), size

    def high_bits(self, w):
        """The bits of a block's word above the one for `stored as it is`"""
        if w >> 25:
            raise Bad("EIO")

    def iget(self, ref, number):
        """The driver keeps an inode by the number its entry says"""
        if number not in self.icache:
            self.icache[number] = self.inode(ref, number)
        return self.icache[number]

    def inode(self, ref, number):
        try:
            return self.inode_read(ref)
        except Bad:
            self.log.append("Unable to read inode")
            raise

    def kind(self, kind):
        return kind

    def mode(self, mode):
        if mode & 0xF000:
            raise Bad("EIO")
        return mode

    def time(self, t):
        return t

    def nlink(self, i):
        return i["nlink"]

    def size_blocks(self, size, sparse):
        return (size - sparse + 511) % (1 << 64) >> 9

    def inode_read(self, ref):
        at = self.inode_ref(ref)
        (kind, mode, uid, gid, mtime, number), _ = self.fields(at, "HHHHII")
        kind, mode = self.kind(kind), self.mode(mode)
        self.number_checked(number)
        i = {"ref": ref, "kind": kind, "mode": mode & 0o7777, "uid": self.owner(uid), "gid": self.owner(gid), "mtime": self.time(mtime), "number": number, "blocks": 0,
             "xattr": NONE32, "rdev": None, "size": 0, "parent": None}
        h = "HHHHII"
        if kind in (2, 9):
            if kind == 2:
                v, i["list"] = self.fields(at, h + "IIII")
                i["start"], frag, off, i["size"] = v[6:]
                i["nlink"], i["blocks"] = 1, ((i["size"] - 1) >> 9) + 1
            else:
                v, i["list"] = self.fields(at, h + "QQQIIII")
                i["start"], i["size"], sparse, i["nlink"], frag, off, i["xattr"] = v[6:]
                i["size"] = self.file_size(i["size"])
                i["blocks"] = self.size_blocks(i["size"], sparse)
            i["frag"] = None
            if frag != NONE32:
                self.tail_checked(i["size"])
                i["frag"] = (*self.fragment(frag), off)
        elif kind == 1:
            v, _ = self.fields(at, h + "IIHHI")
            i["start"], i["nlink"], i["size"], i["offset"], i["parent"] = v[6:]
            i["index"] = None, 0
        elif kind == 8:
            v, behind = self.fields(at, h + "IIIIHHI")
            i["nlink"], i["size"], i["start"], i["parent"], n, i["offset"], i["xattr"] = v[6:]
            i["index"] = behind, n
        elif kind in (3, 10):
            v, i["target_at"] = self.fields(at, h + "II")
            i["nlink"], i["size"] = v[6:]
            if i["size"] > self.LINK_MAX:
                raise Bad("EINVAL")
            if kind == 10:
                _, x = self.read(i["target_at"], i["size"])
                i["xattr"] = self.fields(x, "I")[0][0]
        elif kind in (4, 5, 11, 12):
            v, _ = self.fields(at, h + ("II" if kind < 8 else "III"))
            i["nlink"], dev = v[6:8]
            i["rdev"] = self.device(dev)
            if kind > 7:
                i["xattr"] = v[8]
        elif kind in (6, 7, 13, 14):
            v, _ = self.fields(at, h + ("I" if kind < 8 else "II"))
            i["nlink"] = v[6]
            if kind > 7:
                i["xattr"] = v[7]
        else:
            raise Bad("EINVAL")
        i["type"] = KINDS[(kind - 1) % 7 + 1]
        i["count"] = 0
        if self.has_xattrs(i):
            i["list_at"], i["count"], n = self.xattr_id(i["xattr"])
            i["blocks"] += self.xattr_blocks(n)
        i["nlink"] = self.nlink(i)
        return i

    def file_size(self, size):
        if size >> 63:
            raise Bad("EINVAL")
        return size

    def number_checked(self, number):
        if not number:
            raise Bad("EINVAL")

    def tail_checked(self, size):
        """A file with a fragment has a tail"""
        if size % self.bs == 0:
            raise Bad("EINVAL")

    def has_xattrs(self, i):
        return i["xattr"] != NONE32 and self.xattr_index is not None

    def device(self, d):
        return d >> 8 & 0xFFF, d & 0xFF | d >> 12 & 0xFFF00

    def xattr_blocks(self, n):
        return ((n - 1) % (1 << 32) >> 9) + 1

    def xattr_id(self, n):
        if n >= self.xattr_ids:
            raise Bad("EINVAL")
        (ref, count, size), _ = self.fields((self.xattr_index[n // 512], n % 512 * 16), "QII")
        return self.kv_ref(ref), count, size

    def kv_ref(self, ref):
        return self.spot(self.kv_at + (ref >> 16 & NONE32)), ref & 0xFFFF

    # ---- folders: dir.c, namei.c
    def folder_at(self, i):
        return self.spot(self.sb["dir_at"] + i["start"]), i["offset"]

    def index_place(self, i, index, block):
        return self.spot(self.sb["dir_at"] + block), (index + i["offset"]) % META

    def index_of(self, i):
        """The index entries up to the first one that cannot be read: [(index, start_block, name)]"""
        if i["ref"] not in self.indexes:
            (at, n), out = i["index"], []
            for _ in range(n):
                try:
                    (index, block, size), at = self.fields(at, "III")
                    size = size + self.INDEX_NAME_MORE & NONE32
                    if size > self.NAMES:
                        self.bad_index()
                        break
                    name, at = self.read(at, size)
                except Bad:
                    self.bad_index()
                    break
                out.append((index, block, name))
            most, highest = [], b""                            # of the names up to each entry the highest: the first one above a name is where that is
            for _, _, name in out:
                highest = max(highest, name.split(b"\0")[0])
                most.append(highest)
            self.indexes[i["ref"]] = out, most
        return self.indexes[i["ref"]]

    def index_hit(self, most, name):
        """How many index entries come before the first above the name"""
        return bisect.bisect_right(most, name)

    def bad_index(self):
        """The driver goes on without the rest"""

    def start_at(self, i, name):
        """get_dir_index_using_name: (listing byte, place) of the last entry before the first whose name is above this one"""
        out, most = self.index_of(i)
        k = self.index_hit(most, name)
        if not k:                                              # an offset beyond a block, which readdir cannot read, is brought into it here
            pos, off = self.folder_at(i)
            return 0, (pos, self.lookup_offset(off))
        index, block, _ = out[k - 1]
        return index, self.index_place(i, index, block)

    def lookup_offset(self, off):
        return off % META

    def runs(self, i, where):
        """(listing byte behind the entry, name, type, reference, number); stops with Bad where the driver does"""
        length, at = where
        length += self.FIRST
        while self.more(length, i["size"]):
            (count, start, number), at = self.fields(at, "III")
            length += 12
            for _ in range(self.run_length(count, length, i)):
                (off, delta, kind, size), at = self.fields(at, "HhHH")
                size += self.NAME_MORE
                if size > self.NAMES:
                    raise Bad("EIO")
                name, at = self.entry_name(at, size)
                length += 8 + size
                yield length, name, kind, self.entry_ref(start, off), self.entry_number(number, delta)

    def more(self, length, size):
        """Does another header follow?"""
        return length < size

    def entry_name(self, at, size):
        return self.read(at, size)

    def run_length(self, count, length, i):
        count = count + self.MORE & NONE32
        if count > 256:
            raise Bad("EIO")
        return count

    def entry_ref(self, start, off):
        return start << 16 | off

    def entry_number(self, number, delta):
        return number + delta & NONE32

    def listing(self, i):
        """The names readdir gives; what stops it is a line in the log, no error"""
        out = []
        try:
            for _, name, kind, _, number in self.runs(i, (0, self.folder_at(i))):
                self.entry_type(kind)
                self.name_checked(name)
                out.append((self.listed(name), kind, number))
        except Bad:
            i["broke"] = True
            self.log.append("Unable to read directory block")
        return out

    def name_checked(self, name):
        """fs/readdir.c verify_dirent_name: an empty name or one with a slash ends the listing, and getdents fails"""
        if not name or b"/" in name:
            self.stuck = True
            raise Bad("EIO")
    stuck = False

    def entry_type(self, kind):
        if kind > 7:
            raise Bad("EIO")

    def listed(self, name):
        return name

    def key(self, name):
        """What must be alike for a name to be the one that is looked for: the length, and the bytes up to a 0"""
        return len(name), name.split(b"\0")[0]

    def above(self, name, other):
        """squashfs_lookup ends at the first name whose first byte is above this one's"""
        return other[:1] > name[:1]

    def scanned(self, i, where):
        """The entries from a place on, once: ({key: (which, reference, number)}, {first byte: the first with it}, whether it ends in an error)"""
        k = i["ref"], where
        if k not in self.scans:
            first, stops, bad, n = {}, {}, None, 0
            try:
                for _, name, _, ref, number in self.runs(i, where):
                    first.setdefault(self.key(name), (n, ref, number))
                    stops.setdefault(name[:1], n)
                    n += 1
            except Bad as e:
                bad = e
            self.scans[k] = first, stops, bad
        return self.scans[k]

    last = None, None, [], None

    def from_index(self, i, where):
        """(name, reference, number) of the entries from a place on, read as far as they are asked for"""
        if self.last[0] is not i or self.last[1] != where:
            self.last = i, where, [], self.runs(i, where)
        _, _, had, rest = self.last
        k = 0
        while True:
            if k == len(had):
                try:
                    _, n, _, ref, number = next(rest)
                    had.append((n, ref, number))
                except StopIteration:
                    return
                except Bad as e:
                    had.append(e)
            if isinstance(had[k], Bad):
                raise Bad(str(had[k]))
            yield had[k]
            k += 1

    def lookup(self, i, name):
        where = self.start_at(i, name)
        if where[0]:                                           # behind an index entry: only the last such scan is kept, for all would fill the memory
            try:
                for n, ref, number in self.from_index(i, where):
                    if self.above(name, n):
                        break
                    if self.key(n) == self.key(name):
                        return self.iget(ref, number)
            except Bad:
                self.log.append("Unable to read directory block")
                raise
            self.place = "dir", where[0]
            raise Bad("ENOENT")
        first, stops, bad = self.scanned(i, where)
        end, hit = min((k for c, k in stops.items() if self.above(name, c)), default=None), first.get(self.key(name))
        if hit and (end is None or hit[0] < end):
            return self.iget(hit[1], hit[2])
        if bad and end is None:
            self.log.append("Unable to read directory block")
            raise Bad(str(bad))
        self.place = "dir", 0
        raise Bad("ENOENT")

    # ---- data: file.c
    def word(self, w):
        """(compressed, stored bytes) of a block word"""
        self.high_bits(w)
        return not w & 1 << 24, w & 0xFFFFFF

    def stored(self, at, w, most):
        self.place = "data", at
        key = at, w
        if key not in self.blocks:
            compressed, n = self.word(w)
            try:
                if n <= 0 or not self.fits(n, most) or at + n > self.end():
                    raise Bad("EIO")
                data = self.raw(at, n)
                self.blocks[key] = self.unpack(data, most) if compressed else data
            except Bad as e:
                self.log.append(f"Failed to read block {at}")
                self.blocks[key] = e
        if isinstance(self.blocks[key], Bad):
            raise Bad(str(self.blocks[key]))
        return self.blocks[key]

    def fits(self, n, most):
        """The stored bytes of a block are no more than what it holds"""
        return n <= most

    def is_hole(self, w):
        return w == 0

    def short(self, data, want):
        """A block that holds less than the file needs"""
        raise Bad("EIO")

    def whole(self, data, want):
        """What of a block belongs to the file"""
        return data[:want]

    def hole(self, i):
        """A word 0: zeros"""

    def count(self, i):
        whole, tail = divmod(i["size"], self.bs)
        return whole + (tail > 0 and i["frag"] is None)

    def tail(self, i, n):
        at, size, off = i["frag"]
        return self.stored(at, size, self.bs)[off:off + n]

    def content(self, i):
        """[(offset, hash)] of the pieces that are no hole, runs of holes left out: a file of gigabytes without data costs nothing"""
        n, out, pos, left = self.count(i), [], i["start"], READ_MOST
        words, _ = self.read(i["list"], 4 * n) if n else (b"", None)
        for k, w in enumerate(struct.unpack(f"<{n}I", words)):
            want = min(self.bs, i["size"] - k * self.bs)
            if self.is_hole(w):
                self.hole(i)
                pos += self.HOLE
                continue
            self.word(w)
            left -= want
            if left > 0:
                data = self.stored(pos, w, self.bs)
                if len(data) < want:
                    data = self.short(data, want)
                if len(data) > want or w & 0xFFFFFF > want:    # copied up to the file's end; readahead logs it and the read goes on
                    self.longer()
                out.append((k * self.bs, self.digest(self.whole(data, want))))
            pos = self.advance(pos, w)
        t = i["size"] % self.bs
        if i["frag"] is not None and t:
            data = self.tail(i, t)
            if len(data) < t:
                data = self.short(data, t)
            out.append((i["size"] - t, self.digest(data)))
        return out

    def longer(self):
        self.log.append("block longer than the file")

    def advance(self, pos, w):
        return pos + (w & 0xFFFFFF)

    def digest(self, data):
        return hashlib.sha1(data.rstrip(b"\0")).hexdigest()[:16] if data.strip(b"\0") else "zeros"

    def target(self, i):
        """symlink.c; the link ends at a 0 byte"""
        return self.cut(self.read(i["target_at"], i["size"])[0])

    def cut(self, target):
        return target.split(b"\0")[0]

    # ---- attributes: xattr.c
    def prefix(self, kind):
        return None if kind & ~0x1FF else PREFIX.get(kind & 0xFF)

    def pairs(self, i):
        """The names listxattr gives, and what getxattr gives for each"""
        entries, at = [], i.get("list_at")
        for _ in range(i["count"]):
            (kind, n), at = self.fields(at, "HH")
            self.xattr_name(n)
            name, at = self.read(at, n)
            value_at = at
            (size,), at = self.fields(at, "I")
            _, at = self.read(at, size)
            entries.append((kind, name, value_at))
        out, first = {}, {}
        for kind, name, value_at in entries:
            first.setdefault((kind & 0xFF, name), (kind, value_at))
        for kind, name, _ in entries:
            p = self.prefix(kind)
            if p is not None:
                out[p + name] = self.value(*first[kind & 0xFF, name])
        return self.given(out, i)

    def xattr_name(self, n):
        """A name's size field: any"""

    def given(self, out, i):
        return out

    def value(self, kind, at):
        try:
            if kind & 0x100:
                (_, ref), _ = self.fields(at, "IQ")
                at = self.value_ref(ref)
            (size,), at = self.fields(at, "I")
            return self.shown(self.read(at, size)[0])
        except Bad as e:
            return str(e)

    def shown(self, b):
        return len(b), hashlib.sha1(b).hexdigest()[:16]

    def value_ref(self, ref):
        return self.kv_ref(ref)

    # ---- everything
    FIELDS = ("type", "mode", "uid", "gid", "mtime", "nlink", "size", "blocks", "rdev", "number")

    def one(self, i):
        out = {k: i[k] for k in self.FIELDS}
        out["errors"] = []

        def take(name, f):
            try:
                out[name] = f(i)
            except Bad as e:
                out["errors"].append((name, str(e)))
        if i["count"]:
            take("xattrs", self.pairs)
        if i["type"] == "file":
            take("content", self.content)
        if i["type"] == "symlink":
            take("target", self.target)
        if i["type"] == "dir":
            out["parent"] = i["parent"]
        return out

    def no_name(self, name):
        """A name that cannot be asked for"""
        return not name or len(name) > 256 or b"/" in name

    def path(self, at, name):
        """Where a name of a folder goes in the tree"""
        return at + "/" + name

    def child(self, folder, name):
        """The inode of a name that the listing gave"""
        return self.lookup(folder, name.split(b"\0")[0])

    def tree(self):
        """{path: what it shows}, "" the volume"""
        self.mount()
        out = {"": {"export": self.exports(), "time": self.time(self.sb["mtime"])}, "/": self.one(self.root)}
        self.icache[self.root["number"]] = self.root
        todo = [("", self.root, {self.root["ref"]})]
        while todo:
            at, folder, above = todo.pop(0)
            names = self.listing(folder)
            if folder.get("broke"):
                out[at or "/"]["broke"] = True
            if self.stuck:
                self.stuck = False
                out[at or "/"]["errors"].append(("readdir", "EIO"))
            step = folder["size"] // self.SAMPLE + 1               # the same names for every reader
            for name, kind, number in names:
                p, k = self.path(at, os.fsdecode(name)), 0
                if step > 1 and zlib.crc32(name) % step and p not in out:
                    out[p] = {"entry": kind, "ino": number, "errors": []}
                    continue
                while p in out:                                # a name that is there twice
                    k += 1
                    p = f"{at}/{os.fsdecode(name)}#{k}"
                try:
                    if name in (b".", b".."):                  # the VFS walks these itself
                        out[p] = {"entry": kind, "ino": number, "errors": []}
                        continue
                    if self.no_name(name):   # 256: seen on Linux 7.3 (SQUASHFS-VAL-NAME-003)
                        raise Bad("ENAMETOOLONG" if len(name) > 256 else "ENOENT")
                    child = self.child(folder, name)
                except Bad as e:
                    out[p] = {"entry": kind, "ino": number, "errors": [("lstat", str(e))]}
                    continue
                out[p] = {"entry": kind, "ino": number, **self.one(child)}
                if child["type"] == "dir":
                    if child["ref"] in above:
                        out[p]["errors"].append(("readdir", "ENDLESS"))
                    elif len(out) < MOST:
                        todo.append((p, child, above | {child["ref"]}))
        out[""]["log"] = sorted({x.rstrip("0123456789 ") for x in self.log})
        return out

    def export(self, n):
        if not 0 <= n < self.sb["inodes"]:
            self.place = "export", n
            raise Bad("EINVAL")
        return self.fields((self.export_index[n // 1024], n % 1024 * 8), "Q")[0][0]

    def exports(self):
        """{number: number of the inode its entry leads to, or the error}, of those that are not alike (the first 4096 are asked, and the last 8)"""
        if self.export_index is None:
            return None
        out = {}
        most = min(self.asked, 4096)
        for n in (*range(1, most + 1), *range(max(most, self.asked - 8) + 1, self.asked + 1)):
            try:
                got = self.inode_read(self.export(n - 1))["number"]
            except Bad as e:
                got = str(e)
            if got != n:
                out[n] = got
        return out


def predict(img, lookups=()):
    """(reader word, why); `lookups`: names of the root that are asked for though no listing has them"""
    r = Right(img)
    try:
        t = r.tree()
        root = r.root
    except Refused as e:
        return "refuses", str(e)
    except FAILS as e:
        return "refuses", f"{type(e).__name__} {e}"

    bad = [(p, x["errors"]) for p, x in t.items() if x.get("errors")]
    bad += [(p, (k, v)) for p, x in t.items() for k, v in (x.get("xattrs") or {}).items() if isinstance(v, str)]
    for name in lookups:
        try:
            r.lookup(root, name.encode())
        except Bad as e:
            bad.append((f"/{name}", e))
    if bad:
        return "error-on-access", str(bad[0])[:200]
    if r.log:
        return "warn-continue", r.log[0]
    return "reads-as-valid", ""


def slugged(name):
    return re.sub(r"(?<!^)([A-Z]|(?<=[a-z])\d+)", r"-\1", name).lower()


def readers():
    out, todo = {}, [Right]
    while todo:
        c = todo.pop()
        todo += c.__subclasses__()
        if c is not Right:
            out[slugged(c.__name__)] = c
    return out


def look(img, cls, lax=True, faults=None, sample=None):
    """The tree one reader finds; {} when it stops at an error. A reader with a mistake (`lax`) does not check where the tables lie: what it
    gives must come from its mistake, not from a check of the driver's that a wrong value sets off. `faults` takes where its errors were.
    `sample`: how much of a long listing is opened, in place of the reader's own SAMPLE."""
    r = cls(img)
    r.SAMPLE = sample or r.SAMPLE
    r.LAX = lax and cls.__name__ in _MISTAKEN
    Fault.reading = r
    try:
        return r.tree()
    except FAILS:
        return {}
    finally:
        Fault.reading = None
        if faults is not None:
            faults += r.faults
        r.f.close()


OWN = {"DIR": {"dir", "inode"}, "NAME": {"dir"}, "XATTR": {"xattr", "inode"}, "FRAG": {"fragment", "data"}, "FILE": {"data", "inode", "fragment"},
       "OWNER": {"id", "inode"}, "INODE": {"inode"}, "SYMLINK": {"inode"}, "SPECIAL": {"inode"}}

OWN_OF = {}                                                    # {feature-number: tables}: a case whose first error may lie elsewhere


def elsewhere(case, right, wrong):
    """The structure of a reader's first error that the right one does not have, when the case is not about it; "" when it is"""
    known = set(right)
    first = next((p for p in wrong if p not in known), None)
    mine = OWN_OF.get(case, OWN.get(area_of(case)))
    return first[0] if first and mine and first[0] not in mine and first[0] not in ("superblock", "mistake") else ""


def area_of(case):
    return case.split("-")[2]


def is_break(slug):
    """Whether a design is that of a broken case: break-shows.tsv names it"""
    return BREAKS.is_file() and any(x.split("\t")[0].lower() == slug for x in BREAKS.read_text(encoding="utf-8").splitlines()[1:])


def named(slug=""):
    """{case: [reader, ...]} of the lines that name one; for the design of a break those of that break"""
    out = {}
    broken = is_break(slug)
    entry = breaks.BREAKS.get(slug.upper())
    if entry is not None:
        return {slug.upper(): [entry["reader"]]} if entry["reader"] else {}
    p = BREAKS if broken else SHOWS
    for x in p.read_text(encoding="utf-8").splitlines()[1:] if p.is_file() else []:
        c = x.split("\t")
        if broken:
            if len(c) > 3 and c[3] and c[0].lower() == slug:
                out[c[0]] = c[3].split(",")
        elif len(c) > 2 and c[2]:
            out[c[0]] = c[2].split(",")
    return out


def of_case(tree, case):
    """What the tree holds in the case's folder; a disk that was built under an older name has the folder of that name (names.tsv)"""
    homes = [f"/cases/{n}" for n in casebook.folders(CATALOG, case)]
    return {p: x for p, x in tree.items() if any(p == home or p.startswith(home + "/") for home in homes)}


ZEROS = "silent zeros"                                         # where Linux gives data, zeros or nothing, and no error
OPENS = "opens what has to be refused"                         # a check that a reader has to make, and the files behind it as they were
OTHER, RIGHT, REFUSES, NOTHING, ASTRAY = "other data", "right data", "refuses what Linux reads", "nothing", "stops elsewhere"
NO_PROOF = (RIGHT, NOTHING, ASTRAY)
SEEN = ("entry", "type", "mode", "uid", "gid", "mtime", "nlink", "size", "blocks", "rdev", "number", "xattrs", "content", "target")
WHERE = {"xattrs": "listxattr", "content": "read", "target": "readlink"}   # what fails when a value is not there


def shown(tree):
    """What a user of the reader sees of a tree: per path the names, attributes, data and which calls fail; no log, no parent, no volume time.
    "" is what a file handle opens (NFS). None for a volume that is refused."""
    if not tree:
        return None
    out = {}
    for p, x in tree.items():
        if p:
            out[p] = {k: x[k] for k in SEEN if k in x}
            for k, v in list(out[p].get("xattrs", {}).items()):   # a value that fails is an error, not a value
                if isinstance(v, str):
                    out[p]["xattrs"] = {**out[p]["xattrs"], k: None}
            out[p]["fails"] = {WHERE.get(n, n) for n, _ in x.get("errors") or []}
            out[p]["broke"] = x.get("broke", False)
    by_handle = (tree.get("") or {}).get("export")
    if by_handle is not None:
        out[""] = {"handles": {n: g if isinstance(g, int) else None for n, g in by_handle.items()}, "fails": set(), "broke": False}
    return out


def verdict(right, wrong, base=None):
    """(OTHER | RIGHT | REFUSES | NOTHING, where it shows). Data where the right reader gives an error counts when there is some; none is
    nothing. `base`: what the right reader gives before the form or the damage was put in; the same from the wrong one is the right data."""
    r, w, b = shown(right), shown(wrong), shown(base) if base else None
    if w is None:
        return (NOTHING, "both refuse") if r is None else (REFUSES, "the volume")
    if r is None:
        held = sorted(p for p in w if p not in ("", "/"))      # a name is data that a user sees
        if not held:
            return NOTHING, "an empty tree where Linux refuses"
        if b is None:                                          # a valid form that Linux does not take: who reads the files is right
            return RIGHT, "the files of a volume that Linux refuses"
        return (RIGHT, "all of the unbroken volume") if w == b else (OTHER, held[0])
    other, refused, sound = None, None, []
    for p in sorted(set(r) | set(w), key=lambda p: (not p, p)):   # the handles last
        if p not in r:
            sound.append(b is not None and w[p] == b.get(p))
            other = other or (p, "a name that Linux does not give")
        elif p not in w:
            up = p.rsplit("/", 1)[0] or "/"
            if (w.get(up) or {}).get("fails") or (w.get(up) or {}).get("broke") and not (r.get(up) or {}).get("broke"):
                refused = refused or (p, "not listed after an error")
            else:
                sound.append(False)
                other = other or (p, "the name is missing")
        elif r[p] != w[p]:
            x, y = r[p], w[p]
            if y["fails"] - x["fails"]:
                refused = refused or (p, "fails: " + ", ".join(sorted(y["fails"] - x["fails"])))
            elif y["broke"] and not x["broke"]:                # Linux only logs it; a listing that cannot be read is an error of any other reader
                refused = refused or (p, "the listing breaks off")
            for k in sorted((set(x) | set(y)) - {"fails", "broke"}):
                u, v = x.get(k), y.get(k)
                if u == v or WHERE.get(k) in y["fails"] or "lstat" in y["fails"]:
                    continue
                if k == "handles":                             # only those that are not alike are told: one that does not open, and opens for Linux
                    if any(z is None and n not in (u or {}) for n, z in (v or {}).items()):
                        refused = refused or (p, "handles: " + str({n: z for n, z in v.items() if z is None})[:60])
                    v = {n: z for n, z in (v or {}).items() if z is not None or n in (u or {})}
                    if u == v:
                        continue
                if k in ("xattrs", "handles") and u and v and any(v.get(n, 0) is None and u.get(n) is not None for n in u):
                    refused = refused or (p, k)
                    u, v = ({n: z for n, z in d.items() if (u.get(n), v.get(n)) and v.get(n, 0) is not None} for d in (u, v))
                    if u == v:
                        continue
                if WHERE.get(k) in x["fails"] or "lstat" in x["fails"]:
                    if v in (None, [], {}, b"", 0) or k == "content" and all(z == "zeros" for _, z in v):
                        continue                               # nothing, or zeros, where Linux gives an error
                    sound.append(b is not None and v == (b.get(p) or {}).get(k))
                else:
                    sound.append(False)
                other = other or (p, f"{k}: {str(v)[:60]} for {str(u)[:60]}")
    if other:
        return (RIGHT if sound and all(sound) else OTHER), ": ".join(other)
    return (REFUSES, ": ".join(refused)) if refused else (NOTHING, "")


DATA = {"content", "size", "blocks"}
# what a user sees go wrong when the mistake is in the case's own structure; an area that is not here is about the whole volume
SHOWS_IN = {"XATTR": {"xattrs"}, "OWNER": {"uid", "gid"}, "SPECIAL": {"rdev", "type", "entry"}, "SYMLINK": {"target", "size"},
            "FRAG": DATA, "FILE": DATA, "COMPRESS": DATA,
            "DIR": {"names", "lookup", "type", "number", "entry", "size", "nlink"}, "NAME": {"names", "lookup", "type", "number", "entry", "size"}}

SHOWS_IN_CASE = {**{c: {"nlink"} for c in ("SQUASHFS-VAL-SPECIAL-004", "SQUASHFS-VAL-SPECIAL-006", "SQUASHFS-VAL-SYMLINK-006")},
                 **{f"SQUASHFS-VAL-INODE-{n}": {"mtime"} for n in ("012", "013", "014")},
                 "SQUASHFS-VAL-SYMLINK-007": {"xattrs"}, "SQUASHFS-VAL-SYMLINK-011": {"lookup"}, "SQUASHFS-VAL-FILE-002": {"content", "entry", "type", "names", "lookup"}}


def left_out(k, right, wrong):
    """Whether a value is only less than the right one: zeros for data, attributes or handles that are missing, an empty target, no time"""
    if k == "content":
        return bool(right) and {c for c in wrong or [] if c[1] != "zeros"} <= set(right)
    if k in ("xattrs", "handles"):
        return bool(right) and set((wrong or {}).items()) < set(right.items())
    return wrong is None or wrong == b"" != right


def differs(right, wrong):
    """(what differs, whether all of it is silence: `left_out`; the count of blocks follows the data)"""
    r, w, out, zeros = shown(right) or {}, shown(wrong) or {}, set(), True
    for p in set(r) | set(w):
        if p not in r or p not in w:
            out.add("names" if p else "handles")               # "" holds what the handles gave
            zeros &= not p and p in r
            continue
        x, y = r[p], w[p]
        if "lstat" in x["fails"] ^ y["fails"]:
            out.add("lookup")
            zeros = False
            continue
        for k in (set(x) | set(y)) - {"fails", "broke"}:
            if x.get(k) != y.get(k):
                out.add(k)
                if k != "blocks":
                    zeros &= WHERE.get(k) not in y["fails"] and left_out(k, x.get(k), y.get(k))
        if y["broke"] != x["broke"]:
            out.add("names")
            zeros = False
    return out, bool(out - {"blocks"}) and zeros


def keeps(img, case):
    """Whether a volume has the structure that the case is about, so that a reader that is right on it can go wrong by the case's value alone"""
    r, area = Right(img), area_of(case)
    try:
        tree = r.tree()
    except FAILS:
        return False
    own = [x for p, x in tree.items() if p not in ("", "/")]
    files = [x for x in own if x.get("type") == "file" and any(h != "zeros" for _, h in x.get("content") or [])]
    kinds = {x.get("type") for x in own}
    return len(own) > 0 and {"XATTR": lambda: any(x.get("xattrs") for x in tree.values()), "DIR": lambda: len(own) > 1, "NAME": lambda: len(own) > 1,
                             "FRAG": lambda: files and r.sb["fragments"] > 0, "FILE": lambda: files, "COMPRESS": lambda: files,
                             "SYMLINK": lambda: "symlink" in kinds, "SPECIAL": lambda: kinds & {"blockdev", "chardev", "fifo", "socket"}}.get(area, lambda: True)()


def proofs(img, cases, slug="", base=None):
    """[(case, reader, verdict, where it shows)] of the named readers on an image"""
    want, broken = named(slug), is_break(slug)
    if not set(cases) & set(want):
        return []
    all_of, wrong, out, ours, theirs = readers(), {}, [], [], {}
    right = first = look(img, Right, faults=ours)
    before = look(base, Right) if base else None
    for case in sorted(set(cases) & set(want)):
        for r in want[case]:
            if r not in wrong:
                wrong[r] = look(img, all_of[r], faults=theirs.setdefault(r, []))
            # a slow reader opens fewer names, and the right one then the same
            right = first if all_of[r].SAMPLE == Right.SAMPLE else look(img, Right, sample=all_of[r].SAMPLE)
            a, b = of_case(right, case), of_case(wrong[r], case)
            if broken or len(a) < 2:                  # no folder, or an empty one: the case is the volume's
                a, b = right, wrong[r]
            v, where = verdict(a, b, before)
            if v == NOTHING and any("type" not in x and not x.get("errors") for p, x in right.items() if p):   # not in the sample: all of it
                more = 1 << 62 if all_of[r].SAMPLE == Right.SAMPLE else all_of[r].SAMPLE << 3   # a slow one: eight times as many
                v, where = verdict(look(img, Right, sample=more), look(img, all_of[r], sample=more), before)
            if broken and v == RIGHT and not right and case.split("-")[1] == "CHK":
                v = OPENS
            if a is right:
                strict = verdict(a, look(img, all_of[r], lax=False), before)[0]
                where += f" [with the driver's checks of the tables: {strict}]" if strict != v else ""
            if v == OTHER:
                fields, zeros = differs(a, b)
                mine = None if broken else SHOWS_IN_CASE.get(case) or SHOWS_IN.get(area_of(case))
                if mine and not mine & fields:
                    v, where = ASTRAY, f"goes wrong in {', '.join(sorted(fields))}, which the case is not about: {where}"
                elif zeros:
                    v = ZEROS
            if v == REFUSES:
                fault = next((p for p in theirs[r] if p not in set(ours)), ("mistake", 0))
                where = ("too strict: " if fault[0] == "mistake" else "an error at a wrong place: ") + where
            at = elsewhere(case, ours, theirs[r]) if v == REFUSES and not broken else ""
            out.append((case, r, ASTRAY, f"stops in the {at} table, which the case is not about") if at else (case, r, v, where))
    return out


NOBODY = {}


def same(img, cases, slug="", base=None):
    """[(case, readers)] for which no named reader shows its user anything else than the right one does, or only what the volume held before
    the form or the damage was put in (`base`). A case with several readers has them for several images (its variants): one is enough here."""
    if slug in NOBODY:
        return []
    got = {}
    for case, r, v, _ in proofs(img, cases, slug, base):
        got.setdefault(case, []).append((r, v))
    return [(c, ",".join(f"{r}: {v}" for r, v in x)) for c, x in got.items() if all(v in NO_PROOF for _, v in x)]


def agrees(reader, imgs):
    """The first of the images on which the reader gives its user what the right one gives: images that do not hold its case. A reader that is
    wrong on every image proves nothing about one."""
    cls = readers()[reader]
    for img in imgs:
        right = shown(look(img, Right))
        if right is not None and right == shown(look(img, cls)):
            return img
    return None


def main():
    import json
    args = sys.argv[1:]
    imgs = [x for x in args if not x.startswith("--")]
    if "--predict" in args:
        for img in imgs:
            print(Path(img).name, *predict(img), sep="\t", flush=True)
        return 0
    if "--every" in args:
        for img in imgs:
            right = look(img, Right)
            print(Path(img).name, " ".join(n for n, c in sorted(readers().items()) if verdict(right, look(img, c))[0] != NOTHING), sep="\t")
        return 0
    failed, ever = 0, {}
    for img in imgs:
        slug = re.sub(r"(-img\d+)?\.\w+$", "", Path(img).name)
        d = json.loads((ROOT / "catalog" / "squashfs" / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
        cases = {c for x in (d.get("source") or []) + (d.get("steps") or []) for c in x.get("case") or []}
        got = proofs(img, cases, slug)
        for c, r, v, where in got:
            ever.setdefault((c, r), set()).add(v)
            print(f"{slug}\t{c}\t{r}\t{v}\t{where}")
        for c in sorted({x[0] for x in got}):
            if all(v == NOTHING for x, _, v, _ in got if x == c):
                failed += 1
                print(f"{slug}\t{c}\tNO READER SHOWS IT")
    never = [k for k, v in ever.items() if v == {NOTHING}]
    for c, r in never:
        print(f"{c}\t{r}\tshows on none of these images")
    print(f"wrongreaders: {len(ever)} pairs of case and reader, {failed} images that no reader of the case misreads, {len(never)} readers that never show")
    return 1 if failed or never else 0


# ---- the mistakes -------------------------------------------------------------------------------------------------------------------
# Each is something a reader could do whose author believes what the text says.

def _own():
    """The error is the mistake itself, not a place that a wrong value led to"""
    if Fault.reading is not None:
        Fault.reading.place = "mistake", 0


def _bad(yes):
    if yes:
        _own()
        raise Bad("EIO")


def _no(yes):
    if yes:
        _own()
        raise Refused("the mistake")


def mistake(says, **over):
    """One value or method of the driver's that is another"""
    return lambda name: type(name, (Right,), {"__doc__": says, **over})


def changes(says, change):
    """The superblock as `change` leaves it, once the driver's checks are done"""
    def checks(self, sb):
        Right.checks(self, sb)
        change(self, sb)
    return mistake(says, checks=checks)


def fails(says, when):
    """A mount refused when `when` holds, before the driver's checks"""
    return mistake(says, checks=lambda self, sb: _no(when(self, sb)) or Right.checks(self, sb))


def _fragment_table(self, sb):
    if not sb["fragments"]:
        _no(sb["frag_at"] == NONE64 or struct.unpack("<Q", self.raw(sb["frag_at"], 8))[0] >= sb["frag_at"])


def _flag_table(bit, absent, key):
    """The flag alone says whether a table is there; `absent`: what the flag says is that there is none, and a table that is not there then
    needs no flag (mksquashfs does not set it when nothing has an attribute)"""
    def change(self, sb):
        there = bool(sb["flags"] & bit) != absent
        _no(there and sb[key] == NONE64 and not absent)
        if not there:
            sb[key] = NONE64
    return change


def _in_table(table, compressed):
    """Bit 15 is not looked at in the code of one table"""
    def header(self, h):
        c, n = Right.header(self, h)
        return (compressed if self.place[0] == table else c), n
    return header


MISTAKES = {
    # the listing
    "CountAsIs": mistake("a header's count is the number of its entries", MORE=0),
    "NameSizeAsIs": mistake("a name's size field is its length", NAME_MORE=0, INDEX_NAME_MORE=0),
    "IndexNameSizeAsIs": mistake("the size field of a name in the index is its length", INDEX_NAME_MORE=0),
    "SizeAsIs": mistake("a folder's file_size is the length of its listing", FIRST=0),
    "Name255": mistake("a name has at most 255 bytes", NAMES=255),
    "Name127": mistake("a name's size is a signed byte", NAMES=127),
    "AnyNameLength": mistake("a name may have any length", NAMES=1 << 16),
    "AnyType": mistake("an entry's type is not looked at", entry_type=lambda self, kind: None),
    "FileAndFolderTypes": mistake("an entry is a folder, a file or a link", entry_type=lambda self, kind: _bad(not 1 <= kind <= 3)),
    "TypeZeroRefused": mistake("no entry has type 0", entry_type=lambda self, kind: _bad(not 1 <= kind <= 7)),
    "DirOffsetIgnored": mistake("a listing begins where its metadata block does", folder_at=lambda self, i: (self.sb["dir_at"] + i["start"], 0)),
    "DirStartIgnored": mistake("every listing is in the first metadata block", folder_at=lambda self, i: (self.sb["dir_at"], i["offset"])),
    "DeltaUnsigned": mistake("the difference of the inode numbers is unsigned", entry_number=lambda self, n, d: n + (d & 0xFFFF) & NONE32),
    "DeltaIgnored": mistake("all entries of a header have its inode number", entry_number=lambda self, n, d: n),
    "InodeBlockIgnored": mistake("every inode is in the first metadata block", inode_ref=lambda self, ref: (self.sb["inode_at"], ref & 0xFFFF)),
    "InodeOffset12": mistake("an inode's offset has 12 bits", inode_ref=lambda self, ref: (self.sb["inode_at"] + (ref >> 16 & NONE32), ref & 0xFFF)),
    "WrapRefused": mistake("a count above 255 is an error, before the 1 is added", run_length=lambda self, c, n, i: _bad(c > 255) or c + 1),
    "NameToNul": mistake("a name ends at its first 0 byte", listed=lambda self, name: name.split(b"\0")[0]),
    "DotsLeftOut": mistake("the entries . and .. are not shown", listing=lambda self, i: [e for e in Right.listing(self, i) if e[0] not in (b".", b"..")]),
    # the lookup
    "IndexIgnored": mistake("a lookup reads the whole listing", start_at=lambda self, i, name: (0, self.folder_at(i))),
    "IndexTooFar": mistake("the place is the first index name above the wanted one", SAMPLE=1 << 12, index_hit=lambda self, m, name: min(bisect.bisect_right(m, name) + 1, len(m))),
    "IndexOffsetIgnored": mistake("an index entry's place in its block is index mod 8192, without the listing's own offset",
                                  index_place=lambda self, i, index, block: (self.sb["dir_at"] + block, index % META)),
    "IndexBlockIgnored": mistake("an index entry's place is in the listing's first block",
                                 index_place=lambda self, i, index, block: (self.sb["dir_at"] + i["start"], (index + i["offset"]) % META)),
    "IndexStrict": mistake("an index entry that cannot be read is an error of the folder", bad_index=lambda self: _bad(True)),
    "EightBytes": mistake("names are alike when their first 8 bytes are", key=lambda self, name: name[:8]),
    "CaseBlind": mistake("upper and lower case are alike", key=lambda self, name: name.lower()),
    "DotNamesLeftOut": mistake("a name that begins with a dot is . or ..", listing=lambda self, i: [e for e in Right.listing(self, i) if e[0][:1] != b"."]),
    "NamesTrimmed": mistake("spaces and line ends around a name are not part of it", listed=lambda self, name: name.strip()),
    "SignedBytes": mistake("names are ordered by signed bytes", above=lambda self, name, o: (o or b"\0")[0] ^ 128 > (name or b"\0")[0] ^ 128),
    # inodes
    "ExtendedRefused": mistake("there are the basic inode types only", kind=lambda self, k: _bad(k > 7) or k),
    "SpecialRefused": mistake("there are files, folders and links only", kind=lambda self, k: _bad(k in (4, 5, 6, 7, 11, 12, 13, 14)) or k),
    "TypeFromMode": mistake("the mode has the type bits", mode=lambda self, m: _bad(not m & 0xF000) or m),
    "ModeTypeAllowed": mistake("the mode's type bits do no harm", mode=lambda self, m: m & 0o7777),
    "ModeNineBits": mistake("the mode has nine bits", mode=lambda self, m: Right.mode(self, m) & 0o777),
    "ModeZeroDefault": mistake("mode 0 says nothing, 0755 is meant", mode=lambda self, m: Right.mode(self, m) or 0o755),
    "SignedTime": mistake("a time is a signed number", time=lambda self, t: t - (1 << 32) if t >> 31 else t),
    "ZeroTimeUnset": mistake("time 0 says nothing", time=lambda self, t: t or None),
    "TimeOfVolume": mistake("everything has the time of the volume", time=lambda self, t: self.sb["mtime"]),
    "NlinkFixed": mistake("a folder has two links and anything else one", nlink=lambda self, i: 2 if i["type"] == "dir" else 1),
    "NlinkAtLeastOne": mistake("no inode has 0 links", nlink=lambda self, i: i["nlink"] or 1),
    "NlinkSigned": mistake("the link count is a signed number", nlink=lambda self, i: _bad(i["nlink"] >> 31) or i["nlink"]),
    "NoCache": mistake("an inode is known by its place, not its number", iget=lambda self, ref, number: self.inode(ref, number)),
    "OldDev": mistake("a device number has 8 bits for each part", device=lambda self, d: (d >> 8 & 0xFF, d & 0xFF)),
    "KernelDev": mistake("a device number is major << 20 | minor", device=lambda self, d: (d >> 20, d & 0xFFFFF)),
    "ZeroDevRefused": mistake("a device number is not 0", device=lambda self, d: _bad(not d) or Right.device(self, d)),
    "BlocksWithoutXattrs": mistake("st_blocks counts the data only", xattr_blocks=lambda self, n: 0),
    "SparseIgnored": mistake("st_blocks is the size, holes or not", size_blocks=lambda self, size, sparse: (size + 511) >> 9),
    # ids
    "OwnerFilesFolders": mistake("only files and folders have an owner", inode_read=lambda self, ref: (lambda i: i if i["type"] in ("dir", "file") else {**i, "uid": 0, "gid": 0})(
        Right.inode_read(self, ref))),
    "FragmentNoneUsed": mistake("0xFFFFFFFF is a fragment like any other", inode_read=lambda self, ref: (lambda i: _bad(i["type"] == "file" and i["frag"] is None) or i)(
        Right.inode_read(self, ref))),
    "IdsDirect": mistake("the inode holds the uid itself", owner=lambda self, i: i),
    "IdsFromOne": mistake("the first id has the index 1", owner=lambda self, i: _bad(i == 0) or Right.owner(self, i - 1)),
    "Ids16": mistake("an id has 16 bits", owner=lambda self, i: Right.owner(self, i) & 0xFFFF),
    "IdsSigned": mistake("an id is a signed number", owner=lambda self, i: _bad(Right.owner(self, i) >> 31) or Right.owner(self, i)),
    "IdsOneBlock": mistake("the ids are in one metadata block", owner=lambda self, i: self.fields((self.id_index[0], i * 4), "I")[0][0]),
    # links
    "LinkEndsWithNul": mistake("symlink_size counts a 0 byte at the end", cut=lambda self, t: t[:-1]),
    "LinkWhole": mistake("the target is all its bytes, a 0 byte too", cut=lambda self, t: t),
    "LinkBelowPage": mistake("a target is shorter than a page", LINK_MAX=PAGE - 1),
    "Link1024": mistake("a target has at most 1024 bytes", LINK_MAX=1024),
    "LinkAnyLength": mistake("a target may have any length", LINK_MAX=1 << 32),
    # data
    "HoleRefused": mistake("a block of no bytes is an error", hole=lambda self, i: _bad(True)),
    "HoleInBasicRefused": mistake("only an extended file has holes", hole=lambda self, i: _bad(i["kind"] == 2)),
    "HoleTakesRoom": mistake("a hole has its place among the stored blocks", HOLE=4096),
    "Size20Bits": mistake("a stored size has 20 bits", word=lambda self, w: (not w & 1 << 24, w & 0xFFFFF)),
    "DataNeverRaw": mistake("every block is compressed", word=lambda self, w: (True, w & 0xFFFFFF)),
    "DataAlwaysRaw": mistake("no block is compressed", word=lambda self, w: (False, w & 0xFFFFFF)),
    "DataRawByFlag": mistake("the superblock's flag says whether data is compressed", word=lambda self, w: (not self.sb["flags"] & 2, w & 0xFFFFFF)),
    "LongerRefused": mistake("the last block holds no more than the file has left", longer=lambda self: _bad(True)),
    "OneWordMore": mistake("a file has a word for the tail, in a fragment or not", count=lambda self, i: i["size"] // self.bs + 1),
    "TailBlockLost": mistake("a tail is always in a fragment", count=lambda self, i: i["size"] // self.bs),
    "TailDropped": mistake("a tail in a fragment is not read", tail=lambda self, i, n: bytes(n)),
    "TailAtZero": mistake("a tail begins at the start of its fragment block", tail=lambda self, i, n: self.stored(*i["frag"][:2], self.bs)[:n]),
    "FragmentRawByFlag": mistake("the superblock's flag says whether fragment blocks are compressed",
                                 tail=lambda self, i, n: self.stored(i["frag"][0], i["frag"][1] & 0xFFFFFF | (self.sb["flags"] & 8) << 21, self.bs)[i["frag"][2]:][:n]),
    "EmptyFragmentIsHole": mistake("a fragment block of no bytes holds zeros",
                                   tail=lambda self, i, n: Right.tail(self, i, n) if i["frag"][1] & 0xFFFFFF else bytes(n)),
    "EmptyFragmentIsRaw": mistake("a fragment block of no bytes lies there as it is, up to the end of the volume", short=lambda self, data, want: data,
                                  tail=lambda self, i, n: Right.tail(self, i, n) if i["frag"][1] & 0xFFFFFF else self.raw(i["frag"][0], min(i["frag"][2] + n, self.end() - i["frag"][0]))[i["frag"][2]:]),
    "FragmentsOneBlock": mistake("the fragment entries are in one metadata block",
                                 fragment=lambda self, n: self.fields((self.frag_index[0], n * 16), "QII")[0][:2]),
    "FragmentUnusedChecked": mistake("the unused word of a fragment entry is 0",
                                     fragment=lambda self, n: _bad(self.fields((self.frag_index[n // 512], n % 512 * 16), "QII")[0][2]) or Right.fragment(self, n)),
    # metadata blocks
    "MetaNeverRaw": mistake("every metadata block is compressed", header=lambda self, h: (True, h & 0x7FFF or 0x8000)),
    "MetaAlwaysRaw": mistake("no metadata block is compressed", header=lambda self, h: (False, h & 0x7FFF or 0x8000)),
    **{f"{t.title()}{n}Raw": mistake(f"the {t} table's blocks are {x}", header=_in_table(t, c))
       for t in ("dir", "fragment", "id", "export", "xattr") for n, x, c in (("Never", "compressed", True), ("Always", "stored as they are", False))},
    "MetaRawByFlag": mistake("the superblock's flag says whether metadata is compressed", header=lambda self, h: (not self.sb["flags"] & 1, h & 0x7FFF or 0x8000)),
    "MetaBelow8192": mistake("a stored metadata block has fewer than 8192 bytes", header=lambda self, h: _bad(h & 0x7FFF == META) or Right.header(self, h)),
    "MetaAboveOne": mistake("a metadata block has more than one byte", header=lambda self, h: _bad(h & 0x7FFF == 1) or Right.header(self, h)),
    "MetaEvery8194": mistake("the next metadata block is 8194 bytes on", next_block=lambda self, pos, n: pos + 2 + META),
    # attributes
    "XattrRawByInodes": mistake("the flag for the inode table says whether the attributes are compressed", header=lambda self, h: (
        (not self.sb["flags"] & 1, h & 0x7FFF or 0x8000) if self.place[0] == "xattr" else Right.header(self, h))),
    "EntryBlockIgnored": mistake("the inodes that the entries name are in the first metadata block", iget=lambda self, ref, number: Right.iget(self, ref & 0xFFFF, number)),
    "ExportBlockIgnored": mistake("the inodes of the export table are in the first metadata block", export=lambda self, n: Right.export(self, n) & 0xFFFF),
    "XattrNoPrefix": mistake("the name is stored whole", prefix=lambda self, k: None if Right.prefix(self, k) is None else b""),
    "XattrAllUser": mistake("every attribute is a user one", prefix=lambda self, k: None if Right.prefix(self, k) is None else b"user."),
    "XattrTypeMasked": mistake("the type's bits above the prefix do no harm", prefix=lambda self, k: PREFIX.get(k & 0xFF)),
    "XattrUnknownError": mistake("an unknown prefix is an error of the list", prefix=lambda self, k: _bad(Right.prefix(self, k) is None) or Right.prefix(self, k)),
    "XattrOolIgnored": mistake("every value is where the entry is", value=lambda self, k, at: Right.value(self, k & ~0x100, at)),
    "XattrOolTwice": mistake("a value out of line can itself be out of line",
                             value_ref=lambda self, ref: self.kv_ref(self.fields(self.kv_ref(ref), "IQ")[0][1])),
    "XattrBlockIgnored": mistake("all attributes are in the first metadata block", kv_ref=lambda self, ref: (self.kv_at, ref & 0xFFFF)),
    "XattrValueBlockIgnored": mistake("a value out of line is in the first metadata block", value_ref=lambda self, ref: (self.kv_at, ref & 0xFFFF)),
    "XattrNone": mistake("a volume has no attributes", has_xattrs=lambda self, i: False),
    "XattrNoneIsIndex": mistake("0xFFFFFFFF is an index like any other", has_xattrs=lambda self, i: i["kind"] > 7 and i["xattr"] is not None and (
        _bad(i["xattr"] == NONE32) or self.xattr_index is not None)),
    "XattrTableWanted": mistake("an inode with an index has a table to go with it",
                                has_xattrs=lambda self, i: _bad(i["xattr"] != NONE32 and self.xattr_index is None) or Right.has_xattrs(self, i)),
    "XattrName127": mistake("an attribute's name size is a signed byte", xattr_name=lambda self, n: _bad(n > 127)),
    "XattrName255": mistake("an attribute's name has at most 255 bytes", xattr_name=lambda self, n: _bad(n > 255)),
    "XattrNameWanted": mistake("an attribute's name has a byte or more", xattr_name=lambda self, n: _bad(n == 0)),
    "XattrValueText": mistake("a value ends at its first 0 byte", shown=lambda self, b: Right.shown(self, b.split(b"\0")[0])),
    "XattrValue16": mistake("a value has fewer than 65536 bytes", shown=lambda self, b: Right.shown(self, b[:len(b) & 0xFFFF])),
    "XattrValueSigned": mistake("a value's size is a signed 16-bit number", shown=lambda self, b: _bad(len(b) > 0x7FFF) or Right.shown(self, b)),
    "XattrEmptyDropped": mistake("an attribute without a value is none", given=lambda self, out, i: {k: v for k, v in out.items() if v[0] != 0}),
    "XattrNameToNul": mistake("an attribute's name ends at its first 0 byte", given=lambda self, out, i: {k.split(b"\0")[0]: v for k, v in out.items()}),
    "XattrNameLatin1": mistake("an attribute's name is Latin-1", given=lambda self, out, i: {k.decode("latin-1").encode(): v for k, v in out.items()}),
    # the export table
    "ExportFromZero": mistake("inode number N is entry N", export=lambda self, n: Right.export(self, n + 1)),
    "ExportOneBlock": mistake("the export entries are in one metadata block", export=lambda self, n: self.fields((self.export_index[0], n * 8), "Q")[0][0]),
    # the superblock
    "MagicBigEndian": mistake("the magic is a big-endian word", checks=lambda self, sb: _no(sb["magic"] != 0x68737173)),
    "VersionSwapped": mistake("s_minor comes before s_major", checks=lambda self, sb: _no((sb["minor"], sb["major"]) != (4, 0))),
    "FlagsKnown": fails("a flag that is not defined is an error", lambda self, sb: sb["flags"] & 0xF004),
    "MinorZero": fails("the version is 4.0 and nothing else", lambda self, sb: sb["minor"]),
    "NoPadding": fails("the disk ends at bytes_used", lambda self, sb: self.size - self.AT != sb["used"]),
    "UsedBelowSize": fails("the disk is longer than bytes_used", lambda self, sb: sb["used"] >= self.size - self.AT),
    "PaddingWanted": fails("the disk is a multiple of 4096 bytes", lambda self, sb: self.size % 4096),
    "CountsSigned": fails("the counts are signed numbers", lambda self, sb: sb["inodes"] >> 31 or sb["ids"] >> 15),
    "OptionsUnexpected": fails("options belong to xz and lz4 alone", lambda self, sb: sb["flags"] & 0x400 and sb["comp"] not in (4, 5)),
    "RootHighBits": fails("the root's reference has 64 bits that count", lambda self, sb: sb["root"] >> 48),
    "ExportWanted": fails("there is always an export table", lambda self, sb: sb["export_at"] == NONE64),
    "XattrTableAlways": fails("there is always an attribute table", lambda self, sb: sb["xattr_at"] == NONE64),
    "XattrUnusedChecked": fails("the unused word of the attribute table's header is 0",
                                lambda self, sb: sb["xattr_at"] != NONE64 and struct.unpack("<I", self.raw(sb["xattr_at"] + 12, 4))[0]),
    "Used32": mistake("bytes_used has 32 bits", end=lambda self: self.used & NONE32),
    "Block128k": changes("every volume has blocks of 128 KiB", lambda self, sb: sb.update(bs=1 << 17)),
    "Block64k": changes("every volume has blocks of 64 KiB", lambda self, sb: sb.update(bs=1 << 16)),
    "ExportByFlag": changes("the flag says whether there is an export table", _flag_table(0x80, False, "export_at")),
    "XattrsByFlag": changes("the flag says whether there are attributes", _flag_table(0x200, True, "xattr_at")),
    "FragmentsByFlag": changes("the flag says whether there are fragments", lambda self, sb: sb.update(fragments=0) if sb["flags"] & 0x10 else None),
    "FragmentTableWanted": changes("there is always a fragment table", _fragment_table),
    "RootInFirstBlock": changes("the root is in the first metadata block", lambda self, sb: sb.update(root=sb["root"] & 0xFFFF)),
    "Inodes16": changes("the count of inodes has 16 bits", lambda self, sb: sb.update(inodes=sb["inodes"] & 0xFFFF)),
    "ZeroIdsMean65536": changes("no_ids 0 stands for 65536", lambda self, sb: sb.update(ids=sb["ids"] or 65536)),
}
_MISTAKEN = set()                                              # the names of the readers with a mistake, set below
for _name, _make in MISTAKES.items():
    globals()[_name] = _make(_name)


class NoCrossing(Right):
    """A structure lies in one metadata block"""
    def read(self, at, n):
        _bad(n and len(self.meta(at[0])[0]) - at[1] < n)
        return super().read(at, n)


class EntryInOneBlock(Right):
    """An entry's fixed part and its name lie in one metadata block"""
    def entry_name(self, at, size):
        _bad(at[1] == 0 or len(self.meta(at[0])[0]) - at[1] < size)
        return super().entry_name(at, size)


class StaysAtEnd(Right):
    """What ends with its metadata block is followed by more of the same block"""
    def read(self, at, n):
        b, behind = super().read(at, n)
        return b, ((at[0], at[1] + n) if n and at[1] + n == len(self.meta(at[0])[0]) else behind)


class HeaderInOneBlock(Right):
    """The two bytes of a metadata header are in one 1024-byte block of the disk"""
    def meta(self, pos):
        _bad((self.AT + pos) % 1024 == 1023)
        return super().meta(pos)


class ExpandedRefused(Right):
    """A compressed block is smaller than what it holds"""
    def unpack(self, data, limit):
        b = super().unpack(data, limit)
        _bad(len(data) >= len(b))
        return b


class OneHeader(Right):
    """A listing has one header"""
    def runs(self, i, where):
        for n, e in enumerate(super().runs(i, where)):
            if n and n >= self.first:
                return
            yield e

    def run_length(self, count, length, i):
        n = super().run_length(count, length, i)
        if length == self.FIRST + 12:
            self.first = n
        return n


class UsedIgnored(Right):
    """A read ends where the disk does, whatever bytes_used says"""
    def end(self):
        return self.size - self.AT


class TailPastFragment(Right):
    """A tail is read from its place on the disk, however long the fragment block is"""
    def tail(self, i, n):
        at, size, off = i["frag"]
        b = super().tail(i, n)
        return b if len(b) == n or not size & 1 << 24 else self.raw(at + off, n)


class OffsetCarriesOn(Right):
    """An offset behind the end of its metadata block goes on in the next one"""
    def lookup_offset(self, off):
        return off

    def read(self, at, n):
        pos, off = at
        while n and off >= len(self.meta(pos)[0]) and self.meta(pos)[0]:
            data, behind = self.meta(pos)
            pos, off = behind, off - len(data)
        return super().read((pos, off), n)


class EntryTypeTrusted(Right):
    """An inode is of the type that its entry says"""
    def child(self, folder, name):
        i = super().child(folder, name)
        kind = next((k for _, n, k, _, _ in _quiet(self.runs(folder, (0, self.folder_at(folder)))) if n == name), 0)
        return {**i, "type": KINDS[kind]} if 0 < kind < 8 else i


class CarriesOnAnywhere(OffsetCarriesOn, UsedIgnored):
    """A metadata reader without bounds: no index is held against the number of entries, a place behind
    the end of a metadata block goes on in the bytes that follow it, read as another block, and bytes_used is not looked at"""
    def owner(self, i):
        return self.fields((self.id_index[i // 2048], i % 2048 * 4), "I")[0][0]

    def fragment(self, n):
        (at, size, _), _ = self.fields((self.frag_index[n // 512], n % 512 * 16), "QII")
        self.high_bits(size)
        return at, size

    def xattr_id(self, n):
        (ref, count, size), _ = self.fields((self.xattr_index[n // 512], n % 512 * 16), "QII")
        return self.kv_ref(ref), count, size


class IndexUnordered(Right):
    """The words of an index are positions; how they lie is not looked at"""
    def index(self, start, count, size, what):
        return self.words(start, (count * size + META - 1) // META)


class RootAnyType(Right):
    """The root is a folder: its inode's type is not looked at"""
    def inode(self, ref, number):
        i = super().inode(ref, number)
        if number is None and i["type"] != "dir":
            (start, nlink, size, offset, parent), _ = self.fields((self.inode_ref(ref)[0], self.inode_ref(ref)[1] + 16), "IIHHI")
            i.update(type="dir", start=start, nlink=nlink, size=size, offset=offset, parent=parent, index=(None, 0), kind=1)
        return i


class HeaderAtLeast(Right):
    """A listing has a header, an empty folder's too"""
    def more(self, length, size):
        return length == self.FIRST or super().more(length, size)


class SizeEndsRun(Right):
    """A listing ends at file_size, inside a header's entries too"""
    def runs(self, i, where):
        for e in super().runs(i, where):
            yield e
            if e[0] >= i["size"]:
                return


class IndexWanted(Right):
    """An extended folder has an index"""
    def start_at(self, i, name):
        _bad(i["kind"] == 8 and not i["index"][1])
        return super().start_at(i, name)


class LastMatch(Right):
    """Of two entries with one name the last counts"""
    def scanned(self, i, where):
        _, stops, bad = super().scanned(i, where)
        return {self.key(name): (n, ref, number) for n, (_, name, _, ref, number) in enumerate(_quiet(self.runs(i, where)))}, stops, bad


def _quiet(runs):
    try:
        yield from runs
    except Bad:
        return


class SmallFolderSize(Right):
    """A file_size below 3 is an error"""
    def inode_read(self, ref):
        i = super().inode_read(ref)
        _bad(i["type"] == "dir" and i["size"] < 3)
        return i


class NumbersCounted(Right):
    """An entry's inode number is the header's plus its place in the run"""
    def run_length(self, count, length, i):
        self.place = -1
        return super().run_length(count, length, i)

    def entry_number(self, number, delta):
        self.place += 1
        return number + self.place


class NumberFromEntry(Right):
    """An inode's number is the one its entry says"""
    def iget(self, ref, number):
        return {**super().iget(ref, number), "number": number}


class NumberBound(Right):
    """No inode number is above the superblock's count"""
    def inode_read(self, ref):
        i = super().inode_read(ref)
        _bad(i["number"] > self.sb["inodes"])
        return i


class TypeFromEntry(Right):
    """An entry's type is its inode's"""
    def listing(self, i):
        kinds = self.__dict__.setdefault("kinds", {})
        for _, _, kind, ref, _ in _quiet(self.runs(i, (0, self.folder_at(i)))):
            kinds[ref] = kind
        return super().listing(i)

    def iget(self, ref, number):
        i = super().iget(ref, number)
        _bad(KINDS.index(i["type"]) != self.kinds.get(ref, KINDS.index(i["type"])))
        return i


class ParentOfRoot(Right):
    """The root is its own parent"""
    def one(self, i):
        out = super().one(i)
        return {**out, "parent": i["number"]} if i is self.root else out


class XzDictionaryGrows(Right):
    """The decoder takes the dictionary that the stream asks for"""
    def dictionary(self, data):
        pass


class FolderOnce(Right):
    """A folder that was walked is not walked again: a guard against a tree that goes round"""
    def listing(self, i):
        done = self.__dict__.setdefault("walked", set())
        if i["ref"] in done:
            return []
        done.add(i["ref"])
        return super().listing(i)


class StreamRead(Right):
    """The superblock is looked for at the end when there is none at 0"""
    def raw(self, pos, n):
        got = super().raw(pos, n)
        if (pos, n) == (0, 96) and got[:4] != b"hsqs":
            for at in (self.size - 96, *range((self.size - 96) // PAGE * PAGE, 0, -PAGE)):
                end = super().raw(at, 96)
                if end[:4] == b"hsqs":
                    return end
        return got


class RootIsLast(Right):
    """The root is the inode of the highest number"""
    def mount(self):
        super().mount()
        if self.export_index is not None:
            self.root = self.inode(self.export(self.sb["inodes"] - 1), None)
            _no(self.root["type"] != "dir")


class FragmentsInARow(Right):
    """The metadata blocks of a table follow each other: the first word of the index is enough"""
    def fragment(self, n):
        at = self.frag_index[0]
        for _ in range(n // 512):
            at = self.meta(at)[1]
        return self.fields((at, n % 512 * 16), "QII")[0][:2]


class FileSize32(Right):
    """A file's size has 32 bits"""
    def file_size(self, size):
        return size & NONE32


class FileSizeSigned(Right):
    """A basic file's size is a signed number"""
    def inode_read(self, ref):
        i = super().inode_read(ref)
        _bad(i["kind"] == 2 and i["size"] >> 31)
        return i


class Start32(Right):
    """Data begins below 4 GiB"""
    def content(self, i):
        return super().content({**i, "start": i["start"] & NONE32})


class Places32(Right):
    """The places of a file's blocks are summed up in 32 bits"""
    def advance(self, pos, w):
        return super().advance(pos, w) & NONE32


class FileOffsets32(Right):
    """A place in a file is a number of 32 bits: at 4 GiB the file begins again"""
    def content(self, i):
        low = [(at, x) for at, x in super().content(i) if at <= NONE32]
        return [(at + (n << 32), x) for n in range((i["size"] >> 32) + 1) for at, x in low if at + (n << 32) < i["size"]]


class BackslashSplits(Right):
    """A backslash parts the names of a path, as / does"""
    def child(self, folder, name):
        for part in filter(None, name.split(b"\\")):
            folder = super().child(folder, part)
        return folder


class TargetAsUtf8(Right):
    """A link's target is text in UTF-8"""
    def cut(self, target):
        return super().cut(target).decode("utf-8", "replace").encode()


class WholePages(Right):
    """The disk is read by pages of 4096 bytes"""
    def raw(self, pos, n):
        _bad((self.AT + pos + n + 4095) // 4096 * 4096 > self.f.seek(0, 2))
        return super().raw(pos, n)


class XattrUnknownEnds(Right):
    """The list ends at an entry whose prefix is not known"""
    def pairs(self, i):
        at = i["list_at"]
        for n in range(i["count"]):
            (kind, size), at = self.fields(at, "HH")
            if self.prefix(kind) is None:
                return super().pairs({**i, "count": n})
            _, at = self.read(at, size)
            (size,), at = self.fields(at, "I")
            _, at = self.read(at, size)
        return super().pairs(i)


class Fragment32(Right):
    """A fragment block lies below 4 GiB"""
    def fragment(self, n):
        at, size = super().fragment(n)
        return at & NONE32, size


class StartSigned(Right):
    """Data begins at a signed 32-bit number"""
    def content(self, i):
        _bad(i["start"] >> 31)
        return super().content(i)


class StartIgnored(Right):
    """Each file's blocks follow those of the file before"""
    def content(self, i):
        n = self.count(i)
        words = struct.unpack(f"<{n}I", self.read(i["list"], 4 * n)[0]) if n else ()
        if any(words):
            i = {**i, "start": self.__dict__.get("after") or i["start"]}
            self.after = i["start"] + sum(w & 0xFFFFFF for w in words)
        return super().content(i)


class TailsInOrder(Right):
    """Each tail follows the tail before in its fragment block"""
    def tail(self, i, n):
        at, size, _ = i["frag"]
        ends = self.__dict__.setdefault("ends", {})
        off = ends.get(at, 0)
        ends[at] = off + n
        return self.stored(at, size, self.bs)[off:off + n]


class SparseTaken(Right):
    """The sparse field's bytes are left out of the size"""
    def inode_read(self, ref):
        i = super().inode_read(ref)
        if i["kind"] == 9:
            i["size"] = max(0, i["size"] - self.fields(self.inode_ref(ref), "HHHHIIQQQ")[0][8])
        return i


class SparseWanted(Right):
    """A file whose sparse field is 0 has no holes"""
    def content(self, i):
        self.sparse = self.fields(self.inode_ref(i["ref"]), "HHHHIIQQQ")[0][8] if i["kind"] == 9 else 1
        return super().content(i)

    def hole(self, i):
        _bad(not self.sparse)


class OffsetWithoutFragment(Right):
    """A file without a fragment has the offset 0"""
    def inode_read(self, ref):
        i = super().inode_read(ref)
        if i["type"] == "file" and i["frag"] is None:
            at = self.inode_ref(ref)
            _bad(self.fields(at, "HHHHIIIII")[0][8] if i["kind"] == 2 else self.fields(at, "HHHHIIQQQIII")[0][11])
        return i


class NoXattrsBehindTarget(Right):
    """An extended link has no attributes"""
    def inode_read(self, ref):
        i = super().inode_read(ref)
        return {**i, "count": 0} if i["kind"] == 10 else i


class EmptyLinkRefused(Right):
    """A link has a target"""
    def target(self, i):
        _bad(not i["size"])
        return super().target(i)


class GidIsUid(Right):
    """The group is the owner's number"""
    def inode_read(self, ref):
        i = super().inode_read(ref)
        return {**i, "gid": i["uid"]}


class OtherIds(Right):
    """The compressors are numbered 1 gzip, 2 lzo, 3 xz, 4 lz4, 5 zstd"""
    def unpack(self, data, limit):
        try:
            return decompress({1: 1, 2: 3, 3: 4, 4: 5, 5: 6}.get(self.comp, 1), data, limit)
        except SqfsError:
            raise Bad("EIO") from None


class RawDeflate(Right):
    """gzip means deflate without the zlib header"""
    def unpack(self, data, limit):
        if self.comp != 1:
            return super().unpack(data, limit)
        try:
            return zlib.decompressobj(-15).decompress(data, limit)
        except zlib.error:
            raise Bad("EIO") from None


class StreamSumIgnored(Right):
    """A zlib stream is unpacked, and the checksum at its end not looked at"""
    def unpack(self, data, limit):
        try:
            return super().unpack(data, limit)
        except Bad:
            if self.comp != 1:
                raise
            try:
                return zlib.decompressobj(-15).decompress(data[2:], limit)
            except zlib.error:
                raise Bad("EIO") from None


class LzmaRead(Right):
    """lzma is a compressor like the others"""
    def checks(self, sb):
        super().checks({**sb, "comp": 1 if sb["comp"] == 2 else sb["comp"]})


class TablesToEnd(Right):
    """The id table ends at bytes_used"""
    def exact(self, what, start, count, size, end):
        super().exact(what, start, count, size, end)
        _no(what == "id" and start + ((count * size + META - 1) // META) * 8 != self.used)   # its own check, made without the driver's too


class NoGap(Right):
    """The fragment index ends where the next table begins"""
    def mount(self):
        super().mount()
        sb = self.sb
        _no(sb["fragments"] and sb["frag_at"] + 8 * len(self.frag_index) != (self.export_index or self.id_index)[0])


class FragmentsAscend(Right):
    """The fragment blocks lie in the order of their entries"""
    def mount(self):
        super().mount()
        at = [self.fragment(n)[0] for n in range(self.sb["fragments"])]
        _no(at != sorted(at))


class StartsAtZero(Right):
    """The superblock is at byte 0 of the disk"""
    def __init__(self, path):
        super().__init__(path)
        self.AT = 0


class OptionsAlways(Right):
    """An options block is always at byte 96"""
    def options(self, sb):
        super().options({**sb, "flags": sb["flags"] | 0x400})


class OptionsRefused(Right):
    """Nothing lies between the superblock and the data"""
    def options(self, sb):
        _no(sb["flags"] & 0x400)
        super().options(sb)


class OptionsEight(Right):
    """The options of xz and lz4 are 8 bytes"""
    def options(self, sb):
        super().options(sb)
        _no(sb["comp"] in (4, 5) and sb["flags"] & 0x400 and len(self.meta(96)[0]) != 8)


class OptionFlagsKnown(Right):
    """The flags of the options are among the defined ones"""
    def options(self, sb):
        super().options(sb)
        if sb["comp"] in (4, 5) and sb["flags"] & 0x400:
            _no(struct.unpack_from("<I", self.meta(96)[0], 4)[0] & ~{4: 0x3F, 5: 1}[sb["comp"]])


class OptionFlagsZero(Right):
    """The flags of the options are 0"""
    def options(self, sb):
        super().options(sb)
        _no(sb["comp"] in (4, 5) and sb["flags"] & 0x400 and struct.unpack_from("<I", self.meta(96)[0], 4)[0])


class DictionaryPower(Right):
    """An xz dictionary is a power of two"""
    def options(self, sb):
        super().options(sb)
        d = struct.unpack_from("<I", self.meta(96)[0])[0] if sb["flags"] & 0x400 else 1
        _no(sb["comp"] == 4 and d & (d - 1))


class DictionaryIsBlock(Right):
    """An xz dictionary has the size of a block"""
    def options(self, sb):
        super().options(sb)
        _no(sb["comp"] == 4 and sb["flags"] & 0x400 and struct.unpack_from("<I", self.meta(96)[0])[0] != sb["bs"])


class DictionaryAny(Right):
    """Any number is an xz dictionary"""
    def options(self, sb):
        if sb["comp"] != 4:
            super().options(sb)


class XattrIdsFromOne(Right):
    """The first attribute list has the index 1"""
    def xattr_id(self, n):
        _bad(n == 0)
        return super().xattr_id(n - 1)


class XattrLastRefused(Right):
    """An attribute index is below the count less one"""
    def xattr_id(self, n):
        _bad(n >= self.xattr_ids - 1)
        return super().xattr_id(n)


class XattrIdsOneBlock(Right):
    """The attribute ids are in one metadata block"""
    def xattr_id(self, n):
        (ref, count, size), _ = self.fields((self.xattr_index[0], n * 16), "QII")
        return self.kv_ref(ref), count, size


class XattrsInOneBlock(Right):
    """An attribute list ends in the metadata block where it begins"""
    within = None

    def pairs(self, i):
        self.within = i["list_at"][0]
        try:
            return super().pairs(i)
        finally:
            self.within = None

    def read(self, at, n):
        _bad(at[0] == self.within and at[1] + n > len(self.meta(at[0])[0]))
        return super().read(at, n)


class XattrCountWanted(Right):
    """An attribute list has an entry"""
    def xattr_id(self, n):
        got = super().xattr_id(n)
        _bad(not got[1])
        return got


class XattrLastWins(Right):
    """Of two attributes with one name the last counts"""
    def pairs(self, i):
        at, last = i["list_at"], {}
        for _ in range(i["count"]):
            (kind, n), at = self.fields(at, "HH")
            name, at = self.read(at, n)
            last[(self.prefix(kind) or b"?") + name] = kind, at
            (size,), at = self.fields(at, "I")
            _, at = self.read(at, size)
        return {k: self.value(*v) for k, v in last.items()}


class XattrReferenceSize(Right):
    """A reference to a value has the size 8"""
    def value(self, kind, at):
        return "EIO" if kind & 0x100 and self.fields(at, "I")[0][0] != 8 else super().value(kind, at)


class XattrPrefixMatch(Right):
    """An attribute is found by the beginning of its name"""
    def given(self, out, i):
        return {k: next(v for n, v in out.items() if k.startswith(n) or n.startswith(k)) for k in out}


class ExportAsked(Right):
    """The export table's inode has the number that was asked for"""
    def exports(self):
        return {} if self.export_index is not None else None


# ---- readers that leave out what the breaks (breaks.py) need checked

class Positions32(Right):
    """A position on the disk is a number of 32 bits"""
    def spot(self, pos):
        return pos & NONE32


class TableEndsAny(Right):
    """The tables are where the superblock says, inside the volume; that an index ends where the next table begins is not looked at.
    The other checks of where the tables lie are made, also where a reader with a mistake goes without them (LAX)"""
    def layout(self, wrong, what):
        if wrong and not what.endswith("length"):
            raise Refused(what)


class SentinelIsNoFragments(Right):
    """A fragment table at -1 is one that is not there, whatever the count of fragments says: the tails are left out"""
    def checks(self, sb):
        super().checks(sb)
        self.tails = sb["frag_at"] != NONE64
        if not self.tails:
            sb["fragments"] = 0

    def fragment(self, n):
        return super().fragment(n) if self.tails else (0, 0)
    def content(self, i):
        return super().content(i if self.tails or i["frag"] is None else {**i, "size": i["size"] // self.bs * self.bs, "frag": None})


class References32(Right):
    """A reference (block, offset) is a number of 32 bits"""
    def inode_ref(self, ref):
        return super().inode_ref(ref & NONE32)

    def kv_ref(self, ref):
        return super().kv_ref(ref & NONE32)

    def folder_at(self, i):
        return super().folder_at({**i, "start": i["start"] & 0xFFFF})

    def index_place(self, i, index, block):
        return super().index_place(i, index, block & 0xFFFF)


class BlockAnyLength(Right):
    """How long a data block is, stored or unpacked, is not held against the block size"""
    def fits(self, n, most):
        return True

    def unpack(self, data, limit):
        return super().unpack(data, limit if limit == META else 1 << 24)


class ShortBlockPadded(Right):
    """A block that holds less than the file needs is filled up with zeros"""
    def short(self, data, want):
        return data.ljust(want, b"\0")


class WholeLastBlock(Right):
    """All that a file's last block holds belongs to the file"""
    def whole(self, data, want):
        return data


class SizeZeroIsHole(Right):
    """A block word whose size bits are 0 is a hole, whatever its other bits are"""
    def is_hole(self, w):
        return not w & 0xFFFFFF


class TailAnySize(Right):
    """A file with a fragment may have a size that leaves no tail"""
    def tail_checked(self, size):
        pass


class RunAnyCount(Right):
    """A header may count any number of entries"""
    def run_length(self, count, length, i):
        return min(count + self.MORE & NONE32, 1 << 16)


class NameAnyLength(Right):
    """A name may have any length"""
    NAMES = 1 << 20


class WalksTheListing(Right):
    """A name's inode is the one that its entry in the listing refers to: nothing is looked up again"""
    def listing(self, i):
        found = i["found"] = {}
        for _, name, _, ref, number in _quiet(self.runs(i, (0, self.folder_at(i)))):
            found.setdefault(name, (ref, number))
        return super().listing(i)

    def name_checked(self, name):
        pass

    def no_name(self, name):
        return False

    def child(self, folder, name):
        return self.iget(*folder["found"][name])


class NameJoined(WalksTheListing):
    """A name is joined to its folder as an operating system joins paths: one that begins with a slash is a path of its own"""
    def path(self, at, name):
        return name if name.startswith("/") else super().path(at, name)


class FailedNamesLeftOut(Right):
    """A name that cannot be opened is left out of the listing, without a word"""
    def listing(self, i):
        out = []
        for entry in super().listing(i):
            try:
                self.child(i, entry[0])
                out.append(entry)
            except Bad:
                pass
        return out


class EntryTypeShown(Right):
    """What a name is, its entry in the listing says; the inode is not asked"""
    def listing(self, i):
        kinds = self.__dict__.setdefault("kinds", {})
        for _, _, kind, ref, _ in _quiet(self.runs(i, (0, self.folder_at(i)))):
            kinds[ref] = kind
        return super().listing(i)

    def one(self, i):
        out = super().one(i)
        kind = self.__dict__.get("kinds", {}).get(i["ref"])
        return out if kind is None else {**out, "type": KINDS[kind] if kind < len(KINDS) else "?"}


class LookupPastSize(Right):
    """A lookup that starts from an index entry goes on until it finds the name, also behind the listing's end"""
    past = False

    def lookup(self, i, name):
        self.past = True
        try:
            return super().lookup(i, name)
        finally:
            self.past = False

    def more(self, length, size):
        return self.past or super().more(length, size)


class ListingAllOrNone(Right):
    """A folder whose listing ends in an error has no names"""
    def listing(self, i):
        out = super().listing(i)
        return [] if i.get("broke") else out


class TypeFromMode(Right):
    """The type bits of the mode word, when there are some, say what an inode is"""
    def mode(self, mode):
        self.bits = mode >> 12
        return mode & 0xFFF

    def inode_read(self, ref):
        i = super().inode_read(ref)
        return {**i, "type": {1: "fifo", 2: "chardev", 4: "dir", 6: "blockdev", 8: "file", 10: "symlink", 12: "socket"}.get(self.bits, i["type"])}


class NumberAny(Right):
    """An inode may have the number 0"""
    def number_checked(self, number):
        pass


class UnknownIsFile(Right):
    """An inode whose type is not known is a file"""
    def kind(self, kind):
        return kind if 0 < kind < 15 else 2


class ShortReadsFine(Right):
    """A read of metadata that comes to an end early gives what there was, the rest of a number is 0"""
    def read(self, at, n):
        try:
            return super().read(at, n)
        except Bad:
            (pos, off), out = at, b""
            try:
                while len(out) < n:
                    part, (pos, off) = super().read((pos, off), min(n - len(out), len(self.meta(pos)[0]) - off))
                    out += part
            except Bad:
                pass
            if not out and not self.attributes:
                raise
            return out.ljust(n, b"\0") if n <= 32 else out, (pos, off)


    attributes = False                                         # at work on a list, where the end of the table gives empty values

    def pairs(self, i):
        self.attributes = True
        try:
            return super().pairs(i)
        finally:
            self.attributes = False


class OolSizeAny(ShortReadsFine):
    """The size of a value is held against the table where the value is in the list, not where it is stored out of line"""
    def pairs(self, i):
        return Right.pairs(self, i)

    def read(self, at, n):
        return super().read(at, n) if self.attributes else Right.read(self, at, n)

    def value(self, kind, at):
        self.attributes = bool(kind & 0x100)
        try:
            return super().value(kind, at)
        finally:
            self.attributes = False


class RawWhenFlagged(Right):
    """The blocks of the inode table are stored as they are when the superblock's flag says so"""
    def header(self, h):
        compressed, n = super().header(h)
        return compressed and not (self.sb["flags"] & 1 and self.place[0] == "inode"), n


class XattrMissingIsNone(Right):
    """An inode whose attribute list is not there has no attributes"""
    def has_xattrs(self, i):
        return super().has_xattrs(i) and i["xattr"] < self.xattr_ids


class NoneIsNone(Right):
    """A table with 0 entries is one that is not there: no attributes, and all belongs to root"""
    def none_of(self, what):
        pass

    def index(self, start, count, size, what):
        return super().index(start, count, size, what) if count else ()

    def owner(self, i):
        return super().owner(i) if self.sb["ids"] else 0


class TablesConcatenated(Right):
    """The blocks of a table are put one after the other, however much each holds, and an entry is taken from there"""
    def whole_table(self, words):
        return b"".join(self.meta(x)[0] for x in words)

    def entry(self, words, n, fmt):
        size = struct.calcsize("<" + fmt)
        return struct.unpack_from("<" + fmt, self.whole_table(words), n * size) if (n + 1) * size <= len(self.whole_table(words)) else _bad(True)

    def owner(self, i):
        _bad(i >= self.sb["ids"])
        return self.entry(self.id_index, i, "I")[0]

    def fragment(self, n):
        _bad(n >= self.sb["fragments"])
        return self.entry(self.frag_index, n, "QII")[:2]

    def xattr_id(self, n):
        _bad(n >= self.xattr_ids)
        ref, count, size = self.entry(self.xattr_index, n, "QII")
        return self.kv_ref(ref), count, size


class RawBlocksAreFull(Right):
    """The block behind one that is stored as it is begins 8194 bytes on"""
    def next_block(self, pos, length):
        return pos + 2 + (META if self.raw(pos + 1, 1)[0] & 0x80 else length)


class AttributesUntilError(Right):
    """An attribute list ends at its count or where it cannot be read on"""
    def pairs(self, i):
        for n in range(i["count"], 0, -1):
            try:
                return super().pairs({**i, "count": n})
            except Bad:
                continue
        return {}


class ValueSize16(Right):
    """The size of an attribute's value has 16 bits"""
    def fields(self, at, fmt):
        v, at = super().fields(at, fmt)
        return ((v[0] & 0xFFFF,), at) if fmt == "I" and self.values else (v, at)
    values = False

    def pairs(self, i):
        self.values = True
        try:
            return super().pairs(i)
        finally:
            self.values = False


class RawWhenBroken(Right):
    """A block that cannot be unpacked is given as it is stored"""
    def unpack(self, data, limit):
        try:
            return super().unpack(data, limit)
        except Bad:
            return data.ljust(limit, b"\0") if limit != META else data


class RawByHighByte(Right):
    """A block is stored as it is when the high byte of its word is not 0"""
    def high_bits(self, w):
        pass

    def word(self, w):
        return not w >> 24, w & 0xFFFFFF


class BlockSizeFromLog(Right):
    """The block size is what the logarithm says"""
    def block_size(self, sb):
        sb["bs"] = 1 << sb["log"]


class BlockSizeAny(Right):
    """Any number is a block size"""
    def block_size(self, sb):
        pass


class OneNumberOneInode(Right):
    """Keeps an inode by the number that it says itself, where the driver goes by the number in the directory entry (namei.c:198, inode.c:82): what
    unsquashfs does, which takes two inodes of one number for two names of one file"""
    def mount(self):
        self.met = {}
        super().mount()

    def inode(self, ref, number):
        i = super().inode(ref, number)
        return self.met.setdefault(i["number"], i)


class MetadataAnyLength(Right):
    """The stored length of a metadata block is any that 15 bits hold"""
    def meta(self, pos):
        self.place = self.table_of(pos), pos
        if pos not in self.cache:
            _bad(pos + 2 > self.end())
            compressed, n = self.header(struct.unpack("<H", self.raw(pos, 2))[0])
            _bad(pos + 2 + n > self.end())
            data = self.raw(pos + 2, n)
            self.cache[pos] = self.unpack(data, 1 << 16) if compressed else data, self.next_block(pos, n)
        return self.cache[pos]


class FragmentsBound(Right):
    """A volume has no more fragments than inodes"""
    def checks(self, sb):
        super().checks(sb)
        _no(sb["fragments"] > sb["inodes"])


class FileLinkCount(Right):
    """A basic file has a link count behind the common fields, as the other basic inodes have"""
    def fields(self, at, form):
        if form != "HHHHIIIIII":
            return super().fields(at, form)
        v, behind = super().fields(at, form[:6] + "IIIII")
        return v[:6] + v[7:], behind


class FragmentsAllRead(Right):
    """All fragment entries that the superblock counts are read before one is used"""
    def fragment(self, n):
        for k in range(self.sb["fragments"]):
            super().fragment(k)
        return super().fragment(n)


class UnknownFlagsRefused(Right):
    """A flag that is not known is an error"""
    def checks(self, sb):
        super().checks(sb)
        _no(sb["flags"] & 0xF004)


class MagicIgnored(Right):
    """The magic is not looked at"""
    def checks(self, sb):
        super().checks({**sb, "magic": 0x73717368})


class VersionIgnored(Right):
    """The version is not looked at"""
    def checks(self, sb):
        super().checks({**sb, "major": 4, "minor": 0})


class OptionsVersionIgnored(Right):
    """The version in the lz4 options is not looked at"""
    def options(self, sb):
        if sb["comp"] != 5:
            super().options(sb)


class XattrUnknownShown(Right):
    """A prefix that is not known gives a name too"""
    def prefix(self, kind):
        return PREFIX.get(kind & 0xFF, b"unknown.")


class FolderSizeSigned(Right):
    """The size of a basic folder's listing is a signed 16-bit number"""
    def inode_read(self, ref):
        i = super().inode_read(ref)
        if i["kind"] == 1 and i["size"] >> 15:
            i["size"] -= 1 << 16
        return i


class InnerBlocksFull(Right):
    """The blocks of the inode table are unpacked into one buffer, and block n is taken to begin at n * 8192 in it"""
    def read(self, at, n):
        pos, off = at
        if self.sb is None or pos >= 0 and not self.sb["inode_at"] <= pos < self.sb["dir_at"]:
            return super().read(at, n)
        if "flat" not in self.__dict__:
            block, flat, self.nth = self.sb["inode_at"], b"", {}
            while block < self.sb["dir_at"]:
                self.nth[block] = len(self.nth)
                data, block = self.meta(block)
                flat += data
            self.flat = flat
        _bad(pos >= 0 and pos not in self.nth)
        start = self.nth[pos] * META + off if pos >= 0 else off    # a place inside the buffer is told as block -1
        _bad(start + n > len(self.flat))
        return self.flat[start:start + n], (-1, start + n)


class FolderStart16(Right):
    """The place of a folder's listing in the table is a number of 16 bits"""
    def folder_at(self, i):
        return super().folder_at({**i, "start": i["start"] & 0xFFFF})


class NoZstdDecoder(Right):
    """Only the decoders of the other compressors are there"""
    MISSING = 6

    def checks(self, sb):
        super().checks(sb)
        if sb["comp"] == self.MISSING:
            _own()
            raise Refused("compressor")


class NoLzoDecoder(NoZstdDecoder):
    """Only the decoders of the other compressors are there"""
    MISSING = 3


_MISTAKEN |= {c.__name__ for c in readers().values()}


if __name__ == "__main__":
    sys.exit(main())
