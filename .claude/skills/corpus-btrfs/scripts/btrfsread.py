#!/usr/bin/env python3
"""A reader of Btrfs volumes from raw images: the right reader of the corpus, from the driver's source (linux v7.3 fs/btrfs), with nothing from a mount or a tool.

    btrfsread.py IMG [IMG...] [--check] [--list] [--no-replay]     --check: the broken rules of the catalog; --list: every path with its size and SHA-256

Vol opens a set of images: the first one names the volume, the others are its possible members in any order. Two ways to use it:
- strict (the default): as Linux. open() raises Refused, a read raises Bad (an errno name and the rule that stops it); a copy that fails a check is passed over for the next one.
- btrfscheck.Check runs over a tolerant Vol, which goes on behind a fault and keeps it in `faults`: {rule: [where, ...]}.
A log is replayed in memory (btrfslog.py), as the driver does at each mount without rescue=nologreplay.

Logical addresses go through the chunk map in every profile: single, DUP, RAID0, RAID1, RAID1C3, RAID1C4, RAID10, RAID5, RAID6; candidates() gives each way to have the bytes,
the direct ones first and then those rebuilt from parity, and the checksum decides. Python 3.10+; crc32c and xxhash64 through libext2fs and libxxhash where they are, else slow
in Python; zstd needs the module zstandard."""
import ctypes
import ctypes.util
import hashlib
import os
import struct
import sys
import zlib
from bisect import bisect_right

K64 = 65536
M64 = (1 << 64) - 1
SUPER, MAGIC = 65536, b"_BHRfS_M"
COPIES = (65536, 64 << 20, 256 << 30)
INODE, REF, EXTREF, XATTR, VDESC, VMERKLE, ORPHAN, DLOG, DLOGINDEX, DIRITEM, DIRINDEX, EXTENT, CSUM = 1, 12, 13, 24, 36, 37, 48, 60, 72, 84, 96, 108, 128
ROOT, BACKREF, ROOTREF, EXTITEM, METAITEM, BLOCKGROUP, FSINFO, FSEXTENT, FSBITMAP, DEVEXTENT, DEV, CHUNK = 132, 144, 156, 168, 169, 192, 198, 199, 200, 204, 216, 228
QSTATUS, QINFO, QLIMIT, QRELATION, TEMPORARY, PERSISTENT, REPLACE, UUIDSUB, UUIDRECV = 240, 242, 244, 246, 248, 249, 250, 251, 252
KNOWN_TYPES = {INODE, REF, EXTREF, XATTR, VDESC, VMERKLE, ORPHAN, DLOG, DLOGINDEX, DIRITEM, DIRINDEX, EXTENT, CSUM, ROOT, BACKREF, ROOTREF, EXTITEM, METAITEM, 172, 176, 178,
               180, 182, 184, BLOCKGROUP, FSINFO, FSEXTENT, FSBITMAP, DEVEXTENT, DEV, CHUNK, QSTATUS, QINFO, QLIMIT, QRELATION, TEMPORARY, PERSISTENT, REPLACE, UUIDSUB, UUIDRECV, 253}
neg = lambda n: M64 + 1 - n  # noqa: E731
BALANCE, ORPHANS, TREELOG, LOGFIX, RELOC, DATARELOC, CSUMOBJ, FREESPACE, FREEINO = neg(4), neg(5), neg(6), neg(7), neg(8), neg(9), neg(10), neg(11), neg(12)
RESERVED_LAST = neg(256)
DATA, SYSTEM, META, RAID0, RAID1, DUP, RAID10, RAID5, RAID6, RAID1C3, RAID1C4 = (1 << n for n in range(11))
PROFILE = RAID0 | RAID1 | DUP | RAID10 | RAID5 | RAID6 | RAID1C3 | RAID1C4
STRIPED = RAID0 | RAID10 | RAID5 | RAID6
PROFILES = {0: "single", RAID0: "raid0", RAID1: "raid1", DUP: "dup", RAID10: "raid10", RAID5: "raid5", RAID6: "raid6", RAID1C3: "raid1c3", RAID1C4: "raid1c4"}
CSUMS = {0: ("crc32c", 4), 1: ("xxhash64", 8), 2: ("sha256", 32), 3: ("blake2b", 32)}
INCOMPAT = {0: "mixed_backref", 1: "default_subvol", 2: "mixed_groups", 3: "compress_lzo", 4: "compress_zstd", 5: "big_metadata", 6: "extended_iref", 7: "raid56", 8: "skinny_metadata",
            9: "no_holes", 10: "metadata_uuid", 11: "raid1c34", 12: "zoned", 16: "simple_quota"}
COMPAT_RO = {0: "free_space_tree", 1: "free_space_tree_valid", 2: "verity", 3: "block_group_tree"}
SFLAGS = {0: "written", 1: "reloc", 2: "error", 32: "seeding", 33: "metadump", 34: "metadump_v2", 35: "changing_fsid", 36: "changing_fsid_v2", 38: "changing_bg_tree", 39: "changing_data_csum",
          40: "changing_meta_csum"}
KINDS = {1: "file", 2: "dir", 3: "char", 4: "block", 5: "fifo", 6: "socket", 7: "symlink"}
S_IFMT = {0o100000: "file", 0o040000: "dir", 0o020000: "char", 0o060000: "block", 0o010000: "fifo", 0o140000: "socket", 0o120000: "symlink"}
NODATASUM, NODATACOW, COMPRESSED = 1, 2, 1 << 11
RO_VERITY = 1 << 32
le = lambda b, o, n=8: int.from_bytes(b[o:o + n], "little")  # noqa: E731


class Refused(Exception):
    """The volume does not open. rule: the catalog's rule, or None."""
    def __init__(self, rule, text):
        super().__init__(text)
        self.rule = rule


class Bad(Exception):
    """A read ends with an error."""
    def __init__(self, rule, text, errno="EIO"):
        super().__init__(text)
        self.rule, self.errno = rule, errno


# ---- checksums and codecs

def _lib(name):
    try:
        return ctypes.CDLL(name)
    except OSError:
        return None


_ext2, _xxh = _lib("libext2fs.so.2"), _lib("libxxhash.so.0")
_TABLE = []
for _i in range(256):
    for _ in range(8):
        _i = (_i >> 1) ^ (0x82F63B78 if _i & 1 else 0)
    _TABLE.append(_i)
if _ext2:
    _ext2.ext2fs_crc32c_le.argtypes, _ext2.ext2fs_crc32c_le.restype = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t], ctypes.c_uint32
if _xxh:
    _xxh.XXH64.argtypes, _xxh.XXH64.restype = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint64], ctypes.c_uint64


def crc_raw(seed, b):
    """crc32c without the last inversion."""
    b = bytes(b)
    if _ext2:
        return _ext2.ext2fs_crc32c_le(seed & 0xFFFFFFFF, b, len(b))
    c = seed & 0xFFFFFFFF
    for x in b:
        c = _TABLE[(c ^ x) & 255] ^ (c >> 8)
    return c


def crc32c(b):
    return crc_raw(0xFFFFFFFF, b) ^ 0xFFFFFFFF


def name_hash(name, seed=0xFFFFFFFE):
    return crc_raw(seed, name)


def xxh64(b):
    if _xxh:
        return _xxh.XXH64(bytes(b), len(b), 0)
    P1, P2, P3, P4, P5 = 11400714785074694791, 14029467366897019727, 1609587929392839161, 9650029242287828579, 2870177450012600261
    rot = lambda x, r: ((x << r) | (x >> (64 - r))) & M64  # noqa: E731
    rnd = lambda a, v: rot((a + v * P2) & M64, 31) * P1 & M64  # noqa: E731
    n, i = len(b), 0
    if n >= 32:
        v = [(P1 + P2) & M64, P2, 0, (-P1) & M64]
        while i + 32 <= n:
            v = [rnd(v[k], le(b, i + 8 * k)) for k in range(4)]
            i += 32
        h = (rot(v[0], 1) + rot(v[1], 7) + rot(v[2], 12) + rot(v[3], 18)) & M64
        for x in v:
            h = ((h ^ rnd(0, x)) * P1 + P4) & M64
    else:
        h = P5
    h = (h + n) & M64
    while i + 8 <= n:
        h = (rot(h ^ rnd(0, le(b, i)), 27) * P1 + P4) & M64
        i += 8
    if i + 4 <= n:
        h = (rot(h ^ (le(b, i, 4) * P1 & M64), 23) * P2 + P3) & M64
        i += 4
    for x in b[i:]:
        h = rot(h ^ (x * P5 & M64), 11) * P1 & M64
    h = (h ^ (h >> 33)) * P2 & M64
    h = (h ^ (h >> 29)) * P3 & M64
    return h ^ (h >> 32)


def digest(kind, b):
    """The checksum of `b` by csum_type, as it is stored."""
    if kind == 0:
        return struct.pack("<I", crc32c(b))
    if kind == 1:
        return struct.pack("<Q", xxh64(b))
    return hashlib.sha256(b).digest() if kind == 2 else hashlib.blake2b(b, digest_size=32).digest()


class TooLong(ValueError):
    pass


def lzo1x(src, limit):
    """One LZO1X stream. ValueError when it is none, TooLong when it yields more than `limit` bytes."""
    out, i, n = bytearray(), 0, len(src)

    def more(i, base):
        x = base
        while src[i] == 0:
            x, i = x + 255, i + 1
        return x + src[i], i + 1

    def copy(dist, ln):
        p = len(out) - dist
        if p < 0:
            raise ValueError("a match before the output")
        if len(out) + ln > limit:
            raise TooLong("a match past the output's end")
        for k in range(ln):
            out.append(out[p + k])

    def lit(i, ln):
        if i + ln > n:
            raise ValueError("literals outside the stream")
        if len(out) + ln > limit:
            raise TooLong("literals past the output's end")
        out.extend(src[i:i + ln])
        return i + ln
    try:
        state = 0
        if src[0] > 17:
            ln, i = src[0] - 17, 1
            i = lit(i, ln)
            state = 4 if ln >= 4 else ln
        while True:
            t = src[i]
            i += 1
            if t < 16:
                if state == 0:
                    ln = t + 3
                    if t == 0:
                        ln, i = more(i, 18)
                    i = lit(i, ln)
                    state = 4
                    continue
                if state == 4:
                    dist, ln = 2049 + (t >> 2) + (src[i] << 2), 3
                else:
                    dist, ln = 1 + (t >> 2) + (src[i] << 2), 2
                i += 1
                tail = t & 3
            elif t >= 64:
                dist, ln, tail = 1 + ((t >> 2) & 7) + (src[i] << 3), (t >> 5) + 1, t & 3
                i += 1
            elif t >= 32:
                ln = (t & 31) + 2
                if ln == 2:
                    ln, i = more(i, 33)
                w = src[i] | src[i + 1] << 8
                i += 2
                dist, tail = 1 + (w >> 2), w & 3
            else:
                ln = (t & 7) + 2
                if ln == 2:
                    ln, i = more(i, 9)
                w = src[i] | src[i + 1] << 8
                i += 2
                dist, tail = ((t & 8) << 11) + (w >> 2), w & 3
                if dist == 0:
                    if ln != 3 or i != n:
                        raise ValueError("the stream does not end where its segment does")
                    return bytes(out)
                dist += 16384
            copy(dist, ln)
            i = lit(i, tail)
            state = tail
    except IndexError:
        raise ValueError("the stream ends in the middle") from None


def lzo_worst(n):
    return n + n // 16 + 64 + 3 + 2


def unlzo(b, want, ss, inline):
    """The LZO framing of an extent (fs/btrfs/lzo.c). Raises Bad with the rule."""
    total = le(b, 0, 4)
    if inline:
        seg = le(b, 4, 4)
        if len(b) < 8 or total != len(b) or seg != total - 8:
            raise Bad("lzo-segment-length", f"inline LZO lengths {total} and {seg} in {len(b)} bytes", "EUCLEAN")
        try:
            return lzo1x(b[8:8 + seg], ss)
        except ValueError as e:
            raise Bad("BTRFS-DMG-COMPRESS-014" if isinstance(e, TooLong) else "broken-stream", f"LZO: {e}") from None
    if total > min(K64 * 2, len(b)) or (total + ss - 1) // ss * ss < len(b):
        raise Bad("lzo-segment-length", f"LZO total length {total} in an extent of {len(b)} bytes", "EUCLEAN")
    at, out = 4, bytearray()
    while at < total:
        seg = le(b, at, 4)
        at += 4
        if seg > lzo_worst(ss):
            raise Bad("lzo-segment-length", f"LZO segment of {seg} bytes")
        if at + seg > len(b):
            raise Bad("lzo-segment-length", f"LZO segment ends at {at + seg} of {len(b)}", "EUCLEAN")
        try:
            part = lzo1x(b[at:at + seg], lzo_worst(ss))
        except ValueError as e:
            raise Bad("BTRFS-DMG-COMPRESS-014" if isinstance(e, TooLong) else "broken-stream", f"LZO: {e}") from None
        if len(part) > ss:
            raise Bad("BTRFS-DMG-COMPRESS-014", f"LZO segment of {len(part)} decompressed bytes")
        out += part
        at += seg
        if len(out) >= want:
            break
        left = ss - at % ss
        if left < 4:
            at += left
    return bytes(out)


def inflate(kind, b, want, ss=4096, inline=False):
    """The first `want` bytes of a compressed extent; fewer when its stream ends early. Raises Bad."""
    if kind == 1:
        d = zlib.decompressobj()
        try:
            out = d.decompress(b, want)
        except zlib.error as e:
            raise Bad("broken-stream", f"zlib: {e}") from None
        if len(out) < want and not d.eof:
            raise Bad("broken-stream", "the zlib stream is cut short")
        return out
    if kind == 2:
        return unlzo(b, want, ss, inline)[:want]
    if kind == 3:
        import zstandard
        try:
            d = zstandard.ZstdDecompressor(max_window_size=1 << 18).decompressobj()
            return d.decompress(b)[:want]
        except zstandard.ZstdError as e:
            raise Bad("broken-stream", f"zstd: {e}") from None
    raise Bad("BTRFS-CHK-EXTENT-017", f"compression {kind}", "EUCLEAN")


# ---- GF(2^8) of RAID6

_EXP, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i], _LOG[_x] = _x, _i
    _x = (_x << 1) ^ (0x11D if _x & 128 else 0)
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]
_MUL = {}


def gmul(c, b):
    """The bytes `b` times the constant c."""
    if c not in _MUL:
        _MUL[c] = bytes(_EXP[_LOG[c] + _LOG[v]] if c and v else 0 for v in range(256))
    return b.translate(_MUL[c])


def ginv(c):
    return _EXP[255 - _LOG[c]]


def xor(*parts):
    x = 0
    for p in parts:
        x ^= int.from_bytes(p, "little")
    return x.to_bytes(len(parts[0]), "little")


def rebuild(cols, p, q, n):
    """Data column n from the others: every way that the columns at hand allow, as [bytes]. cols: the data columns, None where one is lost; p, q likewise. cols[n] is not used."""
    out, others = [], [i for i in range(len(cols)) if i != n]
    lost = [i for i in others if cols[i] is None]
    if not lost and p is not None:
        out.append(xor(p, *[cols[i] for i in others]))
    if q is not None:
        if not lost:                                           # this one and P
            s = xor(q, *[gmul(_EXP[i], cols[i]) for i in others])
            out.append(gmul(ginv(_EXP[n]), s))
        if p is not None:
            for m in lost or others:                           # this one and another
                if len(lost) > 1:
                    break
                rest = [i for i in others if i != m]
                pd, qd = xor(p, *[cols[i] for i in rest]), xor(q, *[gmul(_EXP[i], cols[i]) for i in rest])
                k = ginv(_EXP[n] ^ _EXP[m])
                out.append(xor(gmul(k, qd), gmul(_EXP[_LOG[k] + m], pd)))
    return out


# ---- structures

class Dev:
    """One image: its size and its super block."""
    def __init__(self, path):
        self.path, self.name = str(path), os.path.basename(str(path))
        self.fd = os.open(path, os.O_RDONLY)
        self.size = os.lseek(self.fd, 0, 2)
        self.raw = self.read(SUPER, 4096) or bytes(4096)
        self.magic = self.raw[64:72] == MAGIC
        self.sb = Super(self.raw)

    def read(self, off, n):
        if off < 0 or off + n > self.size:
            return None
        b = os.pread(self.fd, n, off)
        return b if len(b) == n else None


class Super:
    F = {"bytenr": (48, 8), "flags": (56, 8), "generation": (72, 8), "root": (80, 8), "chunk_root": (88, 8), "log_root": (96, 8), "total_bytes": (112, 8), "bytes_used": (120, 8),
         "root_dir_objectid": (128, 8), "num_devices": (136, 8), "sectorsize": (144, 4), "nodesize": (148, 4), "leafsize": (152, 4), "stripesize": (156, 4), "sys_chunk_array_size": (160, 4),
         "chunk_root_generation": (164, 8), "compat_flags": (172, 8), "compat_ro_flags": (180, 8), "incompat_flags": (188, 8), "csum_type": (196, 2), "root_level": (198, 1),
         "chunk_root_level": (199, 1), "log_root_level": (200, 1), "devid": (201, 8), "dev_total": (209, 8), "dev_used": (217, 8), "cache_generation": (555, 8), "uuid_tree_generation": (563, 8)}

    def __init__(self, b):
        self.b = b
        for k, (o, n) in self.F.items():
            setattr(self, k, le(b, o, n))
        self.csum, self.fsid, self.dev_uuid, self.dev_fsid, self.metadata_uuid = b[:32], b[32:48], b[267:283], b[283:299], b[571:587]
        self.label = b[299:555]
        self.meta_fsid = self.metadata_uuid if self.incompat_flags >> 10 & 1 else self.fsid

    def array(self):
        """[(entry offset, key, chunk bytes)] of the system chunk array, as far as its entries can be told."""
        out, at, end = [], 811, 811 + min(self.sys_chunk_array_size, 2048)
        while at < end and at + 97 <= 811 + 2048:
            key = (le(self.b, at), self.b[at + 8], le(self.b, at + 9))
            n = 48 + 32 * le(self.b, at + 17 + 44, 2)
            out.append((at, key, bytes(self.b[at + 17:at + 17 + n])))
            if key[1] != CHUNK:
                break
            at += 17 + n
        return out

    def backups(self):
        F = ("root", "root_gen", "chunk", "chunk_gen", "extent", "extent_gen", "fs", "fs_gen", "dev", "dev_gen", "csum", "csum_gen", "total", "used", "devices")
        return [dict(zip(F, struct.unpack_from("<15Q", self.b, 2859 + 168 * i)), **{"root_level": self.b[2859 + 168 * i + 152]}) for i in range(4)]


class Chunk:
    def __init__(self, start, b, system=False):
        self.start, self.b, self.system = start, b, system
        self.length, self.owner, self.stripe_len, self.type = (le(b, 8 * i) for i in range(4))
        self.num, self.sub = le(b, 44, 2), le(b, 46, 2)
        self.stripes = [(le(b, 48 + 32 * i), le(b, 56 + 32 * i), b[64 + 32 * i:80 + 32 * i]) for i in range(self.num) if 80 + 32 * i <= len(b)]
        self.profile = 1 << (self.type & PROFILE).bit_length() >> 1   # of two bits the higher one counts, as for Linux
        self.end = start + self.length
        self.sick = False

    @property
    def parity(self):
        return 1 if self.profile & RAID5 else 2 if self.profile & RAID6 else 0

    @property
    def data(self):
        """Data stripes of a row."""
        p = self.profile
        return self.num if p & RAID0 else self.num // 2 if p & RAID10 else self.num - self.parity if self.parity else 1

    @property
    def per_dev(self):
        """Bytes on each device."""
        return self.length // self.data if self.data > 0 else self.length

    def place(self, off):
        """(row, column, offset in the unit) of an offset in the chunk; for a profile without rows (0, 0, off)."""
        if not self.profile & STRIPED:
            return 0, 0, off
        nr, r = divmod(off, K64)
        if self.data < 1:
            raise Bad("chunk-no-stripes" if not self.num else "chunk-stripes-for-profile", f"chunk {self.start}: {self.num} stripes")
        return nr // self.data, nr % self.data, r

    def copies(self, off):
        """[(stripe, offset behind the stripe's start)] of the direct copies of a byte."""
        row, col, r = self.place(off)
        p = self.profile
        if not p & STRIPED:
            return [(j, off) for j in range(len(self.stripes))]
        at = row * K64 + r
        if p & RAID10:
            return [(2 * col, at), (2 * col + 1, at)]
        return [((col + row) % self.num if self.parity else col, at)]


class Block:
    """A tree block: header fields, and items or key pointers."""
    def __init__(self, b, lg):
        self.b, self.lg = b, lg
        self.fsid, self.bytenr, self.flags, self.chunk_uuid = b[32:48], le(b, 48), le(b, 56), b[64:80]
        self.gen, self.owner, self.n, self.level = le(b, 80), le(b, 88), le(b, 96, 4), b[100]

    def key(self, i):
        o = 101 + (25 if self.level == 0 else 33) * i
        return le(self.b, o), self.b[o + 8], le(self.b, o + 9)

    def item(self, i):
        """(offset of the data in the block, size)"""
        o = 101 + 25 * i
        return 101 + le(self.b, o + 17, 4), le(self.b, o + 21, 4)

    def data(self, i):
        o, n = self.item(i)
        return self.b[o:o + n]

    def ptr(self, i):
        o = 101 + 33 * i
        return le(self.b, o + 17), le(self.b, o + 25)


class Item:
    __slots__ = ("key", "data", "leaf", "slot")

    def __init__(self, key, data, leaf, slot):
        self.key, self.data, self.leaf, self.slot = key, data, leaf, slot


def dir_records(b):
    """([(offset, location key, transid, type, name, data)], why it ends early or None) of a DIR_ITEM, DIR_INDEX or XATTR_ITEM."""
    out, o = [], 0
    while o < len(b):
        if o + 30 > len(b):
            return out, "header"
        dl, nl = le(b, o + 25, 2), le(b, o + 27, 2)
        out.append((o, (le(b, o), b[o + 8], le(b, o + 9)), le(b, o + 17), b[o + 29], b[o + 30:o + 30 + nl], b[o + 30 + nl:o + 30 + nl + dl], nl, dl))
        o += 30 + nl + dl
    return out, "record" if o > len(b) else None


def ref_records(b, ext=False):
    """([(offset, parent or None, index, name, name_len)], fault) of an INODE_REF or INODE_EXTREF item."""
    out, o, h = [], 0, 18 if ext else 10
    while o < len(b):
        if o + h > len(b):
            return out, "header"
        p, x, nl = (le(b, o), le(b, o + 8), le(b, o + 16, 2)) if ext else (None, le(b, o), le(b, o + 8, 2))
        out.append((o, p, x, b[o + h:o + h + nl], nl))
        o += h + nl
    return out, "record" if o > len(b) else None


class Inode:
    def __init__(self, b):
        self.generation, self.transid, self.size, self.nbytes, self.block_group = (le(b, 8 * i) for i in range(5))
        self.nlink, self.uid, self.gid, self.mode, self.rdev = le(b, 40, 4), le(b, 44, 4), le(b, 48, 4), le(b, 52, 4), le(b, 56)
        self.flags, self.sequence = le(b, 64), le(b, 72)
        self.atime, self.ctime, self.mtime, self.otime = ((int.from_bytes(b[o:o + 8], "little", signed=True), le(b, o + 8, 4)) for o in (112, 124, 136, 148))
        self.kind = S_IFMT.get(self.mode & 0o170000, "unknown")


class Extent:
    def __init__(self, off, b):
        self.off, self.b = off, b
        self.gen, self.ram, self.comp, self.enc, self.other, self.type = le(b, 0), le(b, 8), b[16] if len(b) > 16 else 0, b[17] if len(b) > 17 else 0, le(b, 18, 2), b[20] if len(b) > 20 else 255
        if self.type == 0:
            self.inline, self.len = b[21:], self.ram
        else:
            self.inline, (self.disk, self.disk_len, self.offset, self.len) = None, (le(b, 21 + 8 * i) for i in range(4))
        self.end = off + self.len


class RootItem:
    def __init__(self, id_, off, b):
        self.id, self.off, self.b = id_, off, b
        self.inode = Inode(b[:160]) if len(b) >= 160 else None
        self.generation, self.dirid, self.bytenr, self.byte_limit, self.bytes_used, self.last_snapshot, self.flags = (le(b, 160 + 8 * i) for i in range(7))
        self.refs, self.level = le(b, 216, 4), b[238] if len(b) > 238 else 0
        self.drop_progress, self.drop_level = (le(b, 220), b[228] if len(b) > 228 else 0, le(b, 229)), b[237] if len(b) > 237 else 0
        self.generation_v2 = le(b, 239) if len(b) >= 247 else None
        full = len(b) >= 439 and self.generation_v2 == self.generation
        self.full = full
        self.uuid, self.parent_uuid, self.received_uuid = (b[247 + 16 * i:263 + 16 * i] if full else bytes(16) for i in range(3))
        self.ctransid, self.otransid, self.stransid, self.rtransid = (le(b, 295 + 8 * i) if full else 0 for i in range(4))
        self.times = [(le(b, 327 + 12 * i), le(b, 335 + 12 * i, 4)) if full else (0, 0) for i in range(4)]     # ctime, otime, stime, rtime


# the faults of a leaf that Linux's tree checker refuses the block for; the others it reads past
LINUX_LEAF = {"BTRFS-CHK-DIR-013", "name-past-the-item", "name-length-over-255", "BTRFS-CHK-DIR-016", "entry-location", "items-without-inode", "BTRFS-CHK-EXTENT-017",
              "inline-length-differs", "extent-key-unaligned", "extent-field-unaligned", "extent-end-overflows", "inline-not-at-0", "BTRFS-CHK-INODE-016", "BTRFS-CHK-INODE-019",
              "inode-item-size", "reference-name-length", "extended-reference-name-length", "checksum-items-overlap", "checksum-items-place", "checksum-key-unaligned",
              "relocation-tree", "root-item-size", "root-reference-name-length", "BTRFS-CHK-SUBVOL-024", "attribute-value-past-the-item", "BTRFS-DMG-XATTR-012", "device-item-id",
              "keys-out-of-order", "item-data-place", "chunk-no-stripes", "chunk-stripes-for-profile", "chunk-sub-stripes", "chunk-stripe-length", "chunk-length",
              "BTRFS-CHK-CHUNK-013", "chunk-two-profiles", "chunk-item-size"}


# the faults of a tree block and of the checksums, all of which Linux refuses the block for
BLOCK_FAULTS = {"level-not-as-the-parent-says", "BTRFS-DMG-TREE-012", "first-key-not-pointer", "block-address", "BTRFS-DMG-TREE-013", "block-owner", "item-count-too-high",
                "keys-out-of-order", "item-data-place", "empty-leaf", "no-fs-root-item", "key-above-next-pointer", "BTRFS-CHK-CSUM-010", "BTRFS-CHK-CSUM-012",
                "sector-without-checksum", "checksum-items-overlap", "checksum-items-place", "checksum-key-unaligned", "BTRFS-CHK-SUPER-014", "BTRFS-CHK-CSUM-015", "BTRFS-DMG-CSUM-014",
                "checksums-of-nodatasum-file"}


def refuses(fault):
    """Whether Linux refuses the block for a fault. The location key of type 0 is one that its leaf check lets pass."""
    return fault[0] in BLOCK_FAULTS or fault[0] in LINUX_LEAF and not fault[1].endswith("of type 0")


class Vol:
    def __init__(self, paths, strict=True, replay=True):
        self.devs = [Dev(p) for p in paths]
        self.strict, self.replay = strict, replay
        self.faults, self.notes = {}, []
        self.blocks, self.chunks, self.starts, self.trees = {}, {}, [], {}
        self.bad_copies = []                                   # (logical address, copy, why) of tree block copies passed over
        self.log = None
        self.opened = False

    def fault(self, rule, where):
        w = self.faults.setdefault(rule, [])
        if len(w) < 20 and where not in w:
            w.append(where)

    # ---- the super block
    def super_faults(self, d):
        """[(rule, text, whether nothing behind it can be read)] of one device's primary super block."""
        s, out = d.sb, []
        if not d.magic:
            return [("BTRFS-CHK-SUPER-012", "no magic in the primary super block", True)]
        if s.csum_type not in CSUMS:
            return [("BTRFS-CHK-CSUM-015", f"checksum type {s.csum_type}", True)]
        w = CSUMS[s.csum_type][1]
        if digest(s.csum_type, d.raw[32:4096]) != s.csum[:w]:
            out.append(("BTRFS-CHK-SUPER-013", "the super block does not match its checksum", False))
        if s.bytenr != SUPER:
            out.append(("super-address", f"the primary super block says it lies at {s.bytenr}", False))
        if bad := [n for n in range(64) if s.incompat_flags >> n & 1 and n not in INCOMPAT]:
            out.append(("BTRFS-CHK-SUPER-014", f"unknown incompat bits {bad}", False))
        if bad := [n for n in range(64) if s.flags >> n & 1 and (n not in SFLAGS or n == 35)]:
            out.append(("BTRFS-CHK-SUPER-014", f"super flags {bad}", False))
        if s.flags >> 39 & 3:
            out.append(("BTRFS-DMG-CSUM-014", "a checksum conversion under way", False))
        pow2 = lambda v: v and not v & (v - 1)  # noqa: E731
        if not pow2(s.sectorsize) or not 4096 <= s.sectorsize <= K64:
            out.append(("sector-size-not-a-power", f"sector size {s.sectorsize}", True))
        if not pow2(s.nodesize) or not s.sectorsize <= s.nodesize <= K64:
            out.append(("sector-size-not-a-power", f"node size {s.nodesize}", True))
        if s.leafsize != s.nodesize:
            out.append(("leaf-size", f"leaf size {s.leafsize}, node size {s.nodesize}", False))
        if any(x >= 8 for x in (s.root_level, s.chunk_root_level, s.log_root_level)):
            out.append(("root-level-too-high", f"levels {s.root_level}, {s.chunk_root_level}, {s.log_root_level}", True))
            if s.root_level >= 8 or s.chunk_root_level >= 8:
                out.append(("root-not-as-named", "a root's level", True))
        if s.sectorsize and any(x % s.sectorsize for x in (s.root, s.chunk_root, s.log_root)):
            out.append(("root-not-as-named", "a root address is not aligned", True))
        if b"\0" not in s.label:
            out.append(("BTRFS-DMG-SUPER-017", "the label has no NUL", False))
        if s.dev_fsid != s.meta_fsid:
            out.append(("device-item-fsid", "dev_item.fsid is not the volume's", False))
        if s.num_devices == 0:
            out.append(("no-devices", "num_devices is 0", False))
        if s.sys_chunk_array_size > 2048 or s.sys_chunk_array_size < 97:
            out.append(("chunk-array-size", f"sys_chunk_array_size {s.sys_chunk_array_size}", False))
        at = 811
        for o, key, c in s.array():
            at = o + 17 + len(c)
            if key[1] != CHUNK or not le(c, 24) & SYSTEM:
                out.append(("array-entry-key", f"array entry at {o - 811}: key type {key[1]}, chunk type {le(c, 24):#x}", False))
                if key[1] != CHUNK:
                    at = o
                    break
        if at > 811 + s.sys_chunk_array_size:
            out.append(("chunk-array-size", f"the array's last entry ends {at - 811 - s.sys_chunk_array_size} bytes behind it", False))
        return out

    def members(self):
        """The devices of the first image's volume: of two with one devid the newer super block; self.sb is the newest member's."""
        first = self.devs[0]
        group = [d for d in self.devs if d.magic and d.sb.fsid == first.sb.fsid] if first.magic else []
        self.by_uuid = {}
        for d in self.devs:
            if d.magic:
                k = (d.sb.devid, d.sb.dev_uuid, d.sb.dev_fsid)
                if k not in self.by_uuid or d.sb.generation > self.by_uuid[k].sb.generation:
                    self.by_uuid[k] = d
        group = [d for d in group if self.by_uuid[(d.sb.devid, d.sb.dev_uuid, d.sb.dev_fsid)] is d]
        self.main = max(group, key=lambda d: d.sb.generation) if group else first
        self.sb, self.group = self.main.sb, group
        self.ss, self.ns, self.csum_type = self.sb.sectorsize, self.sb.nodesize, self.sb.csum_type
        self.items_dev = {}                                    # devid -> (uuid, fsid, item) of the chunk tree

    def device(self, devid, uuid):
        """The image that holds a stripe, or None: the device item of the devid says which fsid it has (a seed's own)."""
        fsids = [self.items_dev[devid][1]] if devid in self.items_dev else [self.sb.meta_fsid] + [d.sb.meta_fsid for d in self.devs if d.magic]
        for f in fsids:
            if d := self.by_uuid.get((devid, uuid, f)):
                return d
        return None

    # ---- logical addresses
    def add_chunk(self, c):
        self.chunks[c.start] = c
        self.starts = sorted(self.chunks)

    def chunk(self, lg):
        i = bisect_right(self.starts, lg) - 1
        c = self.chunks[self.starts[i]] if i >= 0 else None
        if c is None or lg >= c.end:
            raise Bad("address-in-no-chunk", f"logical address {lg} lies in no chunk")
        return c

    def column(self, c, j, at, n):
        devid, off, uuid = c.stripes[j]
        d = self.device(devid, uuid)
        return d.read(off + at, n) if d else None

    def split(self, lg, n):
        """[(chunk, offset in it, length)] of a range by chunk and, where the profile has rows, by unit."""
        out = []
        while n:
            c = self.chunk(lg)
            off = lg - c.start
            m = min(n, c.length - off, K64 - off % K64 if c.profile & STRIPED else n)
            out.append((c, off, m))
            lg, n = lg + m, n - m
        return out

    def ways(self, c, off, n):
        """Each way to have a range within one unit: [(name, bytes or None)], the direct copies first."""
        out = [(f"copy {k + 1}", self.column(c, j, at, n)) for k, (j, at) in enumerate(c.copies(off)) if j < len(c.stripes)]
        if c.parity:
            row, col, r = c.place(off)
            at = row * K64 + r
            get = lambda k: self.column(c, (k + row) % c.num, at, n)  # noqa: E731
            cols, p = [None if k == col else get(k) for k in range(c.data)], get(c.data)
            q = get(c.data + 1) if c.parity == 2 else None
            out += [(f"rebuilt {k + 1}", b) for k, b in enumerate(rebuild(cols, p, q, col))]
        return out

    def candidates(self, lg, n):
        """[(name, bytes)] of a range: of one that crosses units, the k-th way of each."""
        parts = [self.ways(*x) for x in self.split(lg, n)]
        if len(parts) == 1:
            return [(w, b) for w, b in parts[0] if b is not None]
        most = max((len(p) for p in parts), default=0)
        full = [[p[k] if k < len(p) and p[k][1] is not None else next(((w, b) for w, b in p if b is not None), (None, None)) for p in parts] for k in range(most)]
        return [(x[0][0], b"".join(b for _, b in x)) for x in full if all(b is not None for _, b in x)]

    # ---- tree blocks
    def header_faults(self, b, lg, level, gen, owner, first, is_root):
        k = Block(b, lg)
        w = CSUMS[self.csum_type][1]
        out = []
        if digest(self.csum_type, b[32:]) != b[:w]:
            out.append(("BTRFS-CHK-CSUM-012", "checksum"))
        if k.bytenr != lg:
            out.append(("block-address", f"says it lies at {k.bytenr}"))
        if k.fsid not in self.fsids():
            out.append(("BTRFS-DMG-TREE-013", f"fsid {k.fsid.hex()}"))
        if level is not None and k.level != level or k.level >= 8:
            out.append(("level-not-as-the-parent-says", f"level {k.level}, not {level}"))
        if gen is not None and k.gen != gen:
            out.append(("BTRFS-DMG-TREE-012", f"generation {k.gen}, not {gen}"))
        if owner is not None:
            files = lambda x: x == 5 or 256 <= x <= RESERVED_LAST  # noqa: E731
            if k.owner != owner and (is_root or not (files(owner) and files(k.owner))):
                out.append(("block-owner", f"owner {k.owner}, not {owner}"))
        lvl = level if level is not None and level < 8 else k.level
        if lvl and not 1 <= k.n <= (self.ns - 101) // 33:
            out.append(("item-count-too-high", f"{k.n} key pointers"))
        if lvl == 0 and k.n > (self.ns - 101) // 25:
            out.append(("item-data-place", f"{k.n} items"))
        if first is not None and lvl == 0 and k.n == 0:
            out.append(("empty-leaf", "an empty leaf below a node"))
        elif first is not None and not out and k.key(0) != first:
            out.append(("first-key-not-pointer", f"first key {k.key(0)}, not {first}"))
        return out

    def fsids(self):
        if self._fsids is None:
            self._fsids = {self.sb.meta_fsid} | {x[1] for x in self.items_dev.values()} | {d.sb.meta_fsid for d in self.devs if d.magic and d.sb.flags >> 32 & 1}
        return self._fsids

    _fsids = None

    def order_faults(self, k):
        out, last = [], None
        for i in range(k.n):
            key = k.key(i)
            if last is not None and key <= last:
                out.append(("keys-out-of-order", f"slot {i}: {key} behind {last}"))
            last = key
        if k.level == 0:
            end = self.ns
            for i in range(k.n):
                o, n = k.item(i)
                if o + n != end or o < 101 + 25 * k.n:
                    out.append(("item-data-place", f"slot {i}: data {o - 101}+{n}, the one before starts at {end - 101}"))
                end = o
        return out

    def block(self, lg, level=None, gen=None, owner=None, first=None, is_root=False, named=None):
        """The tree block at a logical address. named: the (level, generation) of the super block, a copy that has them goes first. Strict: the first copy without a fault that Linux sees, else Bad. Tolerant: the best copy; its faults are kept."""
        memo = (lg, level, gen, owner, first)
        if memo in self.blocks:
            return self.blocks[memo]
        found = []
        for way, b in sorted(self.candidates(lg, self.ns), key=lambda x: named is not None and (Block(x[1], lg).level, Block(x[1], lg).gen) != named):
            f = self.header_faults(b, lg, level, gen, owner, first, is_root)
            k = Block(b, lg)
            if level is not None and level < 8:
                k.level = level
            if not any(r in ("item-count-too-high", "item-data-place") for r, _ in f):
                if not any(r == "BTRFS-CHK-CSUM-012" for r, _ in f) or not self.strict:
                    f += self.order_faults(k)
                    if k.level == 0 and not f:
                        f += self.leaf_faults(k)
            found.append((way, k, f))
            if not [x for x in f if not self.strict or refuses(x)]:
                break
            if self.strict:
                self.bad_copies.append((lg, way, f[0]))
        if not found:
            raise Bad("DEV-missing", f"no copy of the tree block at {lg}")
        way, k, f = min(found, key=lambda x: len(x[2]))
        if self.strict and (hard := [x for x in f if refuses(x)]):
            raise Bad(hard[0][0], f"tree block {lg}: {hard[0][1]}")
        if not self.strict:
            for w, _, ff in found:
                for r, t in ff:
                    if w == way or r == "BTRFS-CHK-CSUM-012":
                        self.fault(r, f"block {lg} ({w}): {t}")
        k.way, k.faults = way, f
        self.blocks[memo] = k
        return k

    def leaf_faults(self, k):
        from btrfscheck import leaf_faults
        return leaf_faults(self, k)

    def walk(self, lg, level, gen, owner, first=None, is_root=True, above=None, visit=None, gaps=None):
        """Every item of a tree in the order of its blocks. visit(block, parent slot): each block. A block that cannot be read: strict raises, or with `gaps` notes
        there (first key, key after, Bad) of what it hides unless it is the root; tolerant marks the tree lost."""
        try:
            k = self.block(lg, level, gen, owner, first, is_root)
        except Bad as e:
            if self.strict:
                if gaps is None or is_root:
                    raise
                gaps.append((first, above, e))
                return
            self.fault(e.rule, str(e)) if e.rule != "DEV-missing" else self.notes.append(str(e))
            self.lost = True
            return
        if visit:
            visit(k)
        if any(r in ("block-owner", "item-count-too-high") for r, _ in k.faults):
            self.lost = True
            return
        ordered = not any(r == "keys-out-of-order" for r, _ in k.faults)
        if k.level == 0:
            for i in range(k.n):
                key = k.key(i)
                if above is not None and key >= above:
                    self.fault("key-above-next-pointer", f"block {lg} slot {i}: {key}, the next pointer says {above}")
                yield Item(key, k.data(i), k, i)
            return
        for i in range(k.n):
            p, g = k.ptr(i)
            nxt = (k.key(i + 1) if i + 1 < k.n else above) if ordered else None
            yield from self.walk(p, k.level - 1, g, owner, k.key(i), False, nxt, visit, gaps)

    # ---- opening
    def chunk_item(self, key, b, system=False):
        c = Chunk(key[2], b, system)
        from btrfscheck import chunk_faults
        f = chunk_faults(self, key, b)
        c.sick = bool(f)
        return c, f

    def open(self):
        """The chunk map, the root tree and the trees' root items. Raises Refused, in tolerant mode only when nothing more can be read."""
        self.members()
        stop = False
        for d in dict.fromkeys([self.main, *self.group, self.devs[0]]):
            for rule, text, ends in self.super_faults(d):
                self.fault(rule, f"{d.name}: {text}")
                stop |= ends and d is self.main
                if self.strict and d is self.main:
                    raise Refused(rule, f"{d.name}: {text}")
            if self.strict and d.sb.flags >> 36 & 1:           # Linux takes no such device into a volume
                raise Refused(None, f"{d.name}: a change of the fsid that did not end")
        if stop:
            raise Refused(None, "the super block")
        s = self.sb
        self.array = s.array()
        for _, key, b in self.array:
            if key[1] == CHUNK and b:
                c, f = self.chunk_item(key, b, True)
                for r, t in f:
                    self.fault(r, t)
                self.add_chunk(c)
        self.chunk_items, self.dev_items, self.lost = [], [], False
        try:
            k = self.block(s.chunk_root, None, None, 3, None, True, (s.chunk_root_level, s.chunk_root_generation))
        except Bad as e:
            if not self.array or e.rule == "address-in-no-chunk":
                raise Refused("address-in-no-chunk" if self.array and self.array[0][1][1] == CHUNK else "array-entry-key", f"chunk root: {e}") from None
            raise Refused(e.rule, f"chunk root: {e}") from None
        if (k.level, k.gen) != (s.chunk_root_level, s.chunk_root_generation) or k.level != Block(k.b, k.lg).level:
            self.fault("root-not-as-named", f"chunk root of level {k.level}, generation {k.gen}")
            raise Refused("root-not-as-named", "the chunk root is not the block that the super block names")
        self.chunk_blocks = []
        try:
            for it in self.walk(s.chunk_root, s.chunk_root_level, s.chunk_root_generation, 3, visit=self.chunk_blocks.append):
                if it.key[1] == DEV:
                    self.dev_items.append(it)
                    if len(it.data) >= 98:
                        self.items_dev.setdefault(le(it.data, 0), (it.data[66:82], it.data[82:98], it))
                elif it.key[1] == CHUNK:
                    self.chunk_items.append(it)
        except Bad as e:
            raise Refused(e.rule, f"chunk tree: {e}") from None
        self._fsids = None
        from btrfscheck import READS_PAST
        for it in self.chunk_items:
            c, f = self.chunk_item(it.key, it.data)
            for r, t in f:
                if self.strict and r not in READS_PAST:
                    raise Refused(r, t)
                self.fault(r, t)
            if it.key[2] not in self.chunks:
                self.add_chunk(c)
            elif not self.strict:
                self.chunks[it.key[2]].item = c
        try:
            k = self.block(s.root, None, None, 1, None, True, (s.root_level, s.generation))
        except Bad as e:
            self.fault(e.rule, f"root tree: {e}")
            raise Refused(e.rule, f"root tree: {e}") from None
        if (k.level, k.gen) != (s.root_level, s.generation):
            self.fault("root-not-as-named", f"root tree root of level {k.level}, generation {k.gen}, the super block says {s.root_level}, {s.generation}")
            raise Refused("root-not-as-named", "the root tree's root is not the block that the super block names")
        self.roots, self.root_items, self.root_blocks = {}, [], []
        try:
            for it in self.walk(s.root, s.root_level, s.generation, 1, visit=self.root_blocks.append):
                self.root_items.append(it)
                if it.key[1] == ROOT:
                    self.roots[(it.key[0], it.key[2])] = RootItem(it.key[0], it.key[2], it.data)
        except Bad as e:
            raise Refused(e.rule, f"root tree: {e}") from None
        if not any(k[0] == 5 for k in self.roots):
            self.fault("no-fs-root-item", "no root item 5")
            raise Refused("no-fs-root-item", "no root item of tree 5")
        self.opened = True
        if self.strict:
            for t in (2, 4, 5, 7, 11, DATARELOC):              # the trees that the mount reads: their root blocks
                if r := self.root(t):
                    try:
                        k = self.block(r.bytenr, r.level, r.generation, t, None, True)
                        if k.n == 0 and t != 7:
                            raise Bad("empty-leaf", f"tree {t} is empty")
                    except Bad as e:
                        raise Refused(e.rule, f"tree {t}: {e}") from None
            for devid, (uuid, fsid, _) in self.items_dev.items():   # also with `degraded`: a seed is no device that may be missing
                if fsid != self.sb.meta_fsid and self.device(devid, uuid) is None:
                    raise Refused(None, f"the seed device {devid} is missing")
            from btrfscheck import mount_faults
            for r, t in mount_faults(self):
                if r not in READS_PAST:
                    raise Refused(r, t)
        if s.log_root and self.replay:
            import btrfslog
            self.log = btrfslog.Log(self)
            self.log.apply()
        return self

    def root(self, tree):
        """The root item of a tree: of several with one id the one of the highest offset."""
        at = [k for k in self.roots if k[0] == tree]
        return self.roots[max(at, key=lambda k: k[1])] if at else None

    def tree(self, tree):
        """Tree object of a tree id, or None without a root item."""
        if tree not in self.trees:
            r = self.root(tree)
            self.trees[tree] = Tree(self, tree, r) if r else None
        return self.trees[tree]

    # ---- data
    def sums(self, lg, sectors):
        """[stored checksum or None] of data sectors."""
        if self._sums is None:
            self._sums, w = [], CSUMS[self.csum_type][1]
            t = self.tree(7)
            for it in t.items if t else ():
                if it.key[0] == CSUMOBJ and it.key[1] == CSUM:
                    self._sums.append((it.key[2], len(it.data) // w, it.data))
            self._sums += self.log.sums if self.log else []
            self._sums.sort(key=lambda x: x[0])
            self._sum_at = [x[0] for x in self._sums]
        out, w = [], CSUMS[self.csum_type][1]
        for i in range(sectors):
            a = lg + i * self.ss
            j = bisect_right(self._sum_at, a) - 1
            n = (a - self._sum_at[j]) // self.ss if j >= 0 else -1
            out.append(self._sums[j][2][n * w:n * w + w] if 0 <= n < (self._sums[j][1] if j >= 0 else 0) else None)
        return out

    _sums = None

    def sector(self, a, want):
        """One data sector by its checksum (None: unchecked). Raises Bad."""
        seen = self.candidates(a, self.ss)
        if not seen:
            raise Bad("DEV-missing", f"no copy of the sector at {a}")
        for way, b in seen:
            if want is None or digest(self.csum_type, b) == want:
                return b
        raise Bad("BTRFS-CHK-CSUM-010", f"no copy of the sector at {a} matches its checksum")

    def data(self, a, n, summed=True):
        """Bytes of an extent. The whole run at once where it is sound, else sector by sector."""
        out, want = [], self.sums(a, n // self.ss) if summed else [None] * (n // self.ss)
        if summed and None in want:
            raise Bad("sector-without-checksum", f"no checksum for the sector at {a + want.index(None) * self.ss}")
        for i, w in enumerate(want):
            out.append(self.sector(a + i * self.ss, w))
        return b"".join(out)


class Tree:
    """The items of one tree, in memory. `lost`: a part of it could not be read (tolerant mode). `gaps`: the parts that a strict reader cannot read: a search that ends in one raises."""
    def __init__(self, v, tree, root=None, items=None):
        self.v, self.id, self.root = v, tree, root
        self.blocks, self.gaps = [], []
        if items is None:
            before, v.lost = getattr(v, "lost", False), False
            items = list(v.walk(root.bytenr, root.level, root.generation, tree, visit=self.blocks.append, gaps=self.gaps)) if root.bytenr else []
            self.lost, v.lost = v.lost, before
        else:
            self.lost = False
        self.items = items
        self.index()

    def index(self):
        self.items.sort(key=lambda x: x.key)
        self.at = {}
        for it in self.items:
            self.at.setdefault(it.key, it)
        self.obj = {}
        for it in self.items:
            self.obj.setdefault(it.key[0], []).append(it)

    def reach(self, first, last):
        for lo, hi, e in self.gaps:
            if last >= lo and (hi is None or first < hi):
                raise e

    def get(self, *key):
        it = self.at.get(key)
        if it is None:
            self.reach(key, key)
        return it.data if it else None

    def of(self, ino, typ):
        self.reach((ino, typ, 0), (ino, typ, M64))
        return [it for it in self.obj.get(ino, ()) if it.key[1] == typ]

    def inode(self, ino):
        b = self.get(ino, INODE, 0)
        return Inode(b) if b is not None and len(b) >= 160 else None

    def extents(self, ino):
        return [Extent(it.key[2], it.data) for it in self.of(ino, EXTENT)]

    def listing(self, ino):
        """What readdir gives: [(name, location, type)] by index, from 2 on, the first record of each item."""
        out = []
        for it in self.of(ino, DIRINDEX):
            if it.key[2] == M64:
                raise Bad("index-at-the-end", "an index of 2^64-1", "EUCLEAN")
            r = dir_records(it.data)[0]
            if it.key[2] >= 2 and r:
                out.append((r[0][4], r[0][1], r[0][3] & 127))
        return out

    def lookup(self, ino, name):
        """What a lookup finds: (location, type) or None."""
        it = self.at.get(key := (ino, DIRITEM, name_hash(name)))
        if it is None:
            self.reach(key, key)
        for r in dir_records(it.data)[0] if it else ():
            if r[4] == name:
                return r[1], r[3] & 127
        return None

    def xattrs(self, ino):
        return {r[4]: r[5] for it in self.of(ino, XATTR) for r in dir_records(it.data)[0]}

    def piece(self, e, summed):
        """The bytes of an extent item's range, for a regular one."""
        v = self.v
        if e.type == 2 and not e.comp or e.type == 1 and e.disk == 0:
            return bytes(e.len)
        if e.comp:
            b = inflate(e.comp, v.data(e.disk, e.disk_len, summed), e.offset + e.len, v.ss)[e.offset:]
            return b + bytes(e.len - len(b))
        return v.data(e.disk + e.offset, e.len, summed)

    def read(self, ino, chunk=1 << 20):
        """A file's content as (offset, bytes) pieces, holes left out. Raises Bad."""
        n = self.inode(ino)
        summed, ss = not n.flags & NODATASUM, self.v.ss
        for e in self.extents(ino):
            if e.off >= n.size:
                break
            if e.type == 0:
                b = inflate(e.comp, e.inline, min(ss, e.ram), ss, True) if e.comp else e.inline[:min(ss, e.ram)]
                if e.comp and len(b) < min(e.ram, ss):
                    raise Bad("short-inline-stream", f"an inline stream of {len(b)} bytes for {e.ram}")
                yield e.off, b[:n.size - e.off]
            elif e.type == 1 and e.disk or e.comp:
                if e.comp:
                    yield e.off, self.piece(e, summed)[:n.size - e.off]
                else:
                    at = 0
                    while at < e.len and e.off + at < n.size:
                        m = min(chunk, e.len - at)
                        yield e.off + at, self.v.data(e.disk + e.offset + at, m, summed)[:n.size - e.off - at]
                        at += m


def content(tree, ino, limit=1 << 34):
    """(SHA-256 of the whole file, None) or (None, Bad). Of a file above `limit`: (None, None)."""
    n = tree.inode(ino)
    if n.size > limit:
        return None, None
    h, at, zero = hashlib.sha256(), 0, bytes(1 << 20)

    def hole(k):
        while k > 0:
            h.update(zero[:min(k, len(zero))])
            k -= len(zero)
    try:
        for o, b in tree.read(ino):
            hole(o - at)
            h.update(b if o >= at else b[at - o:])
            at = max(at, o + len(b))
    except Bad as e:
        return None, e
    hole(n.size - at)
    return h.hexdigest(), None


def entries(v, top=5, most=1 << 20):
    """What a mount with subvolid=5 shows: a dict per path. `error`: Bad of the object itself or of its data."""
    out, stack, above = [], [(b"/", top, 256, None, 0)], []
    while stack:
        path, tid, ino, stub, depth = stack.pop()
        level = 0 if path == b"/" else path.count(b"/")
        above[level:] = [(tid, ino)]                           # the objects on the way down to this one
        x = {"path": path, "tree": tid, "ino": ino, "type": "dir" if stub else None}
        out.append(x)
        if len(out) > most:
            raise Bad(None, "too many entries")
        if stub:
            x["stub"] = True
            continue
        try:
            t = v.tree(tid)
            n = t.inode(ino) if t else None
            if n is None:
                raise Bad("entry-without-inode", "no inode item", "ENOENT")
            x.update(type=n.kind, inode=n)
            x["xattrs"] = t.xattrs(ino)
            for name in (b"system.posix_acl_access", b"system.posix_acl_default"):
                from btrfscheck import acl_fault
                if f := acl_fault(x["xattrs"].get(name)):
                    del x["xattrs"][name]
                    x["error"] = Bad("BTRFS-CHK-XATTR-013" if f.startswith("tags") else "BTRFS-CHK-XATTR-010", f, "EOPNOTSUPP" if f.startswith("version") else "EINVAL")
            if n.kind == "symlink":
                e = t.extents(ino)
                if e and e[0].type != 0:
                    raise Bad("BTRFS-DMG-SYMLINK-007", "a target in a regular extent", "EUCLEAN")
                b = b"".join(b for _, b in t.read(ino))
                x["target"] = b.split(b"\0")[0]
            elif n.kind == "file":
                x["sha256"], e = content(t, ino)
                x["error"] = e or verity_fault(t, ino, n) or x.get("error")
            elif n.kind == "dir":
                sub = []
                for name, loc, kind in t.listing(ino):
                    p = path.rstrip(b"/") + b"/" + name
                    if b"/" in name or not name:
                        raise Bad("name-not-allowed" if name else "empty-name", "a name with a slash" if name else "an empty name")
                    if name in (b".", b".."):              # no program lists it beside the folder's own
                        continue
                    try:
                        hit = t.lookup(ino, name)
                        if hit is None:
                            raise Bad("entries-differ", "listed and not found", "ENOENT")
                        to = resolve(v, t, tid, ino, p, name, hit, depth)
                        if to[1:3] in above and not to[3]:
                            raise Bad("subvolume-in-itself" if hit[0][1] == ROOT else "folder-in-itself", "a folder that lies in itself", "ELOOP")
                        sub.append(to)
                    except Bad as e:
                        out.append({"path": p, "type": None, "error": e, "tree": tid, "ino": loc[0]})
                stack += [s for s in reversed(sub) if s]
        except Bad as e:
            x["error"] = e
    return out


def verity_fault(t, ino, n):
    """Why a file with fs-verity does not open: its descriptor item."""
    b = t.get(ino, VDESC, 0) if n.flags & RO_VERITY else None
    if b is None:
        return None
    if any(b[8:24]):
        return Bad("verity-descriptor-size", "reserved words", "EUCLEAN")
    have = sum(len(it.data) for it in t.of(ino, VDESC) if it.key[2] >= 1)
    return Bad("verity-descriptor-size", f"a descriptor of {le(b, 0)} bytes, {have} stored", "EIO") if le(b, 0) > have else None


def resolve(v, t, tid, ino, path, name, hit, depth):
    """The object behind an entry: (path, tree, inode, stub, depth). Raises Bad."""
    loc, kind = hit
    if loc[1] == INODE:
        n = t.inode(loc[0])
        if n is None:
            raise Bad("entry-without-inode", "no inode item", "ENOENT")
        if KINDS.get(kind) != n.kind:
            raise Bad("entry-type-not-inode", f"the entry says {KINDS.get(kind)}, the inode {n.kind}", "EUCLEAN")
        if depth > 200:
            raise Bad("folder-in-itself", "a loop", "ELOOP")
        return path, tid, loc[0], None, depth + 1
    if loc[1] != ROOT:
        raise Bad("entry-location", f"location {loc}", "EUCLEAN")
    r = v.root(loc[0])
    ref = v.root_ref(tid, loc[0])
    if r is None or ref is None or ref[0] != ino or ref[2] != name or r.refs == 0:
        return path, tid, 2, True, depth                       # no root behind it: the empty folder that Linux makes up
    if depth > 200:
        raise Bad("subvolume-in-itself", "a loop", "ELOOP")
    return path, loc[0], r.dirid, None, depth + 1


def root_ref(v, parent, child):
    for it in v.root_items:
        if it.key == (parent, ROOTREF, child) and len(it.data) >= 18:
            return le(it.data, 0), le(it.data, 8), it.data[18:18 + le(it.data, 16, 2)]
    return None


Vol.root_ref = root_ref


def main():
    a = sys.argv[1:]
    imgs = [x for x in a if not x.startswith("--")]
    if not imgs:
        print(__doc__)
        return 2
    if "--check" in a:
        from btrfscheck import Check
        c = Check(imgs)
        for r, w in sorted(c.broken.items()):
            print(f"{r}: {'; '.join(w[:3])}"[:400])
        for n in c.v.notes[:5]:
            print(f"note: {n}")
        return 1 if c.broken else 0
    v = Vol(imgs, replay="--no-replay" not in a)
    try:
        v.open()
    except Refused as e:
        print(f"refused: {e.rule}: {e}")
        return 1
    for x in entries(v):
        n, e = x.get("inode"), x.get("error")
        print(x["path"].decode("utf-8", "backslashreplace"), x["type"], n.size if n else "-", x.get("sha256") or x.get("target") or "-", f"{e.errno} {e.rule} {e}" if e else "")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.modules.setdefault("btrfsread", sys.modules["__main__"])
    sys.exit(main())
