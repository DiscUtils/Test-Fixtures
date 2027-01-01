#!/usr/bin/env python3
"""The right reader of ISO 9660: descriptors, the trees (plain, Joliet, enhanced, and Rock Ridge over the plain one), path tables, El Torito,
sessions, zisofs and sparse files, as the standards and rules.md section 7 say. isocheck.py holds each rule of the catalog against what it reads.

    isoread.py IMG [--tree plain|rock-ridge|joliet|enhanced] [--start SECTOR]     one line for each object of the listing
    isoread.py IMG --check       the broken rules          isoread.py IMG --records      every directory record of every tree, with its entries
    isoread.py IMG --boot        the boot catalog

A number that lies outside the image reads as zeros; nothing raises on a damaged disc: what a right reader refuses is in `refusal`, `fault` and
`error`. Python 3.9+, standard library only."""
import collections
import datetime
import hashlib
import os
import re
import struct
import subprocess
import sys
import zlib

SECTOR = 2048
RRIP = (b"RRIP_1991A", b"IEEE_P1282", b"IEEE_1282")
ESCAPES = {b"%/@": 1, b"%/C": 2, b"%/E": 3}
FIXED = {"SP": 7, "CE": 28, "PX": 36, "PN": 20, "CL": 12, "PL": 12, "NM": 5, "SL": 5}
SUSP_OWN = ("CE", "PD", "SP", "ST", "ER", "ES")
STAMPS = ("creation", "modify", "access", "attributes", "backup", "expiration", "effective")
TYPES = {0o140000: "socket", 0o120000: "symlink", 0o100000: "file", 0o060000: "blockdev", 0o020000: "chardev", 0o040000: "dir", 0o010000: "fifo"}
FLOPPY = {1: 1228800, 2: 1474560, 3: 2949120}


def _xz(b):
    import lzma
    return lzma.decompress(b)


def _bzip2(b):
    import bz2
    return bz2.decompress(b)


def _zstd(b):
    r = subprocess.run(["zstd", "-dcq"], input=b, capture_output=True)
    if r.returncode:
        raise ValueError("zstd: " + r.stderr.decode(errors="replace").strip()[:80])
    return r.stdout


INFLATE = {b"pz": zlib.decompress, b"PZ": zlib.decompress, b"XZ": _xz, b"B2": _bzip2, b"ZD": _zstd}   # the algorithms of zisofs entries
IDS2 = {b"PZ": 1, b"XZ": 2, b"L4": 3, b"ZD": 4, b"B2": 5}      # their numbers in the header of version 2
MAGIC1, MAGIC2 = bytes.fromhex("37e45396c9dbd607"), bytes.fromhex("ef2255a1bc1b95a0")
MOST_AREAS = 1000
RELOCATION = ("RR_MOVED", "_RR_MOVE", ".RR_MOVED", "_RR_MOVED")


def epoch(y, mo, d, h, mi, s, frac, zone):
    """(seconds, nanoseconds) of a recorded date, None when it is none."""
    if not (1 <= mo <= 12 and 1 <= d <= 31 and h < 24 and mi < 60 and s < 60):
        return None
    try:
        days = (datetime.date(y, mo, d) - datetime.date(1970, 1, 1)).days
    except ValueError:
        return None
    return days * 86400 + h * 3600 + mi * 60 + s - zone * 900, frac * 10000000


def date7(b):
    """The 7-byte form; None: not specified, or no date, which one with an offset outside 10.1.6 is too (writers go to +56)."""
    if len(b) < 7 or not any(b) or not -48 <= struct.unpack("b", b[6:7])[0] <= 56:
        return None
    return epoch(1900 + b[0], b[1], b[2], b[3], b[4], b[5], 0, struct.unpack("b", b[6:7])[0])


def date17(b):
    """The 17-byte form; None: not specified, or no date."""
    if len(b) < 17 or not b[:16].isdigit() or b[:16] == b"0" * 16 or not -48 <= struct.unpack("b", b[16:17])[0] <= 56:
        return None
    t = b.decode("latin1")
    return epoch(int(t[:4]), int(t[4:6]), int(t[6:8]), int(t[8:10]), int(t[10:12]), int(t[12:14]), int(t[14:16]), struct.unpack("b", b[16:17])[0])


def text(raw):
    return raw.decode("utf-8", "surrogateescape").encode("utf-8", "backslashreplace").decode("utf-8") if isinstance(raw, bytes) else raw


class Entry:
    """A system use entry. area: 0 the record itself, 1 and up its continuation areas."""
    __slots__ = ("sig", "o", "len", "area", "ver", "b", "known")

    def __init__(self, sig, o, ln, area, ver, b):
        self.sig, self.o, self.len, self.area, self.ver, self.b, self.known = sig, o, ln, area, ver, b, True


class Rec:
    """A directory record. `fault`: why nothing of it can be read."""
    def __init__(self, d, o):
        b = d.at(o, 255)
        self.o, self.len, self.xar = o, b[0], b[1]
        self.ext, self.ext_be, self.size, self.size_be = struct.unpack("<I", b[2:6])[0], struct.unpack(">I", b[6:10])[0], struct.unpack("<I", b[10:14])[0], struct.unpack(">I", b[14:18])[0]
        self.date, self.flags, self.fus, self.gap = b[18:25], b[25], b[26], b[27]
        self.vsn, self.vsn_be, self.fi = struct.unpack("<H", b[28:30])[0], struct.unpack(">H", b[30:32])[0], b[32]
        self.fault = self.len < 34 or not 1 <= self.fi <= self.len - 33 or o % SECTOR + self.len > SECTOR
        self.id = b[33:33 + min(self.fi, max(0, self.len - 33))]
        self.su = o + 33 + self.fi + 1 - self.fi % 2
        self.end = o + self.len
        self.entries, self.areas, self.susp_faults = [], [], []

    def first(self, sig):
        return next((e for e in self.entries if e.sig == sig and e.known), None)

    def every(self, sig):
        return [e for e in self.entries if e.sig == sig and e.known]

    @property
    def dir(self):
        return bool(self.flags & 2)


class Dir:
    """A directory of one tree: where it lies and its records in order."""
    def __init__(self, tree, ext, xar, size, rec, parent, path):
        self.tree, self.ext, self.xar, self.size, self.rec, self.parent, self.path = tree, ext, xar, size, rec, parent, path
        self.recs, self.faults, self.ends, self.children = [], [], [], []
        self.level = parent.level + 1 if parent else 1
        d, o = tree.d, (ext + xar) * tree.bs
        own = Rec(d, o)
        if size and own.size > size and own.size % SECTOR == 0 and own.id == b"\0" and own.ext == ext and not own.fault:
            size = own.size                                    # two lengths that do not agree: the longer one has every record that was written
        end = min(o + size, d.n)
        self.start = o
        while o < end:
            if d.b[o] == 0:
                self.ends.append(o)
                o = (o // SECTOR + 1) * SECTOR
                continue
            r = Rec(d, o)
            self.recs.append(r)
            if r.fault:
                self.faults.append(r)
                break
            o += r.len
            if o % SECTOR == 0 or o >= end:
                self.ends.append(o)

    def own(self):
        return self.recs[0] if self.recs and self.recs[0].id == b"\0" else None

    def up(self):
        return self.recs[1] if len(self.recs) > 1 and self.recs[1].id == b"\1" else None


class Node:
    """An object as the listing of a tree shows it. recs: the records of its sections; dir: its Dir."""
    def __init__(self, path, name, recs, dir=None, holder=None):
        self.path, self.name, self.recs, self.dir, self.holder, self.error = path, name, recs, dir, holder, None
        self.placeholder = None

    @property
    def last(self):
        return self.recs[-1]


class Tree:
    def __init__(self, d, vd, kind):
        self.d, self.vd, self.kind = d, vd, kind
        self.bs = d.le16((d.pvd if kind != "plain" else vd) + 128)   # ECMA-119 9.5.1: the same in every descriptor; the primary one's holds
        self.root_rec = Rec(d, vd + 156)
        self.skip, self.sp, self.er, self.rr, self.xa = 0, None, [], False, False
        self.dirs, self.by_ext, self.repeats, self.nodes, self.named = [], {}, [], None, None
        if self.bs in (512, 1024, 2048):
            self.walk()

    # ---- the records
    def walk(self):
        r = self.root_rec
        root = Dir(self, r.ext, r.xar, r.size, r, None, "/")
        self.root = root
        if self.kind == "plain" and root.recs:
            self.marks(root.recs[0])
        todo = [root]
        self.by_ext[r.ext] = root
        for f in todo:                                         # grows while it runs
            self.dirs.append(f)
            for k, x in enumerate(f.recs):
                if x.fault:
                    continue
                self.system_use(x, first=f is root and k == 0)
                if x.dir and x.id not in (b"\0", b"\1"):
                    path = f.path.rstrip("/") + "/" + self.recorded(x)
                    if x.size and x.ext in self.by_ext:
                        self.repeats.append((f, x, self.by_ext[x.ext]))
                        continue
                    c = Dir(self, x.ext, x.xar, x.size, x, f, path)
                    if x.size:
                        self.by_ext[x.ext] = c
                    f.children.append(c)
                    todo.append(c)

    def marks(self, dot):
        """SP at the root's '.', at byte 0 or, behind an XA record, 14; the extensions its ER entries name."""
        d = self.d
        for at in (0, 14):
            b = d.at(dot.su + at, 7)
            if dot.su + at + 7 <= dot.end and b[:2] == b"SP" and b[2] >= 7 and b[4:6] == b"\xbe\xef":
                self.sp, self.skip, self.xa = at, b[6], at == 14
                break
        if self.sp is None:
            return
        self.system_use(dot, first=True)
        for e in dot.entries:
            if e.sig == "ER":
                self.er.append(e.b[8:8 + e.b[4]])
        self.rr = any(x in RRIP for x in self.er) or any(e.b[8:].startswith(RRIP) and e.len != 8 + sum(e.b[4:7]) for e in dot.entries if e.sig == "ER")   # lengths that do not add up: by the text

    def prefix(self, r):
        """The bytes before a record's entries: LEN_SKP. A session's record that an earlier session made may have an XA record though the last session's SP says 0, or none
        though it says 14 (mkisofs -M); the XA record's own signature tells."""
        b = self.d.at(r.su, 14)
        xa, entry = b[6:8] == b"XA", re.match(rb"[A-Z][A-Z0-9][\x04-\xff][\x01\x02]", b) and b[2] <= r.end - r.su
        if self.skip == 0 and xa and not entry and r.end - r.su >= 14:
            return 14
        return 0 if self.xa and self.skip == 14 and entry and not xa else self.skip

    def system_use(self, r, first=False):
        """The entries of a record: SUSP 5. A record's entries begin LEN_SKP bytes into its field, the root's '.' where its SP is."""
        r.entries, r.areas, r.susp_faults = [], [], []
        if self.sp is None:
            return
        d, o, end, seen, chosen = self.d, r.su + (self.sp if first else self.prefix(r)), r.end, set(), None
        more = []                                              # the areas still to read: of two CE entries in one area both are followed, in their order
        while True:
            r.areas.append((o, end))
            stop = False
            while end - o >= 4:
                sig, ln, ver = d.at(o, 2), d.b[o + 2] if o + 2 < d.n else 0, d.b[o + 3] if o + 3 < d.n else 0
                if ln < 4 or o + ln > end:
                    r.zeros = not any(sig)
                    r.susp_faults.append((o, "short" if ln < 4 else "long", ln))
                    break
                e = Entry(sig.decode("latin1"), o, ln, len(r.areas) - 1, ver, d.at(o, ln))
                r.entries.append(e)
                if e.sig == "ES" and ln >= 5:
                    chosen = e.b[4]
                elif e.sig not in SUSP_OWN and chosen is not None and self.er:
                    e.known = chosen < len(self.er) and self.er[chosen] in RRIP
                o += ln
                if e.sig == "CE" and ln >= 28:
                    more.append(e)
                if e.sig == "ST":
                    stop = True
                    break
            r.tail = (o, end) if not r.areas[1:] else getattr(r, "tail", None)
            r.stopped = stop
            if not more or len(r.areas) > MOST_AREAS:
                return
            loc, _, off, _, ln, _ = struct.unpack("<IIIIII", b"".join(x[k:k + 4] for x in [more.pop(0).b[4:28]] for k in range(0, 24, 4)))
            o = loc * self.bs + off
            end = o + ln
            if (o, end) in seen or end > d.n:
                r.susp_faults.append((o, "again" if (o, end) in seen else "outside", ln))
                return
            seen.add((o, end))

    # ---- names
    def recorded(self, r):
        """The identifier as text, whole."""
        if self.kind == "joliet":
            return r.id[:len(r.id) & ~1].decode("utf-16-be", "surrogatepass")   # half a unit at the end is no character
        return r.id.decode("utf-8", "surrogateescape")

    def shown(self, r):
        """The name of the listing (rules.md section 7)."""
        if self.kind == "plain" and self.rr:
            n = self.nm(r)
            if n:                                              # an empty one names nothing: the identifier does
                return n.decode("utf-8", "surrogateescape")
        s = self.recorded(r)
        if self.kind == "enhanced" or r.dir:
            return s
        s = re.sub(r";1$", "", s)
        return re.sub(r"\.$", "", s) if self.kind == "plain" or s != self.recorded(r) else s

    def nm(self, r):
        """The bytes of the NM entries, None without one that names, or when the entries of the record cannot be read."""
        got, out = False, b""
        if unread(r):
            return None
        for e in r.every("NM"):
            if e.len < 5 or e.b[4] & 0x26:
                continue
            got, out = True, out + e.b[5:].split(b"\0")[0]
            if not e.b[4] & 1:
                break
        return out if got else None

    # ---- the listing
    def listing(self):
        """The nodes by path: sections joined, associated files left out, relocated directories at their place."""
        if self.nodes is not None:
            return self.nodes
        self.nodes, todo = {}, []
        if not getattr(self, "root", None):
            return self.nodes
        n = Node("/", "", [self.root_rec], self.root)
        self.nodes["/"], todo = n, [(n, (self.root.ext,))]
        while todo:
            at, above = todo.pop(0)
            f = at.dir
            if f.faults:
                at.error = "record"
            for group in self.files(f):
                r = group[-1]
                if self.rr and r.first("RE") and self.moved(f, r):
                    continue
                name = self.shown(r)
                node = Node(at.path.rstrip("/") + "/" + name, name, group, holder=f)
                cl = self.placed(f, r) if self.rr else None
                if self.rr and (unread(r) or any(short(e) for e in r.every("TF"))):
                    node.error = "system use"
                if cl and len(cl.b) >= 12:
                    loc = struct.unpack("<I", cl.b[4:8])[0]
                    node.placeholder = r
                    node.dir = self.dir_at(loc)
                    if node.dir is None or loc in above:
                        node.error = "relocated"
                        node.dir = None if node.dir is None else node.dir
                elif r.dir:
                    node.dir = self.by_ext.get(r.ext) if r.size else None
                    if r.size and (node.dir is None or r.ext in above or (r.ext + r.xar) * self.bs + r.size > self.d.n):   # of length 0: a folder with nothing in it
                        node.error = "directory"
                k = node.path
                while k in self.nodes:
                    k += "~"
                node.path = k
                self.nodes[k] = node
                if node.dir and node.dir.ext not in above:
                    todo.append((node, above + (node.dir.ext,)))
        return self.nodes

    @staticmethod
    def files(f):
        """The records of a directory's objects: the sections of a file together, by their identifier, though the last one should be missing. An associated file is
        left out; one whose sections do not agree about that is an ordinary one, and so is a directory with that bit."""
        out = []
        for r in f.recs:
            if r.fault or r.id in (b"\0", b"\1"):
                continue
            last = out[-1][-1] if out else None
            if last and last.flags & 0x80 and not last.dir and not r.dir and r.id == last.id:
                out[-1].append(r)
            else:
                out.append([r])
        return [g for g in out if g[0].dir or not all(r.flags & 4 for r in g)]

    def moved(self, f, r):
        """A record with RE is not shown when a CL names its directory, or when it is the relocation directory itself. An RE that no CL names hides nothing:
        its directory would be lost."""
        if self.named is None:
            self.named = {struct.unpack("<I", e.b[4:8])[0] for x in self.dirs for y in x.recs if not y.fault for e in y.every("CL") if e.len >= 12}
        c = self.by_ext.get(r.ext)
        return r.ext in self.named or c is not None and any(x.rec.first("RE") for x in c.children) or f.parent is None and self.recorded(r).upper() in RELOCATION

    def placed(self, f, r):
        """The CL of a record; of several the one whose directory names this one with its PL."""
        cls = [e for e in r.every("CL") if e.len >= 12]
        for e in cls if len(cls) > 1 else []:
            c = self.dir_at(struct.unpack("<I", e.b[4:8])[0])
            pl = c and c.up() and c.up().first("PL")
            if pl and struct.unpack("<I", pl.b[4:8])[0] == f.ext:
                return e
        return cls[0] if cls else None

    def dir_at(self, loc):
        if loc in self.by_ext:
            return self.by_ext[loc]
        d = self.d
        if (loc + 1) * self.bs > d.n:
            return None
        r = Rec(d, loc * self.bs)
        if r.fault or r.id != b"\0" or r.ext != loc or not r.dir:
            return None
        c = Dir(self, loc, 0, r.size, r, None, f"<{loc}>")
        for x in c.recs:
            if not x.fault:
                self.system_use(x)
        self.by_ext[loc] = c
        return c

    # ---- what a node is
    def attributes(self, n):
        """type, mode, owner, links, times, device, target as the listing has them."""
        r = n.last
        if n.dir and self.rr:
            r = n.dir.own() or r
        out = {"type": "dir" if n.dir or n.last.dir else "file", "mode": None, "uid": None, "gid": None, "nlink": None, "rdev": None, "target": None,
               "mtime": date7(r.date), "times": {}}
        if not self.rr:
            if r.xar and not r.dir:                            # 10.5.6: when the file was changed; 10.1.6, the record's date: when the extent was recorded
                x = self.d.at(r.ext * self.bs, 250)
                if len(x) == 250 and x[180] == 1 and date17(x[27:44]):
                    out["mtime"] = date17(x[27:44])
            return out
        if unread(r):
            return out
        px = next(iter(r.every("PX")[-1:]), None)             # each is applied in its turn, as Linux, bsdtar and xorriso do: the last one holds
        if px and px.len >= 20:                                # a short one: the fields that it holds
            v = [struct.unpack("<I", px.b[k:k + 4])[0] for k in range(4, px.len - 7, 8)] + [None] * 3
            mode, isdir = v[0], bool(n.dir or n.last.dir or n.placeholder)
            if isdir != (mode & 0o170000 == 0o040000) or mode & 0o170000 not in TYPES:   # the Directory flag says what the extent holds
                mode = mode & 0o7777 | (0o040000 if isdir else 0o100000)
            out.update(mode=mode, nlink=v[1], uid=v[2], gid=v[3], serial=v[4])
            out["type"] = TYPES[mode & 0o170000]
        pn = r.first("PN")
        if pn and out["type"] in ("chardev", "blockdev"):
            hi, lo = struct.unpack("<I", pn.b[4:8])[0], struct.unpack("<I", pn.b[12:16])[0]
            out["rdev"] = [hi, lo] if hi else [lo >> 8 & 0xFFF, lo & 0xFF | lo >> 12 & 0xFFF00]
        elif out["type"] in ("chardev", "blockdev"):
            out["rdev"] = [0, 0]
        for tf in r.every("TF"):
            for name, raw in stamps(tf) if not short(tf) else []:
                out["times"][name] = date17(raw) if tf.b[4] & 0x80 else date7(raw)
        if out["times"].get("modify"):
            out["mtime"] = out["times"]["modify"]
        if out["type"] == "symlink":
            out["target"] = target(r)
            out["cut"] = any(p + 2 > e.len or p + 2 + e.b[p + 1] > e.len for e in r.every("SL") for p in ends(e))
        return out

    def pieces(self, n):
        """[(byte offset, length)] of the stored bytes of a file, its sections in order."""
        out = []
        for r in n.recs:
            at, left = r.ext + r.xar, r.size
            if not r.fus or not r.gap:
                out.append((at * self.bs, left))
                continue
            if r.xar and r.xar != r.fus:                       # 7.4.3.5: the attribute record fills the first file unit, so the two lengths name two places for the data
                out.append((self.d.n + 1, left))
                continue
            at = r.ext + (r.fus + r.gap if r.xar else 0)
            while left > 0:
                k = min(left, r.fus * self.bs)
                out.append((at * self.bs, k))
                at, left = at + r.fus + r.gap, left - k
        return [x for x in out if x[1]]

    def stored(self, n, at, ln):
        out = b""
        for o, k in self.pieces(n):
            if at < k and ln > 0:
                part = self.d.at(o + at, min(ln, k - at))
                out, ln, at = out + part, ln - len(part), at + len(part)
            at -= k
        return out

    def zf(self, n):
        """(version, algorithm, header bytes, log2 of the block size, size) of the ZF or Z2 entry; None: an ordinary file."""
        if not self.rr:
            return None
        e = n.last.first("ZF") or n.last.first("Z2")
        if not e or e.len != 16:
            return None
        size = struct.unpack("<Q", e.b[8:16])[0] if e.ver == 2 else struct.unpack("<I", e.b[8:12])[0]
        return e.ver, e.b[4:6], e.b[6] * 4, e.b[7], size

    def sf(self, n):
        e = n.last.first("SF") if self.rr else None
        if not e or e.len != 21:
            return None
        return struct.unpack("<I", e.b[4:8])[0] << 32 | struct.unpack("<I", e.b[12:16])[0], e.b[20]

    def size(self, n):
        z, s = self.zf(n), self.sf(n)
        return z[4] if z else s[0] if s else sum(r.size for r in n.recs)

    def content(self, n):
        """The bytes of a file in parts: bytes, or a number of zeros. ValueError: a right reader ends with an error here."""
        z, s, d = self.zf(n), self.sf(n), self.d
        if z:
            yield from self.unpacked(n, z)
        elif s:
            yield from self.sparse(n, *s)
        else:
            for o, k in self.pieces(n):
                if o + k > d.n:
                    raise ValueError("behind the end of the image")
                while k > 0:
                    yield d.b[o:o + min(k, 1 << 20)]
                    o, k = o + (1 << 20), k - (1 << 20)

    def unpacked(self, n, z):
        ver, alg, head, log, size = z
        inflate = INFLATE.get(alg)
        if not inflate or ver != (1 if alg == b"pz" else 2):
            raise ValueError(f"zisofs algorithm {alg!r}")
        h = self.stored(n, 0, head)
        want = (MAGIC1 + struct.pack("<IBB", size, head // 4, log)) if ver == 1 else MAGIC2 + struct.pack("<BBBBQ", 0, head // 4, IDS2[alg], log, size)
        w = 4 if ver == 1 else 8
        if h[:len(want)] != want:
            raise ValueError("zisofs header")
        blocks = -(-size // (1 << log))
        ptr = self.stored(n, head, (blocks + 1) * w)
        if len(ptr) < (blocks + 1) * w:
            raise ValueError("zisofs block pointer")
        total = sum(r.size for r in n.recs)
        before = head + (blocks + 1) * w
        for k in range(blocks):
            a, b = struct.unpack("<II" if w == 4 else "<QQ", ptr[k * w:(k + 2) * w])
            if not before <= a <= b <= total:
                raise ValueError("zisofs block pointer")
            left = min(1 << log, size - (k << log))
            if a == b:
                yield left
                continue
            try:
                out = inflate(self.stored(n, a, b - a))
            except Exception as e:                             # each library has its own
                raise ValueError(f"zisofs block: {e}") from None
            if len(out) != left:
                raise ValueError("zisofs block length")
            yield out

    def sparse(self, n, size, depth):
        """RRIP 1.12 4.1.7: tables of 256 entries of 8 bytes; an entry of depth 1 covers 256 bytes, of depth k + 1 256 times as many."""
        total = sum(r.size for r in n.recs)

        def table(block, depth, at):
            if (block + 1) * SECTOR > total:
                raise ValueError("sparse table outside the section")
            t = self.stored(n, block * SECTOR, SECTOR)
            span = 256 ** depth
            for k in range(256):
                if at + k * span >= size:
                    return
                v = struct.unpack("<I", t[k * 8:k * 8 + 4])[0]
                left = min(span, size - at - k * span)
                if v & 0x80000000:
                    yield left
                elif v & 0x40000000:
                    if depth == 1:
                        raise ValueError("sparse table below depth 1")
                    yield from table(v & 0xFFFFFF, depth - 1, at + k * span)
                else:
                    v &= 0xFFFFFF                              # table 7: the bits above are reserved
                    if v * 256 + left > total:
                        raise ValueError("sparse data outside the section")
                    yield self.stored(n, v * 256, left)
        yield from table(1, depth, 0)

    def sha(self, n):
        h, zeros = hashlib.sha256(), bytes(1 << 20)
        for x in self.content(n):
            if isinstance(x, int):
                while x > 0:
                    h.update(zeros[:min(x, 1 << 20)])
                    x -= 1 << 20
            else:
                h.update(x)
        return h.hexdigest()


def unread(r):
    """The entries of a record cannot all be found: one without a length or longer than its area, an area outside the image or read before. Zeros behind the
    last entry are none."""
    return any(why != "short" or r.zeros is False for _, why, _ in r.susp_faults)


def short(tf):
    """A TF entry with less room than its flags announce; makefs leaves out the zone byte of the last short stamp."""
    w = 17 if tf.len > 4 and tf.b[4] & 0x80 else 7
    return tf.len < 5 or 5 + w * bin(tf.b[4] & 0x7F).count("1") - tf.len > (w == 7)


def stamps(tf):
    """[(name, raw)] of a TF entry."""
    w, at, out = 17 if tf.b[4] & 0x80 else 7, 5, []
    for k, name in enumerate(STAMPS):
        if tf.b[4] >> k & 1:
            raw = tf.b[at:at + w]                              # makefs leaves out the zone byte of the last one
            out.append((name, raw + b"\0" if len(raw) == 6 else raw))
            at += w
    return out


def components(r):
    """[(flags, content, number of the SL entry)] of a record's SL entries."""
    out = []
    for k, e in enumerate(r.every("SL")):
        p = 5
        while p + 2 <= e.len:
            out.append((e.b[p], e.b[p + 2:p + 2 + e.b[p + 1]], k))
            p += 2 + e.b[p + 1]
    return out


def ends(e):
    """The places of an SL entry's components."""
    p = 5
    while p < e.len:
        yield p
        p += 2 + (e.b[p + 1] if p + 1 < e.len else 0)


def target(r):
    """RRIP 4.1.3: the components with '/' between them; a component that goes on takes the next one's bytes."""
    out, goes_on, sls = [], False, r.every("SL")
    for f, t, k in components(r):
        if k and any(not e.b[4] & 1 for e in sls[:k]):         # the entry before was the last
            break
        root = bool(f & 8)
        t = b"." if f & 2 else b".." if f & 4 else b"" if root else t
        if goes_on:
            out[-1] = (out[-1][0] + t, out[-1][1])
        else:
            out.append((t, root))
        goes_on = bool(f & 1)
    s = b""
    for k, (t, root) in enumerate(out):
        s += t + (b"/" if k + 1 < len(out) or root and k == 0 else b"")
    return s


class File:
    """The bytes of an image, read as they are asked for: b[o], b[o:p] and find(), which passes over holes. An image may be larger than memory."""
    PAGE, PAGES = 1 << 16, 512

    def __init__(self, path):
        self.fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0))
        self.n = os.lseek(self.fd, 0, os.SEEK_END)
        self.pages = collections.OrderedDict()

    def __del__(self):
        if getattr(self, "fd", None) is not None:
            os.close(self.fd)

    def read(self, o, n):
        os.lseek(self.fd, o, os.SEEK_SET)
        return os.read(self.fd, n)

    def page(self, k):
        p = self.pages.get(k)
        if p is None:
            p = self.pages[k] = self.read(k * self.PAGE, self.PAGE)
            if len(self.pages) > self.PAGES:
                self.pages.popitem(last=False)
        return p

    def __getitem__(self, x):
        if not isinstance(x, slice):
            return self.page(x // self.PAGE)[x % self.PAGE]
        a, b = max(x.start, 0), min(x.stop, self.n)
        if b <= a:
            return b""
        k = a // self.PAGE
        if (b - 1) // self.PAGE == k:
            return self.page(k)[a - k * self.PAGE:b - k * self.PAGE]
        out = []
        while a < b:
            got = self.read(a, min(b - a, 1 << 24))
            if not got:
                break
            out.append(got)
            a += len(got)
        return b"".join(out)

    def find(self, what, at):
        while at < self.n:
            if hasattr(os, "SEEK_DATA"):
                try:
                    data = os.lseek(self.fd, at, os.SEEK_DATA)
                    if data > at:
                        at = data
                except OSError:                                # only a hole is left
                    return -1
            got = self[at:min(at + (1 << 22), self.n)]
            k = got.find(what)
            if k >= 0:
                return at + k
            if at + len(got) >= self.n:
                return -1
            at += len(got) - len(what) + 1
        return -1


class Disc:
    def __init__(self, path, start=None):
        self.b = File(path)
        self.n = self.b.n
        self.path, self.refusal = path, None
        self.sessions = self.find_sessions()
        self.start = start if start is not None else self.sessions[-1] if self.sessions else 0
        self.vds, self.terminated, self.gap_ids = self.sequence(self.start)
        self.primaries = [o for o, t, v in self.vds if t == 1]
        self.pvd = self.primaries[0] if self.primaries else None
        self.trees = {}
        if self.pvd is None:
            self.refusal = "no primary descriptor"
        elif not self.terminated:
            self.refusal = "no terminator"
        if self.pvd is not None:
            self.trees["plain"] = Tree(self, self.pvd, "plain")
            self.other = []                                    # supplementary descriptors that are no Joliet
            for o, t, v in self.vds:
                if t == 2 and v == 1:
                    k = ESCAPES.get(self.at(o + 88, 3))
                    if k and "joliet" not in self.trees:
                        self.trees["joliet"] = Tree(self, o, "joliet")
                        self.joliet_level = k
                    elif not k:
                        self.other.append(o)
                elif t == 2 and v == 2 and "enhanced" not in self.trees:
                    self.trees["enhanced"] = Tree(self, o, "enhanced")

    # ---- bytes
    def at(self, o, n):
        b = self.b[max(o, 0):max(o, 0) + n] if o < self.n else b""
        return b + bytes(n - len(b))

    def le16(self, o):
        return struct.unpack("<H", self.at(o, 2))[0]

    def le32(self, o):
        return struct.unpack("<I", self.at(o, 4))[0]

    def be32(self, o):
        return struct.unpack(">I", self.at(o, 4))[0]

    def be16(self, o):
        return struct.unpack(">H", self.at(o, 2))[0]

    # ---- descriptors
    def primary_at(self, start):
        """The offset of a primary descriptor in the sequence that begins 16 sectors after `start`, or None."""
        for k in range(16, 32):
            b = self.at((start + k) * SECTOR, 7)
            if b[1:6] != b"CD001" or b[0] == 255:
                return None
            if b[0] == 1:
                return (start + k) * SECTOR
        return None

    def find_sessions(self):
        """The start sectors of the sessions: the next one begins behind the volume that the one before describes."""
        out, at = [], 0
        while True:
            p = self.primary_at(at)
            if p is not None:
                size = self.le32(p + 80)
                block = self.le16(p + 128) or SECTOR
                if out or not self.root_far(p, at):
                    out.append(at)
                    end = max(at + 32, (size * block + SECTOR - 1) // SECTOR)
                else:
                    return [at]
            elif out or at:
                return out
            else:
                end = 1
            found = None
            o = self.b.find(b"CD001", (end + 16) * SECTOR)
            while o >= 0:
                s = o // SECTOR
                if o % SECTOR == 1 and self.at(s * SECTOR, 1) in (b"\1", b"\0", b"\2") and self.primary_at(s - 16) is not None \
                        and self.at((s - 1) * SECTOR + 1, 5) != b"CD001":
                    found = s - 16
                    break
                o = self.b.find(b"CD001", o + 1)
            if found is None:
                return out
            at = found
            if self.primary_at(at) is None:
                return out

    def root_far(self, p, start):
        """False always for the first session: its descriptors are read where they are, also as a copy of the newest."""
        return False

    def sequence(self, start):
        out, gaps, k = [], [], start + 16
        while (k + 1) * SECTOR <= self.n and k < start + 16 + 256:
            b = self.at(k * SECTOR, 7)
            if b[1:6] != b"CD001":
                if any(self.at((k + j) * SECTOR + 1, 5) == b"CD001" for j in range(1, 8)) and not (out and out[-1][1] == 255):
                    gaps.append(k * SECTOR)
                    k += 1
                    continue
                return out, False, gaps
            out.append((k * SECTOR, b[0], b[6]))
            if b[0] == 255:
                return out, True, gaps
            k += 1
        return out, False, gaps

    # ---- the listing
    def tree_name(self):
        t = self.trees
        own = "joliet" in t and t["joliet"].root_rec.ext != t["plain"].root_rec.ext   # 7.8.3: the primary tree is no Joliet one
        return "rock-ridge" if t["plain"].rr else "joliet" if own else "enhanced" if "enhanced" in t else "plain"

    def tree(self, name=None):
        name = name or self.tree_name()
        t = self.trees["plain" if name == "rock-ridge" else name]
        if name == "plain" and t.rr:                           # the same records without their Rock Ridge
            t = Tree(self, t.vd, "plain")
            t.rr, t.nodes = False, None
        return t

    def listing(self, name=None):
        """{path: record} of the view's kind: type, size, mode, uid, gid, nlink, mtime, target, rdev, sha256, error."""
        t, out = self.tree(name), {}
        for p, n in t.listing().items():
            a = t.attributes(n)
            if a.pop("cut", False):
                n.error, a["target"] = "component", None
            x = out[text(p.encode("utf-8", "surrogateescape")) if not has_lone(p) else p.encode("utf-8", "backslashreplace").decode()] = {**a, "size": None, "sha256": None, "error": n.error}
            if a["type"] == "file" and not n.error:
                x["size"] = t.size(n)
                try:
                    x["sha256"] = t.sha(n)
                except ValueError as e:
                    x["error"] = str(e)
        return out

    # ---- path tables
    def path_table(self, vd, which):
        """The records of one of the four tables of a descriptor (L, M, optional L2, M2): [(number, id, xar, ext, parent, offset)], and
        the fault that ended them. None: its location is 0."""
        order, field = ("<", 140) if which[0] == "L" else (">", 148)
        size = self.le32(vd + 132)
        loc = struct.unpack(order + "I", self.at(vd + field + (4 if which.endswith("2") else 0), 4))[0]
        if not loc:
            return None
        o = loc * self.le16((self.pvd if self.pvd is not None else vd) + 128)
        out, end = [], o + size
        while o < end:
            if o + 8 > end or o + 8 > self.n:
                return out, "past"
            ln = self.b[o]
            if not ln or o + 8 + ln > end:
                return out, "empty" if not ln else "past"
            ext, parent = struct.unpack(order + "IH", self.at(o + 2, 6))
            out.append((len(out) + 1, self.at(o + 8, ln), self.b[o + 1], ext, parent, o))
            o += 8 + ln + ln % 2
        return out, None

    # ---- El Torito
    def boot(self):
        """None without an El Torito record, else {"record", "catalog", "entries": [...], ...}: the entries in the order of the catalog."""
        torito = lambda b: b[:1] == b"\0" and b[1:6] == b"CD001" and b[7:39].rstrip(b"\0") == b"EL TORITO SPECIFICATION"  # noqa: E731
        o = (self.start + 17) * SECTOR
        if not torito(self.at(o, 75)):                         # its place is sector 17; one elsewhere in the set is misplaced, and still the only one
            o = next((o for o, t, v in self.vds if torito(self.at(o, 75))), None)
        if o is None:
            return None
        cat = self.le32(o + 71) * SECTOR
        out = {"record": o, "catalog": cat, "entries": [], "headers": [], "faults": [], "beyond": cat + SECTOR > self.n}
        if out["beyond"]:
            return out
        v = self.at(cat, 32)
        out.update(platform=v[1], id=v[4:28], sum=sum(struct.unpack("<16H", v)) & 0xFFFF, head=v[0], key=v[30:32])
        out["entries"].append(self.boot_entry(cat + 32, v[1], "default", 0))
        at, last, left, plat = cat + 64, False, 0, None
        while at + 32 <= self.n:
            e = self.at(at, 32)
            if left:
                x = self.boot_entry(at, plat, "section", len(out["headers"]))
                out["entries"].append(x)
                left -= 1
                at += 32
                more = e[1] & 0x20
                while more:
                    e = self.at(at, 32)
                    if e[0] != 0x44:
                        out["faults"].append((at, "extension"))
                        break
                    x["extensions"].append(e)
                    more = e[1] & 0x20
                    at += 32
                continue
            if last:
                break
            if e[0] in (0x90, 0x91):
                plat, left, last = e[1], struct.unpack("<H", e[2:4])[0], e[0] == 0x91
                out["headers"].append({"at": at, "final": last, "platform": plat, "count": left, "id": e[4:32]})
            elif e[0] in (0x88, 0) and any(e) and not out["headers"]:
                out["entries"].append(self.boot_entry(at, v[1], "direct", 0))
            else:
                break
            at += 32
        out["end"], out["rest"] = at, self.at(at, 32)
        return out

    def boot_entry(self, o, platform, kind, section):
        e = self.at(o, 32)
        media, count, lba = e[1] & 15, struct.unpack("<H", e[6:8])[0], struct.unpack("<I", e[8:12])[0]
        x = {"at": o, "kind": kind, "section": section, "indicator": e[0], "media_byte": e[1], "media": media, "segment": struct.unpack("<H", e[2:4])[0], "system": e[4],
             "unused": e[5], "count": count, "lba": lba, "platform": platform, "criteria": e[12:32], "extensions": []}
        size = FLOPPY.get(media) or count * 512
        at = lba * SECTOR
        if media == 4:                                         # a hard disk: as long as its one partition, in the first slot, says; else as the entry says
            m = self.at(at, 512)
            sound = m[510:] == b"\x55\xaa" and m[450] and not any(m[k] for k in (466, 482, 498))
            size = sum(struct.unpack("<II", m[454:462])) * 512 if sound else count * 512
        elif media == 0 and count == 0:
            size = 0
        return {**x, "offset": at, "bytes": size}


def has_lone(s):
    return any(0xD800 <= ord(c) < 0xDC80 or 0xDCFF < ord(c) < 0xE000 for c in s)


def iso(t):
    if t is None:
        return "-"
    x = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=t[0])
    return x.strftime("%Y-%m-%dT%H:%M:%S").rjust(19, "0") + (f".{t[1] // 10000000:02d}" if t[1] else "")


def main():
    a = sys.argv[1:]
    opt = lambda k: a[a.index(k) + 1] if k in a else None  # noqa: E731
    d = Disc(a[0], int(opt("--start")) if opt("--start") else None)
    out = lambda s: sys.stdout.buffer.write((s + "\n").encode("utf-8", "backslashreplace"))  # noqa: E731
    if "--check" in a:
        import isocheck
        for r, p, w in isocheck.check(d):
            out(f"{r}\t{p}\t{w}")
        return 0
    if "--boot" in a:
        for k, v in (d.boot() or {"boot": None}).items():
            for x in v if isinstance(v, list) else [v]:
                out(f"{k}: {x}")
        return 0
    out(f"# sessions {d.sessions} start {d.start} descriptors {[(o // SECTOR, t, v) for o, t, v in d.vds]} trees {list(d.trees)} refusal {d.refusal}")
    if d.pvd is None:
        return 1
    if "--records" in a:
        for k, t in d.trees.items():
            for f in t.dirs:
                out(f"{k} {f.path} at {f.ext} size {f.size}")
                for r in f.recs:
                    out(f"   {r.id!r} len {r.len} ext {r.ext}+{r.xar} size {r.size} flags {r.flags:02x} unit {r.fus}/{r.gap} " + " ".join(f"{e.sig}{e.len}@{e.area}" for e in r.entries) + (f" {r.susp_faults}" if r.susp_faults else ""))
        return 0
    for p, x in sorted(d.listing(opt("--tree")).items()):
        out(f"{p}\t{x['type']}\t{x['size']}\t{x['mode'] if x['mode'] is None else oct(x['mode'])}\t{x['uid']}:{x['gid']}\t{x['nlink']}\t{iso(x['mtime'])}\t{x['target'] or x['rdev'] or (x['sha256'] or '')[:12]}\t{x['error'] or ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
