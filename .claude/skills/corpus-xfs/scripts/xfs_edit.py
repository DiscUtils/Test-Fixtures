#!/usr/bin/env python3
"""The field editor of XFS images: changes named fields of a structure found by reference (catalog/xfs/rules.md section 5), and
recomputes the structure's checksum or leaves it stale, as told. A design's host step `$EDIT COMMAND ...` runs it on the image.

Usage:
    xfs_edit.py [--log FILE] [--rt FILE] show WHERE IMAGE
    xfs_edit.py [--log FILE] [--rt FILE] set WHERE --crc recompute|stale EDIT... IMAGE
    xfs_edit.py [--log FILE] log-zero IMAGE                 every block of the log zero
    xfs_edit.py [--log FILE] log-append RECORDS IMAGE  records after the head of a clean log (below)

WHERE (AG: a number, or `*` for all; INO: an inode number, or a path inside the volume that starts with `/`):
    sb:AG agf:AG agi:AG agfl:AG    a header sector of an AG
    inode:INO                      an inode: its core fields; `df+N` and `af+N` are offsets into its data and attribute fork
    extent:INO:N  aextent:INO:N    record N of the data or attribute fork: startoff, startblock, blockcount, unwritten
    bmbt:INO:LEVEL:N  abmbt:...    block N of a level (0: the leaves) of the fork's B-tree
    tree:TREE:AG:LEVEL:N           block N of a level of bnobt cntbt inobt finobt rmapbt refcountbt
    rec:TREE:AG:N                  record N of the tree, over all leaves
    rec:rmapbt:AG:/PATH            the only record of that file in the reverse map
    dir:INO:BLOCK                  the directory block at file block BLOCK (data 0.., leaf and node 32 GiB.., free 64 GiB..)
    dirent:PATH                    the entry of PATH in its directory
    attrblk:INO:BLOCK              the attribute fork block at file block BLOCK (leaf, node or remote value)
    attr:INO:NAME                  the entry of an attribute, NAME as `user.x`, `trusted.x`, `security.x`
    symlink:INO:N                  the block(s) of extent N of a remote symlink
    dquot:user|group|project:ID    a dquot
    rtsb  rtbitmap:G:N rtsummary:G:N   the realtime superblock; block N of group G's file (without groups: G 0)
    logrec:N                       record header N of the log, in the order of its blocks
    logrec:tail                    the header, with its extended headers, of the first record that a mount would replay
    logrec:last                    that of the last record before the head: the unmount record of a clean log
    logdata:N                      the data of that record as recovery sees it (cycle words put back), offsets from its first op
    raw:OFFSET:LENGTH  lograw:OFFSET:LENGTH   bytes of the image, of the log; no checksum

EDIT: `FIELD=VALUE`, `unlinked[N]=VALUE`, or `+OFFSET:SIZE=VALUE` for bytes at an offset of the structure (`df+0:4`, `af+0:4` in an
inode). VALUE: an expression of integers, the structure's own fields, `sb_*` fields, `ino("/path")` and `start("/path", N)` (startblock
of extent N); `hex:...`; `text:...`; `fill:BYTE:LENGTH`; a UUID for a UUID field. Integers are stored big-endian, the checksum fields
little-endian. `--crc` must be given for a structure that has a checksum; `crc=VALUE` with `--crc stale` writes one.

RECORDS, the JSON text itself or a file with it: [{"ops": [{"tid": N, "flags": F, "clientid": 105, "data": REGION}, ...], ...header fields to override}, ...] or, for one
transaction in one record, [{"tid": N, "items": [[REGION, ...], ...]}]: the start op, the transaction header (type 40, th_num_items
the number of items), every region of every item, the commit op. REGION: {"hex": "..."} or {"le": "HHIQ", "v": [VALUE, ...]}
(Python struct codes, little-endian as the driver logs them; `"be"` for the ICREATE item) or {"zero": LENGTH}, any of them with `"times": N`, or {"join": [REGION, ...]} for one after the other (a
long intent: its head, then its extents). The tail is the first record appended. "crc": "bad" stores a wrong record checksum, "crc": 0 none.

Prints each field changed as `WHERE FIELD: old -> new`. Exit 1 when nothing was changed or the place was not found, 2 on bad usage.
"""
import ast
import json
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools" / "corpus" / "common"))
import memlimit  # noqa: E402,F401
import xfs_disk as xd  # noqa: E402


class Usage(Exception):
    pass


class Place:
    """A structure: the pieces [(disk path, offset, length)] of the buffer its checksum covers, and where in the buffer it starts."""

    def __init__(self, name, pieces, table=None, crc_at=None, base=0, names=None, after=None):
        self.name, self.pieces, self.table, self.crc_at, self.base = name, pieces, table or {}, crc_at, base
        self.names, self.after = names or {}, after
        self.buf = bytearray()
        for path, off, n in pieces:
            with open(path, "rb") as f:
                f.seek(off)
                b = f.read(n)
            if len(b) != n:
                raise xd.Bad(f"{name}: {n} bytes at {off} are not in {path}")
            self.buf += b
        self.old = bytes(self.buf)

    def write(self):
        pos = 0
        for path, off, n in self.pieces:
            if self.buf[pos:pos + n] != self.old[pos:pos + n]:
                with open(path, "r+b") as f:
                    f.seek(off)
                    f.write(self.buf[pos:pos + n])
            pos += n


# ---- finding ------------------------------------------------------------------------------------------------------------------------

def lookup(vol, path):
    """(inode number, the directory inode, the entry's name) of a path."""
    here, parent, name = vol.sb["rootino"], None, None
    for part in [x for x in path.split("/") if x]:
        parent, name = vol.inode(here), part.encode("utf-8", "surrogateescape")
        hit = [e for e in vol.directory(parent)["entries"] if e[0] == name]
        if not hit:
            raise xd.Bad(f"{path}: no entry {part!r}")
        here = hit[0][1]
    return here, parent, name


def ino_of(vol, word):
    return lookup(vol, word)[0] if word.startswith("/") else int(word, 0)


def fork_pieces(vol, fk, first, count, what):
    """The pieces of `count` file blocks from `first` of a fork."""
    out, want = [], first
    while want < first + count:
        for off, start, cnt, _ in fk.extents:
            if off <= want < off + cnt:
                n = min(off + cnt, first + count) - want
                out.append((vol.disk.path, vol.fsb(start) + (want - off) * vol.bs, n * vol.bs))
                want += n
                break
        else:
            raise xd.Bad(f"{what}: file block {want} is a hole")
    return out


def bmbt_blocks(vol, inode, fk):
    """{level: [fsblock]} in key order."""
    if fk.format != "btree":
        raise xd.Bad(f"inode {inode.ino}: the fork is {fk.format}, not btree")
    hdr = 72 if vol.v5 else 24
    raw, out = fk.raw, {}
    maxr, maxptr = (len(raw) - 4) // 16, (vol.bs - hdr) // 16

    def visit(fsb, level):
        out.setdefault(level, []).append(fsb)
        if level:
            b = vol.read_fs(fsb, vol.bs)
            for i in range(xd.be(b, 6, 2)):
                visit(xd.be(b, hdr + maxptr * 8 + i * 8, 8), level - 1)
    for i in range(xd.be(raw, 2, 2)):
        visit(xd.be(raw, 4 + maxr * 8 + i * 8, 8), xd.be(raw, 0, 2) - 1)
    return out


ROOTS = {"bnobt": ("agf", "bno_root", "bno_level"), "cntbt": ("agf", "cnt_root", "cnt_level"), "rmapbt": ("agf", "rmap_root", "rmap_level"),
         "refcountbt": ("agf", "refcount_root", "refcount_level"), "inobt": ("agi", "root", "level"),
         "finobt": ("agi", "free_root", "free_level")}
RECORDS = {"bnobt": "startblock:4 blockcount:4", "inobt": "startino:4 holemask:2 count:1 freecount:1 free:8",
           "rmapbt": "startblock:4 blockcount:4 owner:8s offset:8", "refcountbt": "startblock:4 blockcount:4 refcount:4"}
RECORDS["cntbt"], RECORDS["finobt"] = RECORDS["bnobt"], RECORDS["inobt"]


def tree_blocks(vol, tree, ag):
    """{level: [AG block]} in key order."""
    if tree not in ROOTS:
        raise Usage(f"no tree {tree!r}")
    if not vol.agfs:
        vol.read_ags()
    kind, root, level = ROOTS[tree]
    head = (vol.agfs if kind == "agf" else vol.agis)[ag]
    rec, key, _ = xd.TREES[tree]
    hdr, out = 56 if vol.v5 else 16, {}
    maxptr = (vol.bs - hdr) // (key + 4)

    def visit(bno, lev):
        out.setdefault(lev, []).append(bno)
        if lev:
            b = vol.disk.read(vol.ag_base(ag) + bno * vol.bs, vol.bs)
            for i in range(xd.be(b, 6, 2)):
                visit(xd.be(b, hdr + maxptr * key + i * 4, 4), lev - 1)
    if not head or not head[level]:
        raise xd.Bad(f"AG {ag} has no {tree}")
    visit(head[root], head[level] - 1)
    return out


def dirent(vol, path):
    ino, parent, name = lookup(vol, path)
    if parent is None:
        raise Usage("dirent: the root has no entry")
    where, fk = f"dirent:{path}", parent.fork()
    if fk.format == "local":
        raw, w = fk.raw, 8 if fk.raw[1] else 4
        pos = 2 + w
        for _ in range(raw[0]):
            n = raw[pos]
            if bytes(raw[pos + 3:pos + 3 + n]) == name:
                ft = 1 if vol.ftype else 0
                tab = {"namelen": (0, 1, "b"), "offset": (1, 2, "b"), "name": (3, n, "x"), "inumber": (3 + n + ft, w, "b")}
                if ft:
                    tab["ftype"] = (3 + n, 1, "b")
                return Place(where, [(vol.disk.path, vol.ino_offset(parent.ino), vol.isize)], tab,
                             xd.CRC_AT["inode"] if parent.v3 else None, parent.core + pos)
            pos += 3 + n + (1 if vol.ftype else 0) + w
    at = next(e[3] for e in vol.directory(parent)["entries"] if e[0] == name)
    per = 1 << vol.sb["dirblklog"]
    first, off = at // vol.dirblk * per, at % vol.dirblk
    n, size = len(name), vol.entsize(len(name))
    tab = {"inumber": (0, 8, "b"), "namelen": (8, 1, "b"), "name": (9, n, "x"), "tag": (size - 2, 2, "b")}
    if vol.ftype:
        tab["ftype"] = (9 + n, 1, "b")
    return Place(where, fork_pieces(vol, fk, first, per, where), tab, 4 if vol.v5 else None, off)


NS = {"user": 0, "trusted": 2, "security": 4}


def attr_entry(vol, inode, full, where):
    ns, _, rest = full.partition(".")
    if ns not in NS or not rest:
        raise Usage(f"attribute name {full!r}: user.x, trusted.x or security.x")
    name, fk = rest.encode(), inode.fork(attr=True)
    if fk is None:
        raise xd.Bad(f"{where}: no attribute fork")
    if fk.format == "local":
        raw, pos = fk.raw, 4
        for _ in range(raw[2]):
            n, v, fl = raw[pos:pos + 3]
            if bytes(raw[pos + 3:pos + 3 + n]) == name and fl & 0xE == NS[ns]:
                tab = {"namelen": (0, 1, "b"), "valuelen": (1, 1, "b"), "flags": (2, 1, "b"), "name": (3, n, "x"), "value": (3 + n, v, "x")}
                return Place(where, [(vol.disk.path, vol.ino_offset(inode.ino), vol.isize)], tab,
                             xd.CRC_AT["inode"] if inode.v3 else None, inode.core + inode.dsize + pos)
            pos += 3 + n + v
        raise xd.Bad(f"{where}: no such entry")
    todo = [0]
    while todo:
        bno = todo.pop(0)
        b = vol.fork_block(fk, bno, 1)
        m = xd.be(b, 8, 2)
        if m in (0xFEBE, 0x3EBE):
            at, head = (56, 64) if m == 0x3EBE else (12, 16)
            todo += [xd.be(b, head + 8 * i + 4, 4) for i in range(xd.be(b, at, 2))]
            continue
        at, head = (56, 80) if m == 0x3BEE else (12, 32)
        for i in range(xd.be(b, at, 2)):
            e = head + 8 * i
            idx, fl = xd.be(b, e + 4, 2), b[e + 6]
            n, start = (b[idx + 2], idx + 3) if fl & 1 else (b[idx + 8], idx + 9)
            if bytes(b[start:start + n]) != name or fl & 0xE != NS[ns]:
                continue
            tab = {"hashval": (e, 4, "b"), "nameidx": (e + 4, 2, "b"), "flags": (e + 6, 1, "b"), "name": (start, n, "x")}
            if fl & 1:
                v = xd.be(b, idx, 2)
                tab.update(valuelen=(idx, 2, "b"), namelen=(idx + 2, 1, "b"), value=(start + n, v, "x"))
            else:
                tab.update(valueblk=(idx, 4, "b"), valuelen=(idx + 4, 4, "b"), namelen=(idx + 8, 1, "b"))
            return Place(where, fork_pieces(vol, fk, bno, 1, where), tab, 12 if vol.v5 else None)
    raise xd.Bad(f"{where}: no such entry")


class LogData(Place):
    """A record's data with the cycle words put back; written with them taken out again, into the record's header blocks."""

    def __init__(self, name, log, r):
        n = r["hblks"] + r["dblks"]
        first = min(n, log.blocks - r["bno"])
        pieces = [(log.disk.path, log.base + r["bno"] * 512, first * 512)]
        if n > first:
            pieces.append((log.disk.path, log.base, (n - first) * 512))
        super().__init__(name, pieces)
        self.head = r["hblks"] * 512
        self.base = self.head
        for at, slot in self.slots():
            self.buf[at:at + 4] = self.buf[slot:slot + 4]
        self.edit_from = bytes(self.buf)

    def slots(self):
        for i in range((len(self.buf) - self.head) // 512):
            h, k = divmod(i, 64)
            yield self.head + i * 512, 44 + 4 * k if h == 0 else 512 * h + 4 + 4 * k

    def write(self):
        for (at, slot) in self.slots():
            self.buf[slot:slot + 4] = self.buf[at:at + 4]
            self.buf[at:at + 4] = self.old[at:at + 4]
        super().write()


def log_crc(place, log, r):
    """The record's checksum over the edited buffer: the header's first 328 bytes, the extended headers, the data."""
    b = bytearray(place.buf)
    head = r["hblks"] * 512
    if isinstance(place, LogData):   # as it will lie on the disk
        for at, slot in place.slots():
            b[slot:slot + 4] = b[at:at + 4]
            b[at:at + 4] = place.old[at:at + 4]
    b[32:36] = bytes(4)
    need = max(0, -(-r["len"] // 32768) - 1) if log.v2 else 0
    crc = xd.crc32c(bytes(b[:328]))
    for k in range(1, 1 + need):
        crc = xd.crc32c(bytes(b[512 * k:512 * k + 260]), crc)   # XLOG_REC_EXT_SIZE: without the reserved bytes
    return xd.crc32c(bytes(b[head:head + r["len"]]), crc) ^ 0xFFFFFFFF


def places(vol, where):
    """[Place] of a reference."""
    kind, *a = where.split(":")
    disk, sb = vol.disk.path, vol.sb
    if kind in ("sb", "agf", "agi", "agfl"):
        ags = range(sb["agcount"]) if a[0] == "*" else [int(a[0], 0)]
        if any(not 0 <= g < sb["agcount"] for g in ags):
            raise xd.Bad(f"{where}: the volume has {sb['agcount']} AGs")
        sector = {"sb": 0, "agf": 1, "agi": 2, "agfl": 3}[kind]
        table = dict(xd.TABLES[kind]) if vol.v5 or kind != "agfl" else {}
        crc = xd.CRC_AT[kind] if vol.v5 else None
        return [Place(f"{kind}:{g}", [(disk, vol.ag_base(g) + sector * vol.ss, vol.ss)], table, crc) for g in ags]
    if kind == "inode":
        i = vol.inode(ino_of(vol, ":".join(a)))
        return [Place(where, [(disk, vol.ino_offset(i.ino), vol.isize)], xd.INODE, xd.CRC_AT["inode"] if i.v3 else None,
                      names={"df": i.core, "af": i.core + i.dsize})]
    if kind in ("extent", "aextent", "bmbt", "abmbt"):
        tail = 1 if "extent" in kind else 2
        i = vol.inode(ino_of(vol, ":".join(a[:-tail])))
        attr = kind.startswith("a")
        fk = i.fork(attr=attr)
        if fk is None:
            raise xd.Bad(f"{where}: no attribute fork")
        if "bmbt" in kind:
            fsb = bmbt_blocks(vol, i, fk)[int(a[-2], 0)][int(a[-1], 0)]
            return [Place(where, [(disk, vol.fsb(fsb), vol.bs)], xd.LBLOCK, xd.CRC_AT["lblock"] if vol.v5 else None)]
        n, tab = int(a[-1], 0), {k: (0, 16, "e") for k in ("startoff", "startblock", "blockcount", "unwritten")}
        if fk.format == "extents" and n < len(fk.extents):
            return [Place(where, [(disk, vol.ino_offset(i.ino), vol.isize)], tab, xd.CRC_AT["inode"] if i.v3 else None,
                          i.core + (i.dsize if attr else 0) + n * 16)]
        if fk.format == "btree":
            for fsb in bmbt_blocks(vol, i, fk)[0]:
                got = xd.be(vol.read_fs(fsb, vol.bs), 6, 2)
                if n < got:
                    return [Place(where, [(disk, vol.fsb(fsb), vol.bs)], tab, xd.CRC_AT["lblock"] if vol.v5 else None,
                                  (72 if vol.v5 else 24) + n * 16)]
                n -= got
        raise xd.Bad(f"{where}: no such record (fork {fk.format}, {len(fk.extents)} records)")
    if kind in ("tree", "rec"):
        ag, blocks = int(a[1], 0), tree_blocks(vol, a[0], int(a[1], 0))
        crc, hdr = (xd.CRC_AT["sblock"], 56) if vol.v5 else (None, 16)
        piece = lambda bno: [(disk, vol.ag_base(ag) + bno * vol.bs, vol.bs)]  # noqa: E731
        if kind == "tree":
            return [Place(where, piece(blocks[int(a[2], 0)][int(a[3], 0)]), xd.SBLOCK, crc)]
        size = xd.TREES[a[0]][0]
        if a[2].startswith("/"):   # a reverse map record by the file it names
            want, at = ino_of(vol, a[2]), xd.table(RECORDS[a[0]])["owner"][0]
            owners = [xd.be(b, hdr + k * size + at, 8) for b in (vol.disk.read(vol.ag_base(ag) + bno * vol.bs, vol.bs) for bno in blocks[0])
                      for k in range(xd.be(b, 6, 2))]
            if owners.count(want) != 1:
                raise xd.Bad(f"{where}: {owners.count(want)} records of inode {want}")
            a[2] = str(owners.index(want))
        n = int(a[2], 0)
        for bno in blocks[0]:
            got = xd.be(vol.disk.read(vol.ag_base(ag) + bno * vol.bs, vol.bs), 6, 2)
            if n < got:
                return [Place(where, piece(bno), xd.table(RECORDS[a[0]]), crc, hdr + n * size)]
            n -= got
        raise xd.Bad(f"{where}: no such record")
    if kind in ("dir", "attrblk"):
        i, bno = vol.inode(ino_of(vol, ":".join(a[:-1]))), int(a[-1], 0)
        fk = i.fork(attr=kind == "attrblk")
        per = 1 << sb["dirblklog"] if kind == "dir" else 1
        p = Place(where, fork_pieces(vol, fk, bno, per, where))
        magic4, magic2 = xd.be(p.buf, 0, 4), xd.be(p.buf, 8, 2)
        if magic2 in (0x3EBE, 0x3DF1, 0x3DFF, 0x3BEE):
            p.table, p.crc_at = xd.DA3, xd.CRC_AT["da3"]
        elif magic4 in (0x58444233, 0x58444433, 0x58444633):
            p.table, p.crc_at = xd.DIR3, xd.CRC_AT["dir3"]
        elif magic4 == 0x5841524D:
            p.table, p.crc_at = xd.RMT, xd.CRC_AT["rmt"]
        elif vol.v5:
            raise xd.Bad(f"{where}: no known magic ({magic4:#x})")
        return [p]
    if kind == "dirent":
        return [dirent(vol, ":".join(a))]
    if kind == "attr":
        return [attr_entry(vol, vol.inode(ino_of(vol, a[0])), ":".join(a[1:]), where)]
    if kind == "symlink":
        i = vol.inode(ino_of(vol, ":".join(a[:-1])))
        _, start, cnt, _ = i.fork().extents[int(a[-1], 0)]
        return [Place(where, [(disk, vol.fsb(start), cnt * vol.bs)], xd.SYMLINK if vol.v5 else {}, xd.CRC_AT["symlink"] if vol.v5 else None)]
    if kind == "dquot":
        fk = vol.inode(quota_inode(vol, a[0])).fork()
        per, want = vol.bs // 136, int(a[1], 0)
        return [Place(where, [(p, o + want % per * 136, 136) for p, o, _ in fork_pieces(vol, fk, want // per, 1, where)], xd.DQUOT,
                      xd.CRC_AT["dquot"] if vol.v5 else None)]
    if kind in ("rtsb", "rtbitmap", "rtsummary"):
        if kind == "rtsb":
            if sb["features_incompat"] & 0x200:
                raise xd.Bad("a zoned volume has no realtime superblock")
            path, off = (vol.rtdisk.path, 0) if vol.rtdisk else (disk, sb["rtstart"] * vol.bs)
            if not vol.rtdisk and not sb["rtstart"]:
                raise xd.Bad("the realtime device is not among the disks (--rt)")
            return [Place(where, [(path, off, vol.bs)], xd.RTSB, xd.CRC_AT["rtsb"])]
        word = kind[2:]
        ino = lookup_meta(vol, ["rtgroups", f"{int(a[0], 0)}.{word}"]) if vol.metadir else sb["rbmino" if word == "bitmap" else "rsumino"]
        head = vol.metadir
        return [Place(where, fork_pieces(vol, vol.inode(ino).fork(), int(a[1], 0), 1, where), xd.RTBUF if head else {},
                      xd.CRC_AT["rtbuf"] if head else None)]
    if kind in ("logrec", "logdata"):
        log = xd.Log(vol)
        if a[0] == "tail":
            r = next((x for x in log.records if x["bno"] == log.tail and x in log.active), None)
            if r is None:
                raise xd.Bad(f"{where}: the log has no record at its tail (block {log.tail})")
        elif a[0] == "last":
            r = log.last
            if r is None:
                raise xd.Bad(f"{where}: the log has no record")
        else:
            r = log.records[int(a[0], 0)]
        if kind == "logdata":
            p = LogData(where, log, r)
        else:
            p = Place(where, LogData(where, log, r).pieces, xd.LOGREC)
        p.crc_at, p.after = 32, lambda: log_crc(p, log, dict(r, len=xd.be(p.buf, 12, 4)))
        return [p]
    if kind in ("raw", "lograw"):
        off, n = int(a[0], 0), int(a[1], 0)
        path = disk
        if kind == "lograw":
            log = xd.Log(vol)
            path, off = log.disk.path, log.base + off
        return [Place(where, [(path, off, n)])]
    raise Usage(f"no such reference: {where}")


def lookup_meta(vol, parts):
    here = vol.sb["metadirino"]
    for part in parts:
        hit = [e for e in vol.directory(vol.inode(here))["entries"] if e[0] == part.encode()]
        if not hit:
            raise xd.Bad(f"metadata directory: no entry {part!r}")
        here = hit[0][1]
    return here


def quota_inode(vol, kind):
    field = {"user": "uquotino", "group": "gquotino", "project": "pquotino"}[kind]
    ino = lookup_meta(vol, ["quota", kind]) if vol.metadir else vol.sb[field]
    if ino in (0, xd.NULL64):
        raise xd.Bad(f"the volume has no {kind} quota inode")
    return ino


# ---- values -------------------------------------------------------------------------------------------------------------------------

OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b, ast.FloorDiv: lambda a, b: a // b,
       ast.Mod: lambda a, b: a % b, ast.LShift: lambda a, b: a << b, ast.RShift: lambda a, b: a >> b, ast.BitOr: lambda a, b: a | b,
       ast.BitAnd: lambda a, b: a & b, ast.BitXor: lambda a, b: a ^ b, ast.Pow: lambda a, b: a ** b}


def number(text, vol, place=None):
    """An expression of integers, fields and the calls ino(), start() and astart()."""
    if isinstance(text, int):
        return text

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, int):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.Invert)):
            return -ev(n.operand) if isinstance(n.op, ast.USub) else ~ev(n.operand)
        if isinstance(n, ast.Name):
            if place is not None and n.id in place.table:
                v = read_field(place, n.id)
            elif n.id.startswith("sb_") and n.id[3:] in vol.sb:
                v = vol.sb[n.id[3:]]
            else:
                raise Usage(f"no field {n.id!r} in {text!r}")
            if not isinstance(v, int):
                raise Usage(f"{n.id} is not a number")
            return v
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and all(isinstance(x, ast.Constant) for x in n.args) and not n.keywords:
            args = [x.value for x in n.args]
            if n.func.id == "ino" and len(args) == 1:
                return ino_of(vol, args[0])
            if n.func.id in ("start", "astart") and len(args) == 2:
                return vol.inode(ino_of(vol, args[0])).fork(attr=n.func.id == "astart").extents[args[1]][1]
        raise Usage(f"not an expression of numbers and fields: {text!r}")
    try:
        return ev(ast.parse(text.strip(), mode="eval").body)
    except SyntaxError:
        raise Usage(f"not an expression: {text!r}")


def read_field(place, name):
    off, size, kind = place.table[name]
    if kind == "e":
        rec = xd.bmbt_rec(place.buf, place.base)
        return int(dict(zip(("startoff", "startblock", "blockcount", "unwritten"), rec))[name])
    return xd.get(place.table, place.buf, name, place.base)


def encode(value, size, kind, vol, place):
    """The bytes of a VALUE for a field of `size` bytes."""
    if value.startswith("hex:"):
        b = bytes.fromhex(value[4:])
    elif value.startswith("text:"):
        b = value[5:].encode()
        b += bytes(size - len(b)) if kind == "t" and len(b) < size else b""
    elif value.startswith("fill:"):
        byte, n = value[5:].split(":")
        b = bytes([int(byte, 0)]) * int(n, 0)
    elif kind == "u":
        b = bytes.fromhex(value.replace("-", ""))
    elif kind in ("t", "x"):
        raise Usage(f"{value!r}: give hex:, text: or fill: for this field")
    else:
        v = number(value, vol, place)
        v = v + (1 << 8 * size) if v < 0 else v
        if v >> (8 * size) or v < 0:
            raise Usage(f"{value} does not fit {size} bytes")
        b = v.to_bytes(size, "little" if kind == "l" else "big")
    if len(b) != size:
        raise Usage(f"{value!r}: {len(b)} bytes for a field of {size}")
    return b


def apply(vol, place, edit):
    """One edit; returns (field, old, new) as text."""
    name, eq, value = edit.partition("=")
    if not eq:
        raise Usage(f"not an edit: {edit!r}")
    m = re.fullmatch(r"(df|af|)\+([^:]+):(\w+)", name)
    if m:
        if m[1] and m[1] not in place.names:
            bad(name, place)
        off = number(m[2], vol, place) + place.names.get(m[1], 0)
        size, kind, at = int(m[3], 0), "b", place.base + off
    elif re.fullmatch(r"unlinked\[\d+\]", name) and "unlinked" in place.table:
        at, size, kind = place.base + place.table["unlinked"][0] + 4 * int(name[9:-1]), 4, "b"
    elif name in place.table:
        off, size, kind = place.table[name]
        at = place.base + off
        if kind == "e":
            rec = dict(zip(("startoff", "startblock", "blockcount", "unwritten"), xd.bmbt_rec(place.buf, place.base)))
            old, rec[name] = int(rec[name]), number(value, vol, place)
            if any(rec[k] >> w for k, w in (("startoff", 54), ("startblock", 52), ("blockcount", 21), ("unwritten", 1))):
                raise Usage(f"{edit}: does not fit the record")
            l0 = int(rec["unwritten"]) << 63 | rec["startoff"] << 9 | rec["startblock"] >> 43
            l1 = (rec["startblock"] & (1 << 43) - 1) << 21 | rec["blockcount"]
            struct.pack_into(">QQ", place.buf, place.base, l0, l1)
            return name, str(old), str(rec[name])
    else:
        bad(name, place)
    if at < 0 or at + size > len(place.buf):
        raise Usage(f"{name}: outside the structure ({len(place.buf)} bytes)")
    new, old = encode(value, size, kind, vol, place), bytes(place.buf[at:at + size])
    place.buf[at:at + size] = new
    short = lambda b: "0x" + b.hex() if len(b) <= 16 else f"0x{b[:16].hex()}... ({len(b)} bytes)"  # noqa: E731
    return name, short(old), short(new)


def bad(name, place):
    raise Usage(f"no field {name!r} in {place.name}: {' '.join(place.table) or 'use +OFFSET:SIZE'}")


# ---- commands -----------------------------------------------------------------------------------------------------------------------

def set_(vol, where, crc, edits):
    done, changed = [], False
    for p in places(vol, where):
        for e in edits:
            done.append((p.name,) + apply(vol, p, e))
        if p.crc_at is not None:
            if crc is None:
                raise Usage(f"{p.name} has a checksum: say --crc recompute or --crc stale")
            if crc == "recompute":
                c = p.after() if p.after else xd.checksum(p.buf, p.crc_at)
                old, new = bytes(p.buf[p.crc_at:p.crc_at + 4]), c.to_bytes(4, "little")
                if old != new:
                    done.append((p.name, "crc", "0x" + old[::-1].hex(), "0x" + new[::-1].hex()))
                p.buf[p.crc_at:p.crc_at + 4] = new
        if p.buf != getattr(p, "edit_from", p.old):
            changed = True
            p.write()
    for d in done:
        print("%s %s: %s -> %s" % d)
    if not changed:
        raise xd.Bad("nothing changed: every value was already so")


def show(vol, where):
    for p in places(vol, where):
        print(f"{p.name}: {len(p.buf)} bytes at {', '.join(f'{os.path.basename(f)}+{o}' for f, o, _ in p.pieces)}, structure at +{p.base}")
        for n in p.table:
            v = read_field(p, n)
            print(f"  {n} = {v.hex() if isinstance(v, bytes) else v}")
        if p.crc_at is not None and not p.after:
            print(f"  checksum {'ok' if xd.crc_ok(p.buf, p.crc_at) else 'WRONG'}")


def region(r, vol):
    if "join" in r:
        return b"".join(region(x, vol) for x in r["join"])
    if "times" in r:
        return region({k: v for k, v in r.items() if k != "times"}, vol) * r["times"]
    if "hex" in r:
        return bytes.fromhex(r["hex"])
    if "zero" in r:
        return bytes(r["zero"])
    for order, sign in (("le", "<"), ("be", ">")):
        if order in r:
            vals = [number(v, vol) for v in r["v"]]
            return struct.pack(sign + r[order], *vals)
    raise Usage(f"not a region: {r}")


def cycle_word(cycle):
    """A log's cycle number as the driver stores it: 32 bits, and never the magic number of a record's header (xlog_state_switch_iclogs)."""
    cycle &= 0xFFFFFFFF
    return cycle + 1 if cycle == 0xFEEDBABE else cycle


def log_append(vol, spec):
    log = xd.Log(vol)
    if log.state != "clean":
        raise xd.Bad(f"log-append needs a clean log, this one is {log.state}")
    head, cycle, prev = log.head, cycle_word(log.head_cycle), log.last["bno"]
    unit = max(vol.sb["logsunit"], 512, 1 if not vol.sb["logsectlog"] else 1 << vol.sb["logsectlog"])
    first = cycle << 32 | head
    uuid = bytes.fromhex(vol.sb["uuid"].replace("-", ""))
    with open(log.disk.path, "r+b") as f:
        for n, rec in enumerate(spec):
            ops = rec.get("ops")
            if ops is None:
                tid = rec["tid"]
                regions = [region(r, vol) for it in rec["items"] for r in it]
                th = struct.pack("<IIiI", 0x5452414E, rec.get("type", 40), rec.get("th_tid", 0), rec.get("num_items", len(rec["items"])))
                ops = [(tid, 1, 0x69, b""), (tid, 0, 0x69, th)] + [(tid, 0, 0x69, b) for b in regions] + [(tid, 2, 0x69, b"")]
            else:
                ops = [(o["tid"], o["flags"], o.get("clientid", 0x69), region(o["data"], vol) if o.get("data") else b"", o.get("res2", 0))
                       for o in ops]
            data = b"".join(struct.pack(">IIBBH", o[0], len(o[3]), o[2], o[1], o[4] if len(o) > 4 else 0) + o[3] for o in ops)
            # the driver pads a record, header included, to its roundoff (xlog_calc_iclog_size) and counts the padding in h_len
            total = -(-(512 + len(data)) // unit) * unit
            data += bytes(total - 512 - len(data))
            if len(data) > 32768:
                raise Usage(f"record {n}: {len(data)} bytes of data, one header block holds 32768")
            if head + total // 512 > log.blocks:
                raise xd.Bad(f"record {n} runs past the end of the log")
            blocks = [bytearray(data[i:i + 512]) for i in range(0, len(data), 512)]
            words = b"".join(b[:4] for b in blocks)
            for b in blocks:
                b[:4] = struct.pack(">I", cycle)
            lsn = cycle << 32 | head
            over = {k: number(rec[k], vol) for k in ("cycle", "version", "len", "lsn", "tail_lsn", "prev_block", "num_logops", "fmt", "size")
                    if k in rec}
            g = dict(dict(cycle=cycle, version=2 if log.v2 else 1, len=len(data), lsn=lsn, tail_lsn=first, prev_block=prev,
                          num_logops=len(ops), fmt=1, size=32768), **over)
            h = bytearray(512)
            struct.pack_into(">IIIIQQ", h, 0, 0xFEEDBABE, g["cycle"], g["version"], g["len"], g["lsn"], g["tail_lsn"])
            struct.pack_into(">II", h, 36, g["prev_block"], g["num_logops"])
            h[44:44 + len(words)] = words
            struct.pack_into(">I", h, 300, g["fmt"])
            h[304:320] = uuid
            struct.pack_into(">I", h, 320, g["size"])
            body = b"".join(blocks)
            crc = xd.crc32c(body[:g["len"]], xd.crc32c(bytes(h[:324 if rec.get("crc") == "other" else 328]))) ^ 0xFFFFFFFF
            crc = crc ^ 0xFFFF if rec.get("crc") == "bad" else 0 if rec.get("crc") == 0 or not vol.v5 else crc
            struct.pack_into("<I", h, 32, crc)
            f.seek(log.base + head * 512)
            f.write(bytes(h) + body)
            print(f"record {n}: block {head}, cycle {cycle}, {len(ops)} ops, {len(data)} bytes, crc {crc:#010x}")
            prev, head = head, head + total // 512
            if head == log.blocks:
                head, cycle = 0, cycle_word(cycle + 1)


def log_zero(vol):
    log = xd.Log(vol)
    if log.zeroed:
        raise xd.Bad("nothing changed: the log is already zero")
    with open(log.disk.path, "r+b") as f:
        f.seek(log.base)
        for off in range(0, log.blocks * 512, 1 << 20):
            f.write(bytes(min(1 << 20, log.blocks * 512 - off)))
    print(f"log: {log.blocks} blocks zeroed")


def main(argv):
    opt = {}
    while argv and argv[0] in ("--log", "--rt"):
        opt[argv[0][2:]], argv = argv[1], argv[2:]
    if len(argv) < 2:
        raise Usage("a command and an image are needed")
    cmd, args, image = argv[0], argv[1:-1], argv[-1]
    crc = None
    if "--crc" in args:
        i = args.index("--crc")
        crc = args[i + 1] if i + 1 < len(args) else None
        if crc not in ("recompute", "stale"):
            raise Usage("--crc recompute or --crc stale")
        args = args[:i] + args[i + 2:]
    vol = xd.Volume(image, log=opt.get("log"), rt=opt.get("rt"))
    if cmd == "show" and len(args) == 1:
        show(vol, args[0])
    elif cmd == "set" and len(args) >= 2:
        set_(vol, args[0], crc, args[1:])
    elif cmd == "log-zero" and not args:
        log_zero(vol)
    elif cmd == "log-append" and len(args) == 1:
        log_append(vol, json.loads(args[0] if args[0].startswith("[") else Path(args[0]).read_text(encoding="utf-8")))
    else:
        raise Usage(f"{cmd}: see the head of the script")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Usage as e:
        print(f"xfs_edit: {e}", file=sys.stderr)
        sys.exit(2)
    except (xd.Bad, OSError, KeyError, IndexError, ValueError, struct.error) as e:
        print(f"xfs_edit: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
