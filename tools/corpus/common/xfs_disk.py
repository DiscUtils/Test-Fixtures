"""XFS on-disk structures read straight from the bytes of raw disks: the field tables, the checksums, and walkers of the AG headers, the
B-trees, inodes, forks, directories, attributes, quota, realtime groups and the log. Used by the tally (tally_xfs.py) and the field
editor (.claude/skills/corpus-xfs/scripts/xfs_edit.py); it writes nothing and runs no tool.

The layouts are those of linux 7.3 fs/xfs/libxfs/xfs_format.h, xfs_da_format.h, xfs_log_format.h and xfs_rtgroup.h.
`tests/fixture/test_tally_xfs.py` compiles the tables' offsets against those headers. The disk is read as it lies: a dirty log is
parsed, never replayed. A structure that does not hold together is added to `errors` and the walk goes on with the next one.
Python 3.9+, standard library.
"""
import array
import struct
import sys

BB = 512
NULL32, NULL64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF


class Bad(Exception):
    pass


# ---- field tables -------------------------------------------------------------------------------------------------------------------

def table(text):
    """'name:4 name:16u name:4l ...' -> {name: (offset, size, kind)}; kind b big-endian, l little-endian, s signed big-endian,
    u uuid, t text, x raw bytes. `name@off:4` places a field (a union)."""
    out, off = {}, 0
    for word in text.split():
        name, spec = word.split(":")
        kind = spec[-1] if spec[-1].isalpha() else "b"
        size = int(spec.rstrip("bslutx"))
        if "@" in name:
            name, at = name.split("@")
            out[name] = (int(at), size, kind)
            continue
        out[name] = (off, size, kind)
        off += size
    return out


SB = table("magicnum:4 blocksize:4 dblocks:8 rblocks:8 rextents:8 uuid:16u logstart:8 rootino:8 rbmino:8 rsumino:8 rextsize:4 "
           "agblocks:4 agcount:4 rbmblocks:4 logblocks:4 versionnum:2 sectsize:2 inodesize:2 inopblock:2 fname:12t blocklog:1 "
           "sectlog:1 inodelog:1 inopblog:1 agblklog:1 rextslog:1 inprogress:1 imax_pct:1 icount:8 ifree:8 fdblocks:8 frextents:8 "
           "uquotino:8 gquotino:8 qflags:2 flags:1 shared_vn:1 inoalignmt:4 unit:4 width:4 dirblklog:1 logsectlog:1 "
           "logsectsize:2 logsunit:4 features2:4 bad_features2:4 features_compat:4 features_ro_compat:4 features_incompat:4 "
           "features_log_incompat:4 crc:4l spino_align:4 pquotino:8 lsn:8 meta_uuid:16u metadirino:8 rgcount:4 rgextents:4 "
           "rgblklog:1 pad:7x rtstart:8 rtreserved:8")
AGF = table("magicnum:4 versionnum:4 seqno:4 length:4 bno_root:4 cnt_root:4 rmap_root:4 bno_level:4 cnt_level:4 rmap_level:4 "
            "flfirst:4 fllast:4 flcount:4 freeblks:4 longest:4 btreeblks:4 uuid:16u rmap_blocks:4 refcount_blocks:4 "
            "refcount_root:4 refcount_level:4 spare64:112x lsn:8 crc:4l spare2:4")
AGI = table("magicnum:4 versionnum:4 seqno:4 length:4 count:4 root:4 level:4 freecount:4 newino:4 dirino:4 unlinked:256x "
            "uuid:16u crc:4l pad32:4 lsn:8 free_root:4 free_level:4 iblocks:4 fblocks:4")
AGFL = table("magicnum:4 seqno:4 uuid:16u lsn:8 crc:4l")
RTSB = table("magicnum:4 crc:4l pad:4 fname:12t uuid:16u meta_uuid:16u")
RTBUF = table("magic:4 crc:4l owner:8 blkno:8 lsn:8 uuid:16u")
INODE = table("magic:2 mode:2 version:1 format:1 metatype:2 uid:4 gid:4 nlink:4 projid_lo:2 projid_hi:2 big_nextents:8 atime:8 "
              "mtime:8 ctime:8 size:8 nblocks:8 extsize:4 nextents:4 anextents:2 forkoff:1 aformat:1 dmevmask:4 dmstate:2 flags:2 "
              "gen:4 next_unlinked:4 crc:4l changecount:8 lsn:8 flags2:8 cowextsize:4 pad2:12x crtime:8 ino:8 uuid:16u "
              "flushiter@30:2 onlink@6:2 big_anextents@76:4 nrext64_pad@80:2 used_blocks@128:4")
DQUOT = table("magic:2 version:1 type:1 id:4 blk_hardlimit:8 blk_softlimit:8 ino_hardlimit:8 ino_softlimit:8 bcount:8 icount:8 "
              "itimer:4 btimer:4 iwarns:2 bwarns:2 pad0:4 rtb_hardlimit:8 rtb_softlimit:8 rtbcount:8 rtbtimer:4 rtbwarns:2 pad:2 "
              "fill:4x crc:4l lsn:8 uuid:16u")
SYMLINK = table("magic:4 offset:4 bytes:4 crc:4l uuid:16u owner:8 blkno:8 lsn:8")
RMT = table("magic:4 offset:4 bytes:4 crc:4l uuid:16u owner:8 blkno:8 lsn:8")
SBLOCK = table("magic:4 level:2 numrecs:2 leftsib:4 rightsib:4 blkno:8 lsn:8 uuid:16u owner:4 crc:4l")
LBLOCK = table("magic:4 level:2 numrecs:2 leftsib:8 rightsib:8 blkno:8 lsn:8 uuid:16u owner:8 crc:4l pad:4")
DA3 = table("forw:4 back:4 magic:2 pad:2 crc:4l blkno:8 lsn:8 uuid:16u owner:8 count:2 level:2 pad32:4")
DIR3 = table("magic:4 crc:4l blkno:8 lsn:8 uuid:16u owner:8")
LOGREC = table("magicno:4 cycle:4 version:4 len:4 lsn:8 tail_lsn:8 crc:4l prev_block:4 num_logops:4 cycle_data:256x fmt:4 "
               "fs_uuid:16u size:4 pad0:4 reserved:184x")
OPHDR = table("tid:4 len:4 clientid:1 flags:1 res2:2")
# where each structure's checksum is; the v5 superblock and every other v5 structure: little-endian CRC-32C with the field as zero
CRC_AT = {"sb": 224, "agf": 216, "agi": 312, "agfl": 32, "inode": 100, "sblock": 52, "lblock": 64, "da3": 12, "dir3": 4, "rmt": 12,
          "symlink": 12, "dquot": 108, "rtsb": 4, "rtbuf": 4}
# where each has the LSN of its last write (NULL64: none is kept); the others have none or are read before the log
LSN_AT = {"agf": 208, "agi": 320, "agfl": 24, "inode": 112, "sblock": 24, "lblock": 32, "da3": 24, "dir3": 16, "rmt": 48, "symlink": 48}
INO56 = (1 << 56) - 1   # an inode number in a folder inside its inode (XFS_MAXINUMBER, libxfs/xfs_dir2_sf.c)
SIZES = {"sb": 304, "agf": 224, "agi": 344, "agfl": 36, "rtsb": 60, "rtbuf": 48, "inode": 176, "dquot": 136, "symlink": 56,
         "rmt": 56, "sblock": 56, "lblock": 72, "da3": 64, "dir3": 48, "logrec": 512, "ophdr": 12}
TABLES = {"sb": SB, "agf": AGF, "agi": AGI, "agfl": AGFL, "rtsb": RTSB, "rtbuf": RTBUF, "inode": INODE, "dquot": DQUOT,
          "symlink": SYMLINK, "rmt": RMT, "sblock": SBLOCK, "lblock": LBLOCK, "da3": DA3, "dir3": DIR3, "logrec": LOGREC,
          "ophdr": OPHDR}


def uuid_text(b):
    h = b.hex()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


def text(b):
    return b.split(b"\0", 1)[0].decode("utf-8", "backslashreplace")


def get(tab, buf, name, base=0):
    off, size, kind = tab[name]
    b = buf[base + off:base + off + size]
    if len(b) != size:
        raise Bad(f"{name}: short read")
    if kind == "u":
        return uuid_text(b)
    if kind == "t":
        return text(b)
    if kind == "x":
        return bytes(b)
    return int.from_bytes(b, "little" if kind == "l" else "big", signed=kind == "s")


def fields(tab, buf, base=0, skip=()):
    return {n: get(tab, buf, n, base) for n in tab if n not in skip}


def be(buf, off, size):
    return int.from_bytes(buf[off:off + size], "big")


# ---- CRC-32C ------------------------------------------------------------------------------------------------------------------------

def _tables():
    t0 = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ (0x82F63B78 if c & 1 else 0)
        t0.append(c)
    out = [t0]
    for _ in range(7):
        p = out[-1]
        out.append([(p[i] >> 8) ^ t0[p[i] & 0xFF] for i in range(256)])
    return out


_T = _tables()


def crc32c(data, crc=0xFFFFFFFF):
    """The running CRC (no final inversion), slicing by 8."""
    t0, t1, t2, t3, t4, t5, t6, t7 = _T
    n = len(data) // 8
    words = array.array("Q")
    words.frombytes(bytes(data[:n * 8]))
    if sys.byteorder == "big":
        words.byteswap()
    for w in words:
        if w == 0 and crc == 0:
            continue
        w ^= crc
        crc = (t7[w & 255] ^ t6[(w >> 8) & 255] ^ t5[(w >> 16) & 255] ^ t4[(w >> 24) & 255]
               ^ t3[(w >> 32) & 255] ^ t2[(w >> 40) & 255] ^ t1[(w >> 48) & 255] ^ t0[w >> 56])
    for b in data[n * 8:]:
        crc = (crc >> 8) ^ t0[(crc ^ b) & 255]
    return crc


def checksum(buf, crc_at):
    """The checksum XFS stores in the little-endian field at crc_at of buf: CRC-32C with that field as zero."""
    return crc32c(bytes(buf[crc_at + 4:]), crc32c(b"\0\0\0\0", crc32c(bytes(buf[:crc_at])))) ^ 0xFFFFFFFF


def crc_ok(buf, crc_at):
    return int.from_bytes(buf[crc_at:crc_at + 4], "little") == checksum(buf, crc_at)


# ---- names --------------------------------------------------------------------------------------------------------------------------

VERSION_BITS = [(0x10, "attr"), (0x20, "nlink"), (0x40, "quota"), (0x80, "align"), (0x100, "dalign"), (0x200, "shared"),
                (0x400, "logv2"), (0x800, "sector"), (0x1000, "extflg"), (0x2000, "dirv2"), (0x4000, "borg"), (0x8000, "morebits")]
FEATURES2 = [(1, "reserved1"), (2, "lazysbcount"), (4, "reserved4"), (8, "attr2"), (0x10, "parent"), (0x80, "projid32"),
             (0x100, "crc"), (0x200, "ftype")]
RO_COMPAT = [(1, "finobt"), (2, "rmapbt"), (4, "reflink"), (8, "inobtcnt")]
INCOMPAT = [(1, "ftype"), (2, "spinodes"), (4, "meta_uuid"), (8, "bigtime"), (0x10, "needsrepair"), (0x20, "nrext64"),
            (0x40, "exchrange"), (0x80, "parent"), (0x100, "metadir"), (0x200, "zoned"), (0x400, "zone_gaps")]
LOG_INCOMPAT = [(1, "xattrs")]
QFLAGS = [(1, "uquota_acct"), (2, "uquota_enfd"), (4, "uquota_chkd"), (8, "pquota_acct"), (0x10, "oquota_enfd"), (0x20, "oquota_chkd"),
          (0x40, "gquota_acct"), (0x80, "gquota_enfd"), (0x100, "gquota_chkd"), (0x200, "pquota_enfd"), (0x400, "pquota_chkd")]
DIFLAGS = [(1 << i, n) for i, n in enumerate(("realtime", "prealloc", "newrtbm", "immutable", "append", "sync", "noatime", "nodump",
                                              "rtinherit", "projinherit", "nosymlinks", "extsize", "extszinherit", "nodefrag",
                                              "filestream", "unknown_bit15"))]
DIFLAGS2 = [(1 << i, n) for i, n in enumerate(("dax", "reflink", "cowextsize", "bigtime", "nrext64", "metadata"))]
FORMATS = {0: "dev", 1: "local", 2: "extents", 3: "btree", 4: "uuid", 5: "meta_btree"}
TYPES = {0o100000: "file", 0o040000: "dir", 0o120000: "symlink", 0o020000: "chardev", 0o060000: "blockdev", 0o010000: "fifo",
         0o140000: "socket"}
METATYPES = {0: "unknown", 1: "dir", 2: "usrquota", 3: "grpquota", 4: "prjquota", 5: "rtbitmap", 6: "rtsummary", 7: "rtrmap",
             8: "rtrefcount"}
FTYPES = {0: "unknown", 1: "file", 2: "dir", 3: "chardev", 4: "blockdev", 5: "fifo", 6: "socket", 7: "symlink", 8: "whiteout"}
RMAP_OWNERS = {-1: "null", -2: "unknown", -3: "fs", -4: "log", -5: "ag", -6: "inobt", -7: "inodes", -8: "refc", -9: "cow"}
MAGICS = {0x41425442: "bnobt", 0x41423342: "bnobt", 0x41425443: "cntbt", 0x41423343: "cntbt", 0x49414254: "inobt",
          0x49414233: "inobt", 0x46494254: "finobt", 0x46494233: "finobt", 0x524D4233: "rmapbt", 0x52334643: "refcountbt",
          0x424D4150: "bmbt", 0x424D4133: "bmbt", 0x4D415052: "rtrmapbt", 0x52434E54: "rtrefcountbt"}
# record length, key length (a tree with overlapping records keeps a low and a high key), and whether the tree has long pointers
TREES = {"bnobt": (8, 8, False), "cntbt": (8, 8, False), "inobt": (16, 4, False), "finobt": (16, 4, False),
         "rmapbt": (24, 40, False), "refcountbt": (12, 4, False), "bmbt": (16, 8, True), "rtrmapbt": (24, 40, True),
         "rtrefcountbt": (12, 4, True)}


def bit_names(v, table_, prefix="unknown_0x"):
    out = [n for bit, n in table_ if v & bit]
    known = 0
    for bit, _ in table_:
        known |= bit
    rest, bit = v & ~known, 1
    while rest:
        if rest & 1:
            out.append(f"{prefix}{bit:x}")
        rest >>= 1
        bit <<= 1
    return out


def da_hash(name):
    """xfs_da_hashname (libxfs/xfs_da_btree.c)."""
    h, i, n = 0, 0, len(name)
    while n >= 4:
        h = (name[i] << 21) ^ (name[i + 1] << 14) ^ (name[i + 2] << 7) ^ name[i + 3] ^ (((h << 28) | (h >> 4)) & NULL32)
        i, n = i + 4, n - 4
    rol = lambda v, s: ((v << s) | (v >> (32 - s))) & NULL32  # noqa: E731
    if n == 3:
        return ((name[i] << 14) ^ (name[i + 1] << 7) ^ name[i + 2] ^ rol(h, 21)) & NULL32
    if n == 2:
        return ((name[i] << 7) ^ name[i + 1] ^ rol(h, 14)) & NULL32
    if n == 1:
        return (name[i] ^ rol(h, 7)) & NULL32
    return h


# ---- the volume ---------------------------------------------------------------------------------------------------------------------

class Disk:
    """A raw disk or image file, read with a small cache of whole reads."""

    def __init__(self, path):
        self.path = str(path)
        self.f = open(path, "rb")
        self.f.seek(0, 2)
        self.size = self.f.tell()

    def read(self, off, n):
        if off < 0 or off + n > self.size:
            raise Bad(f"read of {n} bytes at {off} past the end of the disk ({self.size})")
        self.f.seek(off)
        return self.f.read(n)

    def close(self):
        self.f.close()


class Fork:
    """A data or attribute fork: its format, extents [(startoff, fsblock, count, unwritten)], B-tree shape, and local bytes."""

    def __init__(self, fmt, raw):
        self.format, self.raw = fmt, raw
        self.extents, self.levels, self.root_recs, self.btree_blocks, self.leaf_recs = [], 0, 0, [], []
        self.dev = None


class Inode:
    def __init__(self, vol, ino, buf):
        self.vol, self.ino, self.buf = vol, ino, buf
        self.f = fields(INODE, buf)
        f = self.f
        self.v3 = f["version"] >= 3
        self.core = 176 if self.v3 else 100
        self.mode = f["mode"]
        self.type = TYPES.get(self.mode & 0o170000, "other")
        self.flags = bit_names(f["flags"], DIFLAGS)
        self.flags2 = bit_names(f["flags2"], DIFLAGS2) if self.v3 else []
        big = "nrext64" in self.flags2
        self.nextents = f["big_nextents"] if big else f["nextents"]
        self.anextents = f["big_anextents"] if big else f["anextents"]
        area = vol.isize - self.core
        self.dsize = f["forkoff"] * 8 if f["forkoff"] else area
        self.asize = area - self.dsize if f["forkoff"] else 0
        self.nlink = f["onlink"] if f["version"] == 1 else f["nlink"]
        self.metadata = "metadata" in self.flags2

    def time(self, name):
        """The timestamp in nanoseconds since 1970."""
        v = self.f[name]
        if "bigtime" in self.flags2:
            return v - (2 ** 31) * 10 ** 9
        sec = v >> 32
        return (sec - 2 ** 32 if sec & 0x80000000 else sec) * 10 ** 9 + (v & NULL32)

    def fork(self, attr=False):
        f = self.f
        if attr:
            if not f["forkoff"]:
                return None
            fmt, off, size, n = FORMATS.get(f["aformat"], "?"), self.core + self.dsize, self.asize, self.anextents
        else:
            fmt, off, size, n = FORMATS.get(f["format"], "?"), self.core, self.dsize, self.nextents
        raw = self.buf[off:off + size]
        fk = Fork(fmt, raw)
        fk.count, fk.size = n, size
        if fmt == "extents":
            if n * 16 > size:
                raise Bad(f"inode {self.ino}: {n} extents do not fit the fork of {size} bytes")
            fk.extents = [bmbt_rec(raw, i * 16) for i in range(n)]
        elif fmt == "btree":
            self.vol.walk_bmbt(self, fk)
        elif fmt == "dev":
            fk.dev = be(raw, 0, 4)
        return fk


def bmbt_rec(buf, off):
    l0, l1 = struct.unpack_from(">QQ", buf, off)
    return ((l0 >> 9) & ((1 << 54) - 1), ((l0 & 0x1FF) << 43) | (l1 >> 21), l1 & 0x1FFFFF, bool(l0 >> 63))


class Volume:
    """One XFS file system over its disks. `log` and `rt`: the raw disks of an external log and of the realtime section."""

    def __init__(self, disk, log=None, rt=None):
        self.disk, self.logdisk, self.rtdisk = Disk(disk), Disk(log) if log else None, Disk(rt) if rt else None
        self.errors, self.bad_crc, self.crc_checked, self.lsns = [], [], 0, {}
        self.sbbuf = self.disk.read(0, SIZES["sb"])
        self.sb = fields(SB, self.sbbuf)
        s = self.sb
        if s["magicnum"] != 0x58465342:
            raise Bad(f"no XFS superblock (magic {s['magicnum']:#x})")
        self.bs, self.ss, self.isize = s["blocksize"], s["sectsize"], s["inodesize"]
        if self.bs != 1 << s["blocklog"] or not 9 <= s["blocklog"] <= 16 or self.isize != 1 << s["inodelog"] \
                or self.ss != 1 << s["sectlog"] or not s["agcount"]:
            raise Bad(f"superblock geometry: block size {self.bs}, sector {self.ss}, inode {self.isize}, {s['agcount']} AGs")
        self.version = s["versionnum"] & 0xF
        self.v5 = self.version == 5
        self.ro = bit_names(s["features_ro_compat"], RO_COMPAT) if self.v5 else []
        self.incompat = bit_names(s["features_incompat"], INCOMPAT) if self.v5 else []
        self.features2 = bit_names(s["features2"], FEATURES2) if s["versionnum"] & 0x8000 else []
        self.meta_uuid = s["meta_uuid"] if "meta_uuid" in self.incompat else s["uuid"]
        self.ftype = "ftype" in self.incompat or "ftype" in self.features2
        self.metadir = "metadir" in self.incompat
        self.dirblk = self.bs << s["dirblklog"]
        self.agis, self.agfs, self.inodes = [], [], {}

    # ---- addresses
    def fsb(self, fsblock):
        """The byte offset of a data-device fsblock."""
        ag, bno = fsblock >> self.sb["agblklog"], fsblock & ((1 << self.sb["agblklog"]) - 1)
        if ag >= self.sb["agcount"] or bno >= self.sb["agblocks"]:
            raise Bad(f"fsblock {fsblock} is outside the volume")
        return (ag * self.sb["agblocks"] + bno) * self.bs

    def rt_offset(self, rtblock):
        """The byte offset on the realtime device of a realtime block (with groups: group number and block number)."""
        s = self.sb
        if self.metadir and s["rgcount"]:
            shift = s["rgblklog"]
            rtblock = (rtblock >> shift) * self.rt_stride() + (rtblock & ((1 << shift) - 1))
        return rtblock * self.bs

    def rt_stride(self):
        """Blocks from one realtime group to the next: its size, or with zone gaps the power of two (xfs_rtb_to_daddr, has_daddr_gaps)."""
        return 1 << self.sb["rgblklog"] if "zone_gaps" in self.incompat else self.sb["rgextents"] * self.sb["rextsize"]

    def read_rt(self, rtblock, n):
        if self.rtdisk:
            return self.rtdisk.read(self.rt_offset(rtblock), n)
        if self.sb["rtstart"]:   # an internal realtime section (zoned)
            return self.disk.read(self.sb["rtstart"] * self.bs + self.rt_offset(rtblock), n)
        raise Bad("the realtime device is not among the disks")

    def read_fs(self, fsblock, n):
        return self.disk.read(self.fsb(fsblock), n)

    def ino_offset(self, ino):
        s = self.sb
        ag = ino >> (s["agblklog"] + s["inopblog"])
        agino = ino & ((1 << (s["agblklog"] + s["inopblog"])) - 1)
        if ag >= s["agcount"] or (agino >> s["inopblog"]) >= s["agblocks"]:
            raise Bad(f"inode number {ino} is outside the volume")
        return (ag * s["agblocks"] + (agino >> s["inopblog"])) * self.bs + (agino & ((1 << s["inopblog"]) - 1)) * self.isize

    def err(self, what):
        self.errors.append(str(what))

    def crc(self, buf, kind, what):
        """Count one v5 structure's checksum; a wrong one goes in bad_crc as `<kind> <what>`. Its LSN goes in lsns."""
        if not self.v5:
            return True
        self.crc_checked += 1
        if kind in LSN_AT:
            self.lsns[what] = be(buf, LSN_AT[kind], 8)
        if crc_ok(buf, CRC_AT[kind]):
            return True
        self.bad_crc.append(what)
        return False

    # ---- allocation groups
    def ag_base(self, ag):
        return ag * self.sb["agblocks"] * self.bs

    def read_ags(self):
        """agfs, agis, agfls (lists by AG number; None where unreadable) and secondary superblocks."""
        self.agfs, self.agis, self.agfls, self.secondaries = [], [], [], []
        for ag in range(self.sb["agcount"]):
            b = self.ag_base(ag)
            for store, kind, tab, sector in ((self.agfs, "agf", AGF, 1), (self.agis, "agi", AGI, 2)):
                try:
                    buf = self.disk.read(b + sector * self.ss, self.ss)
                    d = fields(tab, buf)
                    d["crc_ok"] = self.crc(buf, kind, f"{kind} {ag}")
                    if d["magicnum"] != {"agf": 0x58414746, "agi": 0x58414749}[kind]:
                        raise Bad(f"{kind} {ag}: magic {d['magicnum']:#x}")
                    if kind == "agi":
                        d["unlinked"] = list(struct.unpack(">64I", d["unlinked"]))
                    store.append(d)
                except Bad as e:
                    self.err(e)
                    store.append(None)
            try:
                buf = self.disk.read(b + 3 * self.ss, self.ss)
                head = 36 if self.v5 else 0
                d = fields(AGFL, buf) if self.v5 else {}
                if self.v5:
                    d["crc_ok"] = self.crc(buf, "agfl", f"agfl {ag}")
                d["slots"] = [be(buf, o, 4) for o in range(head, self.ss - 3, 4)]
                self.agfls.append(d)
            except Bad as e:
                self.err(e)
                self.agfls.append(None)
            if ag:
                try:
                    buf = self.disk.read(b, self.ss)
                    d = fields(SB, buf)
                    d["crc_ok"] = self.crc(buf, "sb", f"sb {ag}")
                    self.secondaries.append(d)
                except Bad as e:
                    self.err(e)
                    self.secondaries.append(None)
        if self.v5:
            self.crc(self.disk.read(0, self.ss), "sb", "sb 0")

    def walk_short(self, ag, root, levels, tree):
        """A short-pointer B-tree of an AG: ([records as bytes offsets into], shape). Returns (records, info); records are raw bytes."""
        rec, key, _ = TREES[tree]
        hdr = 56 if self.v5 else 16
        info = {"levels": levels, "blocks": 0, "leaves": 0, "min_leaf": None, "max_leaf": 0, "root_recs": None, "addrs": []}
        recs = []
        maxptr = (self.bs - hdr) // (key + 4)
        seen = set()

        def visit(bno, level):
            if bno in seen:
                raise Bad(f"{tree} of AG {ag}: block {bno} is reached twice")
            seen.add(bno)
            if bno >= self.sb["agblocks"]:
                raise Bad(f"{tree} of AG {ag}: block {bno} is outside the AG")
            buf = self.disk.read(self.ag_base(ag) + bno * self.bs, self.bs)
            m, lev, n = be(buf, 0, 4), be(buf, 4, 2), be(buf, 6, 2)
            if MAGICS.get(m) != tree:
                raise Bad(f"{tree} of AG {ag}: block {bno} has magic {m:#x}")
            if lev != level:
                raise Bad(f"{tree} of AG {ag}: block {bno} is level {lev}, expected {level}")
            self.crc(buf, "sblock", f"{tree} {ag}/{bno}")
            info["blocks"] += 1
            info["addrs"].append(bno)
            if level == levels - 1:
                info["root_recs"] = n
            if level == 0:
                if hdr + n * rec > self.bs:
                    raise Bad(f"{tree} of AG {ag}: block {bno} claims {n} records")
                info["leaves"] += 1
                info["max_leaf"] = max(info["max_leaf"], n)
                info["min_leaf"] = n if info["min_leaf"] is None else min(info["min_leaf"], n)
                recs.extend(buf[hdr + i * rec:hdr + (i + 1) * rec] for i in range(n))
            else:
                if n > maxptr:
                    raise Bad(f"{tree} of AG {ag}: block {bno} claims {n} pointers")
                for i in range(n):
                    visit(be(buf, hdr + maxptr * key + i * 4, 4), level - 1)
        try:
            if not levels:
                raise Bad(f"{tree} of AG {ag}: no levels")
            visit(root, levels - 1)
        except Bad as e:
            self.err(e)
        info["capacity"] = (self.bs - hdr) // rec
        return recs, info

    # ---- inodes
    def inode_chunks(self, ag):
        """[(first agino, holemask, count, freecount, free mask)] of the inode B-tree, and the tree's shape."""
        agi = self.agis[ag]
        if not agi:
            return [], None
        recs, info = self.walk_short(ag, agi["root"], agi["level"], "inobt")
        return [self.chunk(r) for r in recs], info

    def chunk(self, r):
        sparse = "spinodes" in self.incompat
        start, free = be(r, 0, 4), be(r, 8, 8)
        return (start, be(r, 4, 2), r[6], r[7], free) if sparse else (start, 0, 64, be(r, 4, 4), free)

    def inode(self, ino):
        if ino not in self.inodes:
            buf = self.disk.read(self.ino_offset(ino), self.isize)
            if be(buf, 0, 2) != 0x494E:
                raise Bad(f"inode {ino}: magic {be(buf, 0, 2):#x}")
            i = Inode(self, ino, buf)
            i.crc_ok = self.crc(buf, "inode", f"inode {ino}") if i.v3 else True
            self.inodes[ino] = i
        return self.inodes[ino]

    def walk_bmbt(self, inode, fk):
        """The extents of a B-tree fork: the root in the inode (keys then pointers, xfs_bmdr_block), then the bmbt blocks."""
        raw, hdr = fk.raw, 72 if self.v5 else 24
        level, n = be(raw, 0, 2), be(raw, 2, 2)
        maxr = (len(raw) - 4) // 16
        fk.levels, fk.root_recs = level + 1, n
        if not level or n > maxr:
            raise Bad(f"inode {inode.ino}: bmbt root of level {level} with {n} records")
        maxptr, seen = (self.bs - hdr) // 16, set()

        def visit(fsb, lev):
            if fsb in seen:
                raise Bad(f"inode {inode.ino}: bmbt block {fsb} is reached twice")
            seen.add(fsb)
            buf = self.read_fs(fsb, self.bs)
            m, got, cnt = be(buf, 0, 4), be(buf, 4, 2), be(buf, 6, 2)
            if MAGICS.get(m) != "bmbt" or got != lev:
                raise Bad(f"inode {inode.ino}: bmbt block {fsb} has magic {m:#x} level {got}, expected level {lev}")
            self.crc(buf, "lblock", f"bmbt {fsb}")
            fk.btree_blocks.append(fsb)
            if lev == 0:
                if hdr + cnt * 16 > self.bs:
                    raise Bad(f"inode {inode.ino}: bmbt block {fsb} claims {cnt} records")
                fk.leaf_recs.append(cnt)
                fk.extents.extend(bmbt_rec(buf, hdr + i * 16) for i in range(cnt))
            else:
                for i in range(cnt):
                    visit(be(buf, hdr + maxptr * 8 + i * 8, 8), lev - 1)
        for i in range(n):
            visit(be(raw, 4 + maxr * 8 + i * 8, 8), level - 1)

    def walk_rtroot(self, inode, tree):
        """The records of a realtime rmap or refcount B-tree, whose root is in the inode's data fork (meta_btree)."""
        rec, key, _ = TREES[tree]
        raw = inode.fork().raw
        level, n = be(raw, 0, 2), be(raw, 2, 2)
        info = {"levels": level + 1, "blocks": 0, "root_recs": n}
        if level == 0:
            return [raw[4 + i * rec:4 + (i + 1) * rec] for i in range(n)], info
        # the root in the inode has room for two keys to a pointer also in the refcount tree, which stores one (xfs_rtrefcountbt_droot_maxrecs)
        room = 2 * key if tree == "rtrefcountbt" else key
        recs, maxr, maxptr = [], (len(raw) - 4) // (room + 8), (self.bs - 72) // (key + 8)

        def visit(fsb, lev):
            buf = self.read_fs(fsb, self.bs)
            if MAGICS.get(be(buf, 0, 4)) != tree or be(buf, 4, 2) != lev:
                raise Bad(f"{tree} of inode {inode.ino}: block {fsb} has magic {be(buf, 0, 4):#x} level {be(buf, 4, 2)}")
            self.crc(buf, "lblock", f"{tree} {fsb}")
            info["blocks"] += 1
            cnt = be(buf, 6, 2)
            if lev == 0:
                recs.extend(buf[72 + i * rec:72 + (i + 1) * rec] for i in range(cnt))
            else:
                for i in range(cnt):
                    visit(be(buf, 72 + maxptr * key + i * 8, 8), lev - 1)
        for i in range(n):
            visit(be(raw, 4 + maxr * key + i * 8, 8), level - 1)
        return recs, info

    def fork_block(self, fk, dablk, blocks):
        """`blocks` file blocks from `dablk` of a fork, joined over its extents; None in a hole."""
        out = b""
        want = dablk
        while want < dablk + blocks:
            for off, start, cnt, _ in fk.extents:
                if off <= want < off + cnt:
                    n = min(off + cnt, dablk + blocks) - want
                    out += self.read_fs(start + want - off, n * self.bs)
                    want += n
                    break
            else:
                return None
        return out

    # ---- directories
    def directory(self, inode):
        """{"form", "entries": [(name bytes, ino, ftype, offset)], "parent", ...shape facts}."""
        fk = inode.fork()
        d = {"form": "?", "entries": [], "parent": None}
        if fk.format == "local":
            return self.dir_short(inode, fk.raw, d)
        s, leaf_at, free_at = self.sb, (1 << 35) >> self.sb["blocklog"], (1 << 36) >> self.sb["blocklog"]
        per = 1 << s["dirblklog"]
        data = sorted({(o + i) // per * per for o, _, c, _ in fk.extents for i in range(c) if o + i < leaf_at})
        leaves = sorted({(o + i) // per * per for o, _, c, _ in fk.extents for i in range(c) if leaf_at <= o + i < free_at})
        frees = sorted({(o + i) // per * per for o, _, c, _ in fk.extents for i in range(c) if o + i >= free_at})
        d.update(data_blocks=len(data), leaf_blocks=len(leaves), free_blocks=len(frees), stale=0, unused=0, bestfree=[],
                 hole=bool(data) and data[-1] != (len(data) - 1) * per, dirblk_split=False, node_levels=0, hash_dups=0)
        for db in data:
            if sum(1 for o, _, c, _ in fk.extents if o < db + per and o + c > db) > 1:
                d["dirblk_split"] = True
            buf = self.fork_block(fk, db, per)
            if buf is None:
                raise Bad(f"directory {inode.ino}: hole inside directory block {db}")
            m = be(buf, 0, 4)
            if m not in (0x58443242, 0x58443244, 0x58444233, 0x58444433):
                raise Bad(f"directory {inode.ino}: block {db} has magic {m:#x}")
            if m in (0x58444233, 0x58444433):
                self.crc(buf, "dir3", f"dir {inode.ino}/{db}")
            block = m in (0x58443242, 0x58444233)
            head = 64 if m in (0x58444233, 0x58444433) else 16
            free0 = 48 if head == 64 else 4
            d["bestfree"].append([be(buf, free0 + 4 * i + 2, 2) for i in range(3)])
            end = len(buf)
            if block:
                cnt, stale = be(buf, end - 8, 4), be(buf, end - 4, 4)
                d["stale"] += stale
                end -= 8 + cnt * 8
                hashes = [be(buf, end + 8 * i, 4) for i in range(cnt)]
                d["hash_dups"] = len(hashes) - len(set(hashes))
                d["leaf_entries"] = cnt
            self.dir_data(inode, buf, head, end, db * self.bs, d)
        if not leaves:
            d["form"] = "block"
            return d
        d["form"] = "leaf"
        hashes, runs, capacity = [], [], (len(buf) - 64) // 8 if self.v5 else (len(buf) - 16) // 8
        for lb in leaves:
            buf = self.fork_block(fk, lb, per)
            m = be(buf, 8, 2)
            if m in (0x3EBE, 0x3DF1, 0x3DFF):
                self.crc(buf, "da3", f"dirleaf {inode.ino}/{lb}")
            if m in (0xFEBE, 0x3EBE):
                d["form"] = "node"
                d["node_levels"] = max(d["node_levels"], be(buf, 58 if m == 0x3EBE else 14, 2))
                d["node_blocks"] = d.get("node_blocks", 0) + 1
                if lb == leaves[0]:
                    cnt = be(buf, 56 if m == 0x3EBE else 12, 2)
                    d["node_root_one"], d["node_root_full"] = cnt == 1, cnt == capacity
            elif m in (0xD2F1, 0x3DF1, 0xD2FF, 0x3DFF):
                if m in (0xD2FF, 0x3DFF):
                    d["form"] = "node"
                    d.setdefault("node_blocks", 0)   # a node directory may be one LEAFN block without a node above it
                else:
                    d["bests"] = be(buf, len(buf) - 4, 4)
                at, head = (56, 64) if m in (0x3DF1, 0x3DFF) else (12, 16)
                n, stale = be(buf, at, 2), be(buf, at + 2, 2)
                d["stale"] += stale
                d["leaf_entries"] = d.get("leaf_entries", 0) + n
                mine = [be(buf, head + 8 * i, 4) for i in range(n) if be(buf, head + 8 * i + 4, 4)]
                runs.append(set(mine))
                hashes += mine
            else:
                raise Bad(f"directory {inode.ino}: leaf block {lb} has magic {m:#x}")
        d["hash_dups"] = len(hashes) - len(set(hashes))
        d["dup_run_split"] = sum(len(x) for x in runs) > len(set().union(*runs)) if runs else False
        d["free_hole"] = bool(frees) and frees[-1] != free_at + (len(frees) - 1) * per
        for fb in frees:
            buf = self.fork_block(fk, fb, per)
            at, head = (48, 64) if be(buf, 0, 4) == 0x58444633 else (4, 16)
            d["free_first_db"] = max(d.get("free_first_db", 0), be(buf, at, 4))
            d["free_full"] = d.get("free_full") or be(buf, at + 4, 4) == (len(buf) - head) // 2
            if be(buf, 0, 4) == 0x58444633:
                self.crc(buf, "dir3", f"dirfree {inode.ino}/{fb}")
            elif be(buf, 0, 4) != 0x58443246:
                raise Bad(f"directory {inode.ino}: free block {fb} has magic {be(buf, 0, 4):#x}")
        return d

    def dir_short(self, inode, raw, d):
        d["form"] = "short"
        count, i8 = raw[0], raw[1]
        w = 8 if i8 else 4
        d.update(i8count=i8, ino_width=w, parent=be(raw, 2, w) & INO56, holes=False, ino_top_byte=be(raw, 2, w) > INO56)
        pos, nextoff = 2 + w, (64 if self.v5 else 16)
        # `.` and `..` take the first offsets of the block form (xfs_dir2_data_entsize)
        nextoff += self.entsize(1) + self.entsize(2)
        for _ in range(count):
            n, off = raw[pos], be(raw, pos + 1, 2)
            name = bytes(raw[pos + 3:pos + 3 + n])
            pos += 3 + n
            ft = None
            if self.ftype:
                ft = raw[pos]
                pos += 1
            if pos + w > len(raw):
                raise Bad(f"directory {inode.ino}: short form runs past its fork")
            d["entries"].append((name, be(raw, pos, w) & INO56, ft, off))
            d["ino_top_byte"] |= be(raw, pos, w) > INO56
            pos += w
            if off != nextoff:
                d["holes"] = True
            nextoff = off + self.entsize(n)
        d["bytes"] = pos
        return d

    def entsize(self, n):
        return (8 + 1 + n + (1 if self.ftype else 0) + 2 + 7) & ~7

    def dir_data(self, inode, buf, pos, end, base, d):
        regions = 0
        while pos < end:
            if be(buf, pos, 2) == 0xFFFF:
                n = be(buf, pos + 2, 2)
                d["unused"] += 1
                regions += 1
                d["unused_max"] = max(d.get("unused_max", 0), regions)
            else:
                ln = buf[pos + 8]
                n = self.entsize(ln)
                name = bytes(buf[pos + 9:pos + 9 + ln])
                ft = buf[pos + 9 + ln] if self.ftype else None
                ino = be(buf, pos, 8)
                if name == b"..":
                    d["parent"] = ino
                if name not in (b".", b".."):
                    d["entries"].append((name, ino, ft, base + pos))
            if n < 8 or n % 8 or pos + n > end:
                raise Bad(f"directory {inode.ino}: entry of {n} bytes at {base + pos}")
            pos += n

    # ---- extended attributes
    def attributes(self, inode):
        """None without an attribute fork, else {"form", "entries": [{name, ns, length, value, local, incomplete, remote...}]}."""
        fk = inode.fork(attr=True)
        if fk is None:
            return None
        a = {"form": "?", "entries": [], "fork": fk}
        if fk.format == "local":
            raw, a["form"] = fk.raw, "short"
            if len(raw) < 4:
                raise Bad(f"inode {inode.ino}: attribute fork of {len(raw)} bytes")
            a["totsize"], pos = be(raw, 0, 2), 4
            for _ in range(raw[2]):
                n, v, fl = raw[pos], raw[pos + 1], raw[pos + 2]
                if pos + 3 + n + v > len(raw):
                    raise Bad(f"inode {inode.ino}: short attributes run past the fork")
                a["entries"].append(self.attr(raw[pos + 3:pos + 3 + n], fl, v, raw[pos + 3 + n:pos + 3 + n + v], True))
                pos += 3 + n + v
            return a
        if not fk.extents:
            a["form"] = "empty"
            return a
        a.update(form="leaf", levels=0, leaves=0, nodes=0, holes=False, hash_dups=0, blocks=sum(e[2] for e in fk.extents))
        hashes, todo, seen = [], [0], set()
        while todo:
            bno = todo.pop(0)
            if bno in seen:
                raise Bad(f"inode {inode.ino}: attribute block {bno} is reached twice")
            seen.add(bno)
            buf = self.fork_block(fk, bno, 1)
            if buf is None:
                raise Bad(f"inode {inode.ino}: attribute block {bno} is a hole")
            m = be(buf, 8, 2)
            if m in (0x3EBE, 0x3BEE):
                self.crc(buf, "da3", f"attr {inode.ino}/{bno}")
            if m in (0xFEBE, 0x3EBE):
                a["form"] = "node"
                at, head = (56, 64) if m == 0x3EBE else (12, 16)
                cnt = be(buf, at, 2)
                a["one_child"] = a.get("one_child") or cnt == 1
                a["node_full"] = a.get("node_full") or cnt == (self.bs - head) // 8
                a["levels"], a["nodes"] = max(a["levels"], be(buf, at + 2, 2)), a["nodes"] + 1
                todo += [be(buf, head + 8 * i + 4, 4) for i in range(cnt)]
            elif m in (0xFBEE, 0x3BEE):
                at, head = (56, 80) if m == 0x3BEE else (12, 32)
                a["leaves"] += 1
                a["holes"] = a["holes"] or bool(buf[at + 6])
                n, first = be(buf, at, 2), be(buf, at + 4, 2) or self.bs
                a["leaf_full"] = a.get("leaf_full") or head + 8 * n == first
                a["many_regions"] = a.get("many_regions") or self.attr_regions(buf, head, n, first) > 3
                here = {be(buf, head + 8 * i, 4) for i in range(n)}
                a["dup_run_split"] = a.get("dup_run_split") or bool(here & set(hashes))
                for i in range(n):
                    e = head + 8 * i
                    hashes.append(be(buf, e, 4))
                    self.attr_leaf_entry(inode, fk, buf, be(buf, e + 4, 2), buf[e + 6], a)
            else:
                raise Bad(f"inode {inode.ino}: attribute block {bno} has magic {m:#x}")
        a["hash_dups"] = len(hashes) - len(set(hashes))
        return a

    def attr_regions(self, buf, head, n, first):
        """Free regions of an attribute leaf: between the entries and the names, and the gaps among the names."""
        used = []
        for i in range(n):
            at, fl = be(buf, head + 8 * i + 4, 2), buf[head + 8 * i + 6]
            size = 3 + buf[at + 2] + be(buf, at, 2) if fl & 1 else 9 + buf[at + 8]
            used.append((at, (at + size + 3) & ~3))
        gaps, pos = int(head + 8 * n < first), first
        for a, b in sorted(used):
            gaps += a > pos
            pos = max(pos, b)
        return gaps + (pos < self.bs)

    def attr(self, name, fl, length, value, local, **more):
        ns = "root" if fl & 2 else "secure" if fl & 4 else "parent" if fl & 8 else "user"
        return dict(name=bytes(name), ns=ns, flags=fl, length=length, value=None if value is None else bytes(value), local=local,
                    incomplete=bool(fl & 0x80), **more)

    def attr_leaf_entry(self, inode, fk, buf, at, fl, a):
        if fl & 1:
            v, n = be(buf, at, 2), buf[at + 2]
            a["entries"].append(self.attr(buf[at + 3:at + 3 + n], fl, v, buf[at + 3 + n:at + 3 + n + v], True))
            return
        blk, v, n = be(buf, at, 4), be(buf, at + 4, 4), buf[at + 8]
        value, name = None, buf[at + 9:at + 9 + n]
        head = 56 if self.v5 else 0
        blocks = -(-v // (self.bs - head))
        if v and blk and not fl & 0x80:
            value = b""
            for i in range(blocks):
                b = self.fork_block(fk, blk + i, 1)
                if b is None:
                    raise Bad(f"inode {inode.ino}: remote attribute value block {blk + i} is a hole")
                if self.v5:
                    self.crc(b, "rmt", f"attrrmt {inode.ino}/{blk + i}")
                    a["rmt_lsn"] = a.get("rmt_lsn") or be(b, 48, 8) != NULL64
                value += b[head:]
            value = value[:v]
            pieces = sum(1 for o, _, c, _ in fk.extents if o < blk + blocks and o + c > blk)
        else:
            pieces = 0
        a["entries"].append(self.attr(name, fl, v, value, False, blocks=blocks, pieces=pieces))

    # ---- symlinks
    def symlink(self, inode):
        """(target bytes, form, blocks, pieces)."""
        fk, size = inode.fork(), inode.f["size"]
        if fk.format == "local":
            return bytes(fk.raw[:size]), "local", 0, 0
        out, blocks = b"", 0
        for _, start, cnt, _ in fk.extents:
            n = cnt * self.bs
            buf = self.read_fs(start, n)
            if self.v5:   # one buffer per extent, one header
                self.crc(buf, "symlink", f"symlink {inode.ino}/{start}")
                out += buf[56:56 + be(buf, 8, 4)]
            else:
                out += buf
            blocks += cnt
        return bytes(out[:size]), "remote", blocks, len(fk.extents)

    # ---- quota
    def dquots(self, ino):
        """[(id, fields)] of a quota inode's dquots that are in use (any limit, count, or an initialised record)."""
        fk = self.inode(ino).fork()
        per = self.bs // 136
        out, blocks = [], 0
        for off, start, cnt, _ in fk.extents:
            for i in range(cnt):
                buf = self.read_fs(start + i, self.bs)
                blocks += 1
                for k in range(per):
                    b = buf[k * 136:(k + 1) * 136]
                    if be(b, 0, 2) != 0x4451:
                        self.err(f"quota inode {ino}: dquot {(off + i) * per + k} has magic {be(b, 0, 2):#x}")
                        continue
                    self.crc(b, "dquot", f"dquot {ino}/{(off + i) * per + k}")
                    d = fields(DQUOT, b)
                    if any(d[x] for x in ("bcount", "icount", "rtbcount", "blk_hardlimit", "blk_softlimit", "ino_hardlimit",
                                          "ino_softlimit", "rtb_hardlimit", "rtb_softlimit", "itimer", "btimer")):
                        out.append((d["id"], d))
        return out, blocks


# ---- the log ------------------------------------------------------------------------------------------------------------------------

ITEMS = {0x1236: "efi", 0x1237: "efd", 0x1238: "iunlink", 0x123B: "inode", 0x123C: "buf", 0x123D: "dquot", 0x123E: "quotaoff",
         0x123F: "icreate", 0x1240: "rui", 0x1241: "rud", 0x1242: "cui", 0x1243: "cud", 0x1244: "bui", 0x1245: "bud",
         0x1246: "attri", 0x1247: "attrd", 0x1248: "xmi", 0x1249: "xmd", 0x124A: "efi_rt", 0x124B: "efd_rt", 0x124C: "rui_rt",
         0x124D: "rud_rt", 0x124E: "cui_rt", 0x124F: "cud_rt"}
INTENTS = {"efi": "efd", "rui": "rud", "cui": "cud", "bui": "bud", "attri": "attrd", "xmi": "xmd", "efi_rt": "efd_rt",
           "rui_rt": "rud_rt", "cui_rt": "cud_rt"}
BLFT = ["unknown", "udquot", "pdquot", "gdquot", "btree", "agf", "agfl", "agi", "dino", "symlink", "dir_block", "dir_data",
        "dir_free", "dir_leaf1", "dir_leafn", "da_node", "attr_leaf", "attr_rmt", "sb", "rtbitmap", "rtsummary"]
BLF = [(1, "inode_buf"), (2, "cancel"), (4, "udquot_buf"), (8, "pdquot_buf"), (16, "gdquot_buf")]
ILOG = [(1, "core"), (2, "ddata"), (4, "dext"), (8, "dbroot"), (0x10, "dev"), (0x20, "uuid"), (0x40, "adata"), (0x80, "aext"),
        (0x100, "abroot"), (0x200, "downer"), (0x400, "aowner"), (0x4000, "timestamp"), (0x8000, "iversion")]
OPFLAGS = [(1, "start"), (2, "commit"), (4, "continue"), (8, "was_cont"), (0x10, "end"), (0x20, "unmount")]


def next_cycle(cycle):
    """The log's cycle number after `cycle`, as xlog_state_switch_iclogs counts it: 32 bits, so 0xFFFFFFFF wraps to 0, and never
    XLOG_HEADER_MAGIC_NUM (0xFEEDBABE), which it skips."""
    cycle = (cycle + 1) & NULL32
    return cycle + 1 if cycle == 0xFEEDBABE else cycle


class Log:
    """The log as it lies: its records, head, tail, and the transactions between them.

    The head is found by the blocks' cycle numbers as xlog_find_head does it (the last block of the current cycle), then moved back
    before records that are incomplete or fail their CRC (xlog_verify_head); the tail is the last good record's h_tail_lsn. The
    transactions are put together from the records tail to head as xlog_recover_process_data does, without replaying them."""

    def __init__(self, vol):
        self.vol, s = vol, vol.sb
        self.external = s["logstart"] == 0
        self.blocks = s["logblocks"] * (vol.bs // BB)   # in 512-byte units
        if self.external and not vol.logdisk:
            raise Bad("the external log device is not among the disks")
        if self.external:
            self.disk, self.base = vol.logdisk, 0
        else:
            self.disk, self.base = vol.disk, vol.fsb(s["logstart"])
        self.buf = self.disk.read(self.base, self.blocks * BB)
        self.v2 = bool(s["versionnum"] & 0x400)
        self.transactions, self.problems, self.torn = [], [], []
        self.scan()

    def rec(self, bno):
        """The record whose header is at block bno (fields plus derived), or None."""
        b = self.buf[bno * BB:bno * BB + BB]
        if be(b, 0, 4) != 0xFEEDBABE:
            return None
        r = fields(LOGREC, b, skip=("cycle_data", "reserved"))
        r["bno"] = bno
        r["reserved_nonzero"] = any(b[LOGREC["reserved"][0]:])
        size = r["size"] if self.v2 and r["version"] & 2 and r["size"] else 32768
        r["hblks"] = max(1, -(-size // 32768)) if self.v2 else 1
        r["dblks"] = -(-r["len"] // BB)
        return r

    def span(self, bno, n):
        """n blocks from bno, over the physical end."""
        bno %= self.blocks
        first = min(n, self.blocks - bno)
        out = self.buf[bno * BB:(bno + first) * BB]
        return out + self.buf[:(n - first) * BB] if n > first else out

    def record_crc(self, r):
        """(stored, kind): kind `zero`, `ok`, `other` (the header size of the other word size), or `bad`."""
        if r["crc"] == 0:
            return "zero"
        head = bytearray(self.span(r["bno"], r["hblks"]))
        ext = b""
        need = -(-r["len"] // 32768) - 1 if self.v2 else 0
        for i in range(max(0, need)):
            ext += head[BB * (i + 1):BB * (i + 1) + 260]   # XLOG_REC_EXT_SIZE: without the reserved bytes
        head[32:36] = bytes(4)
        data = self.span(r["bno"] + r["hblks"], r["dblks"])[:r["len"]]
        for size, kind in ((328, "ok"), (324, "other")):
            c = crc32c(bytes(data), crc32c(bytes(ext), crc32c(bytes(head[:size])))) ^ NULL32
            if c == r["crc"]:
                return kind
        return "bad"

    def scan(self):
        n, buf = self.blocks, self.buf
        cyc = []
        for i in range(n):
            w = be(buf, i * BB, 4)
            cyc.append(be(buf, i * BB + 4, 4) if w == 0xFEEDBABE else w)
        self.cycles = cyc
        self.records = [r for r in (self.rec(i) for i in range(n) if buf[i * BB:i * BB + 4] == b"\xfe\xed\xba\xbe") if r]
        self.zeroed = not any(cyc)
        # block 0 of cycle 0: Linux takes the whole log for zeroed, whatever lies behind it (xlog_find_zeroed, xfs_log_recover.c:1411-1414),
        # also the records after a cycle 0xFFFFFFFF that wrapped to 0 (xlog_state_switch_iclogs skips only XLOG_HEADER_MAGIC_NUM)
        self.first_zero = not self.zeroed and cyc[0] == 0
        self.state, self.head, self.tail, self.last = "zeroed", 0, 0, None
        self.active = []
        if self.zeroed or self.first_zero:
            return
        first, last = cyc[0], cyc[-1]
        if last == 0:   # partly written: the head is the first block of cycle 0
            head = next(i for i in range(n) if cyc[i] == 0)
        elif first == last:   # one cycle over the whole ring, except blocks of an unwritten record
            head = next((i for i in range(n) if cyc[i] != first), n)
        else:
            head = next(i for i in range(n) if cyc[i] != first)
        self.cycle_head, self.same_cycle = head % n, first == last
        self.hole = first == last and head != n or (last not in (0, first) and any(c == first for c in cyc[head:]))
        # x + 1 | x | x - 1 | x with the older blocks among the last 4096 less the head's: the head is before them (xlog_find_head)
        # or, where the first block has the last one's cycle, x | ... | x - 1 | x
        scan = max(0, n - 4096) if first == last else max(head, n - 4096 + head) if head < 4096 else n
        gap = next((i for i in range(scan, n) if cyc[i] == last - 1), None) if last else None
        # the records in the order they were written, the newest last
        order = sorted((r for r in self.records if r["cycle"]), key=lambda r: ((r["lsn"] >> 32), r["bno"]))
        order = [r for r in order if self.written(r)]
        if last == 0:   # Linux looks no further than the first block never written (xlog_find_zeroed), records behind it or not
            order = [r for r in order if r["bno"] < head]
        if gap is not None:
            self.hole = True
            order = [r for r in order if r["cycle"] == last and r["bno"] < gap]
        while order:
            r = order[-1]
            r["crc_kind"] = self.record_crc(r)
            whole = all(self.cycles[(r["bno"] + k) % n] == (r["cycle"] if r["bno"] + k < n else next_cycle(r["cycle"]))
                        for k in range(r["hblks"] + r["dblks"]))
            if whole and r["crc_kind"] in ("ok", "other", "zero"):
                break
            if whole and not self.torn and r["num_logops"] == 1:   # the unmount record at the head: Linux looks at no checksum of a clean log (xlog_find_tail)
                said, ops = len(self.problems), self.ops(r)[0]
                del self.problems[said:]
                if ops and ops[0]["flags"] & 0x20:
                    break
            said = len(self.problems)   # what is wrong inside a torn record is no problem of the log
            commit = any(o["flags"] & 2 for o in self.ops(r)[0])
            del self.problems[said:]
            self.torn.append(dict(bno=r["bno"], crc=r["crc_kind"], whole=whole, commit=commit))
            order.pop()
        if not order:
            self.state = "no-record"
            return
        self.last = r = order[-1]
        self.head = (r["bno"] + r["hblks"] + r["dblks"]) % n
        self.head_cycle = next_cycle(r["cycle"]) if r["bno"] + r["hblks"] + r["dblks"] >= n else r["cycle"]
        tail_lsn = r["tail_lsn"]
        self.tail_cycle, self.tail = tail_lsn >> 32, tail_lsn & NULL32
        self.active = [x for x in order if x["lsn"] >= tail_lsn]
        for x in self.active:
            if "crc_kind" not in x:
                x["crc_kind"] = self.record_crc(x)
        ops, _ = self.ops(r)
        self.clean = len(ops) >= 1 and r["num_logops"] == 1 and bool(ops[0]["flags"] & 0x20)
        if self.clean:   # head and tail are the block after the unmount record
            self.tail, self.tail_cycle, self.state = self.head, self.head_cycle, "clean"
            return
        self.state = "dirty"
        self.replay()

    def written(self, r):
        """A record is of the ring's present content when its header's cycle word and its LSN agree with its place."""
        return r["lsn"] >> 32 == r["cycle"] and r["lsn"] & NULL32 == r["bno"]

    def ops(self, r):
        """([op], data) of a record: the data with each block's first word restored from h_cycle_data (xlog_unpack_data)."""
        head = self.span(r["bno"], r["hblks"])
        data = bytearray(self.span(r["bno"] + r["hblks"], r["dblks"])[:r["len"]])
        for i in range(-(-len(data) // BB)):
            h, k = divmod(i, 64)
            if h and h >= r["hblks"]:
                break   # h_len above what the header blocks cover (an old mkfs unmount record)
            at = 44 + 4 * k if h == 0 else BB * h + 4 + 4 * k
            data[i * BB:i * BB + 4] = head[at:at + 4]
        out, pos, missing = [], 0, False
        for _ in range(r["num_logops"]):
            if pos + 12 > len(data) or not any(data[pos:pos + 12]):   # no header there: h_num_logops counts too many
                missing = True
                self.problems.append(f"record at {r['bno']}: {r['num_logops']} ops do not fit")
                break
            o = fields(OPHDR, data, pos)
            o["data"] = bytes(data[pos + 12:pos + 12 + o["len"]])
            if len(o["data"]) != o["len"]:
                missing = True
                self.problems.append(f"record at {r['bno']}: an op of {o['len']} bytes runs past the record")
                break
            o["bno"] = r["bno"]
            out.append(o)
            pos += 12 + o["len"]
            if o["flags"] & 0x20 and not o["len"] and data[pos:pos + 2] in (b"\x6e\x55", b"\x55\x6e"):
                o["data"], pos = bytes(data[pos:pos + 8]), pos + 8   # the driver's xlog_write_unmount_record leaves oh_len 0
        # what follows the counted operations: an iclog's padding may hold old bytes, so only a header of a transaction of this
        # record counts as one more operation (or, where none is counted, any well-formed header)
        spare = fields(OPHDR, data, pos) if pos + 12 <= len(data) else None
        more = spare and spare["clientid"] in (0x69, 0xAA) and spare["tid"] and pos + 12 + spare["len"] <= len(data) and \
            (not out or spare["tid"] in {o["tid"] for o in out})
        r["ops_mismatch"] = missing or bool(more)
        return out, data

    def replay(self):
        """The transactions from tail to head: committed ones in order with their items; the rest in `uncommitted`."""
        open_, self.op_count, self.op_flags, self.op_facts = {}, 0, {}, set()
        for r in self.active:
            ops, _ = self.ops(r)
            tids = {o["tid"] for o in ops}
            r["tids"] = len(tids)
            for o in ops:
                self.op_count += 1
                fl = bit_names(o["flags"], OPFLAGS)
                for n in fl:
                    self.op_flags[n] = self.op_flags.get(n, 0) + 1
                if o["res2"]:
                    self.op_facts.add("res2")
                if o["flags"] & 0x12 == 0x12:
                    self.op_facts.add("commit_end")
                if o["flags"] & 0xC == 0xC:
                    self.op_facts.add("middle_piece")
                if not o["len"]:
                    self.op_facts.add("empty")
                if o["clientid"] not in (0x69, 0xAA):
                    self.op_facts.add("clientid")
                key = o["tid"]
                if o["flags"] & 1:
                    open_[key] = {"tid": key, "regions": [], "records": {r["bno"]}, "record_order": [r["bno"]], "split": 0,
                                  "lsn": r["lsn"]}
                    if not o["len"]:
                        continue
                t = open_.get(key)
                if t is None:
                    if not o["flags"] & 0x20:
                        self.op_facts.add("orphan")
                    continue
                if r["bno"] not in t["records"]:
                    t["records"].add(r["bno"])
                    t["record_order"].append(r["bno"])
                if o["flags"] & 0x22:
                    if o["flags"] & 2:   # t["lsn"] stays the start record's, which replay compares with the disk (trans->r_lsn)
                        t["commit_record"] = r["bno"]
                        self.transactions.append(t)
                    else:
                        self.op_facts.add("unmount_inside")
                    del open_[key]
                    continue
                if o["flags"] & 8 and t["regions"]:
                    t["regions"][-1] = t["regions"][-1] + o["data"]
                    t["split"] += 1
                    t["split_regions"] = t.get("split_regions", set()) | {len(t["regions"]) - 1}
                elif o["data"]:
                    t["regions"].append(o["data"])
                    if len(t["regions"]) == 1 and len(o["data"]) < 16:
                        self.op_facts.add("header_split")
        self.uncommitted = list(open_.values())
        for t in self.transactions + self.uncommitted:
            self.parse_items(t)

    def parse_items(self, t):
        """th_* and the items [{type, regions, split, ...}] of a transaction from its regions (host order: little-endian)."""
        t["items"] = []
        if not t["regions"]:
            return
        head = t["regions"][0]
        if len(head) >= 16:
            t["magic"], t["type"], t["th_tid"], t["num_items"] = struct.unpack_from("<IIiI", head)
        i, reg = 1, t["regions"]
        while i < len(reg):
            typ, size = struct.unpack_from("<HH", reg[i]) if len(reg[i]) >= 4 else (0, 0)
            if typ not in ITEMS or not size:
                self.problems.append(f"transaction {t['tid']:#x}: region {i} starts with {typ:#x} size {size}")
                break
            it = {"type": ITEMS[typ], "regions": reg[i:i + size], "count": size,
                  "split": any(k in t.get("split_regions", ()) for k in range(i, i + size))}
            self.item(it)
            t["items"].append(it)
            i += size

    @staticmethod
    def item(it):
        b, k = it["regions"][0], it["type"]
        try:
            if k == "buf":
                _, _, fl, ln, blk, ms = struct.unpack_from("<HHHHqI", b)
                words = struct.unpack_from(f"<{min(ms, 17)}I", b, 20) if len(b) >= 20 + 4 * min(ms, 17) else ()
                bits = [w * 32 + n for w, v in enumerate(words) for n in range(32) if v >> n & 1]
                runs = sum(1 for x in bits if x - 1 not in set(bits))
                it.update(flags=bit_names(fl & 0x7FF, BLF), blft=BLFT[fl >> 11] if fl >> 11 < len(BLFT) else f"type_{fl >> 11}",
                          len=ln, blkno=blk, map_size=ms, chunks=len(bits), runs=runs, bits=bits)
            elif k == "inode":
                if len(b) == 52:
                    _, sz, f, a, d = struct.unpack_from("<HHIHH", b)
                    ino, _, _, blk, ln, bo = struct.unpack_from("<QQQqii", b, 12)
                    it["layout32"] = True
                    dev = struct.unpack_from("<I", b, 20)[0]
                else:
                    _, sz, f, a, d, _, ino = struct.unpack_from("<HHIHHIQ", b)
                    dev = struct.unpack_from("<I", b, 24)[0]
                    blk, ln, bo = struct.unpack_from("<qii", b, 40)
                it.update(fields=bit_names(f, ILOG), ino=ino, blkno=blk, len=ln, boffset=bo, asize=a, dsize=d, rdev=dev, nregs=sz)
                if len(it["regions"]) > 1:
                    it["core"] = log_dinode(it["regions"][1])
            elif k in ("efi", "efd", "efi_rt", "efd_rt"):
                n, id_ = struct.unpack_from("<IQ", b, 4)
                it.update(n=n, id=id_, layout32=bool(n) and len(b) == 16 + 12 * n)
            elif k in ("rui", "cui", "bui", "rui_rt", "cui_rt"):
                n, id_ = struct.unpack_from("<IQ", b, 4)
                it.update(n=n, id=id_)
                if k.startswith("cui"):
                    it["flags"] = [struct.unpack_from("<I", b, 16 + 16 * i + 12)[0] for i in range(n)]
                else:
                    it["flags"] = [struct.unpack_from("<I", b, 16 + 32 * i + 28)[0] for i in range(n)]
                    it["owners"] = [struct.unpack_from("<Q", b, 16 + 32 * i)[0] for i in range(n)]
            elif k in ("rud", "cud", "bud", "rud_rt", "cud_rt", "attrd", "xmd"):
                it["id"] = struct.unpack_from("<Q", b, 8)[0]
            elif k == "attri":
                _, _, _, id_, ino, op, nl, vl, flt = struct.unpack_from("<HHIQQIIII", b)
                it.update(id=id_, ino=ino, op=op & 0xFF, name_len=nl, value_len=vl, filter=flt)
            elif k == "xmi":
                it["id"] = struct.unpack_from("<Q", b, 8)[0]
                it["ino1"], it["ino2"] = struct.unpack_from("<QQ", b, 16)
                it["flags"] = struct.unpack_from("<Q", b, 64)[0]
            elif k == "dquot":
                _, _, id_, blk, ln, bo = struct.unpack_from("<HHIqiI", b)
                it.update(id=id_, blkno=blk, boffset=bo)
                if len(it["regions"]) > 1:
                    it["dq"] = it["regions"][1][3]
            elif k == "quotaoff":
                it["flags"] = struct.unpack_from("<I", b, 4)[0]
            elif k == "icreate":
                it["agbno"], it["icount"], it["isize"], it["length"], it["gen"] = struct.unpack_from(">IIIII", b, 8)
        except struct.error:
            it["short"] = True


def log_dinode(b):
    """What the tally needs of a logged inode core (struct xfs_log_dinode, host order)."""
    if len(b) < 96:
        return None
    g = lambda off, n: int.from_bytes(b[off:off + n], "little")  # noqa: E731
    d = {"magic": g(0, 2), "mode": g(2, 2), "version": b[4], "format": b[5], "metatype": g(6, 2), "flushiter": g(30, 2),
         "size": g(56, 8), "flags": g(90, 2), "gen": g(92, 4), "dmevmask": g(84, 4), "dmstate": g(88, 2)}
    if d["version"] >= 3 and len(b) >= 176:
        d.update(lsn=g(112, 8), flags2=g(120, 8), cowextsize=g(128, 4), ino=g(152, 8), uuid=uuid_text(b[160:176]))
    return d
