#!/usr/bin/env python3
"""What a reader that trusts everything returns from the images of broken forms: no magic, checksum, bound, group header or log is looked at.

Usage (repository root, in WSL as root): python3 .claude/skills/corpus-xfs/scripts/trusting-reader.py SLUG... | --image FILE... | --undo IMAGE UNDO
Each image is read three times from the root folder down: `logs` takes sizes from the superblock's shifts (sb_blocklog, sb_inodelog, sb_inopblog,
sb_sectlog), `sizes` from its sizes (sb_blocksize, sb_inodesize, sb_inopblock, sb_sectsize), and the right tree by a sound copy of the superblock.
A second pair of words is for a reader that reports what the group headers say: the inodes in use (by the inode tree), the free blocks (by
both free space trees) and the files on the unlinked lists. One line for each image:
  <slug> logs=right|other N/M|fails N/M sizes=... groups=right|other|fails|endless
`other`: N of M paths are missing, new or have other content, type or size, with no error among the wrong ones that a reader would see for the
rest; `fails`: every wrong path is an error (a place outside the disk, a format that is none); `another file`: paths that show a whole file
of the volume that is not theirs. With the undo file of break-edit.py (try-design.py gives it) the right tree is the volume before the edit, and
`common=` says what the common reader shows otherwise, attributes and links included.
A volume with a dirty log is also read after four replays: `none`, `stops` before the first transaction with an item that does not hold together,
`skips` such an item and applies the rest, `trusts` applies every item as it stands. `replay=` gives the ways that end alike together, with the
paths each has that the volume without a replay shows otherwise: `none | stops 0 | skips 75 | trusts=skips`."""
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
be = lambda b, o, n: int.from_bytes(b[o:o + n], "big")  # noqa: E731
TYPES = {1: "fifo", 2: "chardev", 4: "dir", 6: "blockdev", 8: "file", 10: "link", 12: "socket"}


class Reader:
    def __init__(self, path, by, sb=None):
        self.f = open(path, "rb")
        self.f.seek(0, 2)
        self.end = self.f.tell()
        self.beyond, self.past, self.within = "", False, 0   # what lies behind the end of the image, whether a name may go on in the next block, the groups that it knows (0: it asks nobody)
        s = self.sb = sb or self.at(0, 512)
        if by == "copy":   # the sizes of the second superblock
            s = self.sb = self.at(be(s, 84, 4) * be(s, 4, 4), 512)
            by, self.within = "logs", be(s, 88, 4)
        self.agblocks, self.agcount, self.root, self.agblklog = be(s, 84, 4), be(s, 88, 4), be(s, 56, 8), s[124]
        self.v5, self.inopblog = (be(s, 100, 2) & 15) >= 5, s[123]
        self.bs, self.isize, self.ss = (1 << s[120], 1 << s[122], 1 << s[121]) if by == "logs" else (be(s, 4, 4), be(s, 104, 2), be(s, 102, 2))
        self.inopb = 1 << self.inopblog if by == "logs" else be(s, 106, 2)
        self.ftype = bool(be(s, 216, 4) & 1) if self.v5 else bool(be(s, 200, 4) & 0x200)
        self.dirblk, self.nrext64 = self.bs << s[192], self.v5
        self.maps, self.folders = "pointers", "extents"   # how it walks an extent tree, and which blocks of a folder it reads (STRATEGIES of prove-break.py)
        self.inodes, self.types, self.unwritten, self.features = "numbers", "inodes", "data", ""   # where an inode is found, a file's type is taken from, what an unwritten block of a folder is, how the feature words are read
        self.ftypes = {}

    def known(self):
        """A look at the feature words before anything else."""
        s = self.sb
        if self.features == "strict" and self.v5 and (be(s, 208, 4) or be(s, 212, 4) & ~15 or be(s, 220, 4) & ~1):
            raise ValueError("a feature that it does not know")
        if self.features == "any version" and not self.v5:
            self.ftype = self.ftype or bool(be(s, 216, 4) & 1)
            if be(s, 216, 4) & 0x100:
                self.inode(be(s, 264, 8))
                raise ValueError("a metadata directory without its inode")

    def indexed(self, ino):
        """Is the inode in use, as the inode tree of its group says?"""
        shift = self.agblklog + self.inopblog
        ag, a = ino >> shift, ino & (1 << shift) - 1
        g, head = self.at(ag * self.agblocks * self.bs + 2 * self.ss, 512), 56 if self.v5 else 16
        bno, lv = be(g, 20, 4), be(g, 24, 4) - 1
        while True:
            b = self.at((ag * self.agblocks + bno) * self.bs, self.bs)
            n, size = be(b, 6, 2), 4 if lv > 0 else 16
            if not 0 <= lv < 10 or head + size * n > self.bs:
                raise ValueError("an inode tree that it cannot follow")
            lo, hi = 0, n   # the last key that is not above the number
            while lo < hi:
                mid = (lo + hi) // 2
                lo, hi = (mid + 1, hi) if be(b, head + size * mid, 4) <= a else (lo, mid)
            if not lo:
                raise ValueError("no record of this inode")
            if not lv:
                r = b[head + 16 * (lo - 1):head + 16 * lo]
                k = a - be(r, 0, 4)
                if k > 63:
                    raise ValueError("no record of this inode")
                if be(r, 8, 8) >> k & 1:
                    raise ValueError("an inode that the tree has as free")
                return
            most = (self.bs - head) // 8
            bno, lv = be(b, head + 4 * most + 4 * (lo - 1), 4), lv - 1

    def at(self, pos, n):
        if n > 1 << 28 or pos + n > self.end and not self.beyond:
            raise ValueError("outside the disk")
        self.f.seek(pos)
        return self.f.read(n).ljust(n, b"\0")

    def block(self, fsb, n):
        return self.at(((fsb >> self.agblklog) * self.agblocks + (fsb & (1 << self.agblklog) - 1)) * self.bs, n)

    def inode(self, ino):
        shift = self.agblklog + self.inopblog
        ag, a = ino >> shift, ino & (1 << shift) - 1
        if self.within and ag >= self.within:
            raise ValueError("a group that the volume does not have")
        pos = (ag * self.agblocks + a // self.inopb) * self.bs + a % self.inopb * self.isize
        return self.at(pos, max(self.isize, min(self.isize + 4096, self.end - pos)))   # with what follows: a reader that trusts a count reads on there

    def extents(self, d):
        core = 176 if d[4] >= 3 else 100
        room = d[82] * 8 or self.isize - core
        big = d[4] >= 3 and be(d, 120, 8) & 16
        rec = lambda b, o: (be(b, o, 8) >> 9 & (1 << 54) - 1, (be(b, o, 8) & 511) << 43 | be(b, o + 8, 8) >> 21, be(b, o + 8, 8) & 0x1FFFFF, b[o] >> 7)  # noqa: E731
        if d[5] == 2:
            return [rec(d, core + 16 * k) for k in range(be(d, 24, 8) if big else be(d, 76, 4))]
        if d[5] != 3:
            raise ValueError(f"format {d[5]}")
        level, n, most, out = be(d, core, 2), be(d, core + 2, 2), (room - 4) // 16, []
        todo, head, seen = [(be(d, core + 4 + 8 * most + 8 * k, 8), level - 1) for k in range(n)], 72 if self.v5 else 24, 0
        if self.maps == "siblings":   # down the first pointers, then from leaf to leaf
            fsb, lv = todo[0]
            while lv > 0:
                fsb, lv = be(self.block(fsb, self.bs), head + 8 * ((self.bs - head) // 16), 8), lv - 1
            while fsb != (1 << 64) - 1:
                b, seen = self.block(fsb, self.bs), seen + 1
                if seen > 10000:
                    raise ValueError("a tree without an end")
                out += [rec(b, head + 16 * k) for k in range(be(b, 6, 2))]
                fsb = be(b, 16, 8)
            return out
        if self.maps == "keys":   # of each child only what its key and the next one say lies in it, as a search for one offset finds it
            todo = [(p, lv, be(d, core + 4 + 8 * k, 8), be(d, core + 12 + 8 * k, 8) if k + 1 < n else 1 << 64) for k, (p, lv) in enumerate(todo)]
            while todo:
                fsb, lv, low, high = todo.pop(0)
                b, seen = self.block(fsb, self.bs), seen + 1
                if seen > 10000 or lv < 0:
                    raise ValueError("a tree without an end")
                m = be(b, 6, 2)
                if lv == 0:
                    out += [r for r in (rec(b, head + 16 * k) for k in range(m)) if low <= r[0] < high]
                else:
                    most = (self.bs - head) // 16
                    todo += [(be(b, head + 8 * most + 8 * k, 8), lv - 1, be(b, head + 8 * k, 8), be(b, head + 8 + 8 * k, 8) if k + 1 < m else high) for k in range(m)]
            return out
        while todo:
            fsb, lv = todo.pop(0)
            b, seen = self.block(fsb, self.bs), seen + 1
            if self.maps == "levels":   # as each block says itself, not as the root has it (GRUB)
                lv = be(b, 4, 2)
            if seen > 10000 or lv < 0:
                raise ValueError("a tree without an end")
            if lv == 0:
                out += [rec(b, head + 16 * k) for k in range(be(b, 6, 2))]
            else:
                most = (self.bs - head) // 16
                todo += [(be(b, head + 8 * most + 8 * k, 8), lv - 1) for k in range(be(b, 6, 2))]
        return out

    def names(self, d):
        if self.beyond and not any(d[:self.isize]):   # an inode of zeros: no names
            return []
        core, t = 176 if d[4] >= 3 else 100, self.ftype
        if d[5] == 1:
            n, w, p, out = d[core], 8 if d[core + 1] else 4, core + 2, []
            n = d[core + 1] or n
            p += w
            for _ in range(n):
                out.append((d[p + 3:p + 3 + d[p]], be(d, p + 3 + d[p] + t, w)))
                self.typed(out[-1], d[p + 3 + d[p]])
                p += 3 + d[p] + t + w
            return out
        out, head = [], 64 if self.v5 else 16
        found = [x for x in self.extents(d) if x[0] * self.bs < 1 << 35]
        if self.unwritten == "zeros" and any(x[3] for x in found):
            raise ValueError("a block of zeros in a folder")
        extents = [x[:3] for x in found]
        if self.folders == "size":   # each block below the folder's size, by its offset
            size, unit = min(be(d, 56, 8), 1 << 28), self.dirblk // self.bs
            hit = lambda at: next(((at, fsb + at - off, unit) for off, fsb, n in extents if off <= at < off + n), None)  # noqa: E731
            extents = [x for at in range(0, -(-size // self.bs), unit) for x in [hit(at)] if x]
        for off, fsb, n in extents:
            for k in range(0, n * self.bs, self.dirblk):
                b = self.block(fsb + k // self.bs, self.dirblk * (1 + self.past))
                p, end = head, self.dirblk
                if be(b, 0, 4) in (0x58444233, 0x58443242):   # a single block: its hash table lies at the end
                    end -= 8 + 8 * be(b, end - 8, 4)
                while p < end - 8:
                    if be(b, p, 2) == 0xFFFF:
                        step = be(b, p + 2, 2)
                    else:
                        out.append((b[p + 9:p + 9 + b[p + 8]], be(b, p, 8)))
                        self.typed(out[-1], b[p + 9 + b[p + 8]])
                        step = 9 + b[p + 8] + t + 2 + 7 & ~7
                    if not step:
                        raise ValueError("an entry of no length")
                    p += step
        if self.folders == "place":   # . and .. are the first two entries, and every later one is a child
            return out[2:]
        return [(n, i) for n, i in out if n not in (b".", b"..")]

    def typed(self, entry, word):
        if self.ftype and entry[0] not in (b".", b".."):
            if self.types == "strict" and word > 8:
                raise ValueError(f"an entry of the type {word}")
            self.ftypes[entry] = {1: "file", 2: "dir", 3: "chardev", 4: "blockdev", 5: "fifo", 6: "socket", 7: "link"}.get(word)

    def content(self, d):
        size, out = be(d, 56, 8), hashlib.sha256()
        if size > 1 << 26:
            raise ValueError("a file of more than 64 MiB")
        data = bytearray(size)
        for off, fsb, n, unwritten in self.extents(d):
            at = off * self.bs
            if at < size and not unwritten:
                n = min(n * self.bs, size - at)
                data[at:at + n] = self.block(fsb, n)
        out.update(data)
        return out.hexdigest()[:16]

    def tree(self):
        self.known()
        out, todo = {}, [(b"", self.root, ())]
        while todo:
            path, ino, above = todo.pop()
            try:
                if ino in above or len(out) > 20000:
                    raise ValueError("a loop")
                if self.inodes == "tree":
                    self.indexed(ino)
                d = self.inode(ino)
                kind = TYPES.get(be(d, 2, 2) >> 12)
                if self.types == "entries" and above:
                    kind = self.ftypes.get((path.rsplit(b"/", 1)[1], ino)) or kind
                if self.types == "entries alone" and above:
                    kind = self.ftypes.get((path.rsplit(b"/", 1)[1], ino)) or "unknown"
                if kind == "file":
                    out[path] = (kind, be(d, 56, 8), self.content(d))
                elif kind == "dir":
                    out[path] = (kind,)
                    todo += [(path + b"/" + n, i, (*above, ino)) for n, i in self.names(d)]
                else:
                    out[path] = (kind or "error: no type", be(d, 56, 8))
            except (ValueError, IndexError, struct.error) as e:
                out[path] = (f"error: {e}",)
        return out

    def short_tree(self, ag, root, levels, rec, key):
        out, todo, head, seen = [], [(root, levels - 1)], 56 if self.v5 else 16, 0
        while todo:
            bno, lv = todo.pop(0)
            b, seen = self.at((ag * self.agblocks + bno) * self.bs, self.bs), seen + 1
            if seen > 10000 or lv < 0:
                raise ValueError("a tree without an end")
            n = be(b, 6, 2)
            if lv:
                most = (self.bs - head) // (key + 4)
                todo += [(be(b, head + key * most + 4 * k, 4), lv - 1) for k in range(n)]
            else:
                out += [b[head + rec * k:head + rec * (k + 1)] for k in range(n)]
        return out

    def groups(self):
        """What the headers and trees of the groups say."""
        used, free, gone = set(), [], []
        for ag in range(self.agcount):
            f, i = (self.at(ag * self.agblocks * self.bs + k * self.ss, 512) for k in (1, 2))
            for root, lv in ((16, 28), (20, 32)):
                free.append(sum(be(r, 4, 4) for r in self.short_tree(ag, be(f, root, 4), be(f, lv, 4), 8, 8)))
            for r in self.short_tree(ag, be(i, 20, 4), be(i, 24, 4), 16, 4):
                used |= {(ag << self.agblklog + self.inopblog) + be(r, 0, 4) + k for k in range(64) if not be(r, 8, 8) >> k & 1}
            for k in range(64):
                n, seen = be(i, 40 + 4 * k, 4), set()
                while n != 0xFFFFFFFF:
                    if n in seen:
                        return "endless"
                    seen.add(n)
                    gone.append((ag, n))
                    n = be(self.inode((ag << self.agblklog + self.inopblog) + n), 96, 4)
        return used, free, gone


def sound_copy(path):
    """The superblock of a later group: the breaks edit the first one."""
    with open(path, "rb") as f:
        first, k = f.read(512), 1
        while True:
            f.seek(k << 12)
            b = f.read(512)
            if len(b) < 512:
                return first
            if b[:4] == b"XFSB" and b[32:48] == first[32:48] and be(b, 84, 4) == k:
                return b
            k += 1


def swapped(core):
    """A logged inode core (host order) as the disk has it."""
    import xfs_disk as xd
    out, bigtime = bytearray(core), len(core) >= 176 and be(core[120:128][::-1], 0, 8) & 8
    for name, (off, size, kind) in xd.INODE.items():
        if kind == "b" and "@" not in name and off + size <= len(core) and name not in ("next_unlinked", "crc", "flushiter", "onlink", "big_anextents", "nrext64_pad", "used_blocks"):
            parts = 2 if name in ("atime", "mtime", "ctime", "crtime") and not bigtime else 1
            for k in range(parts):
                n = size // parts
                out[off + n * k:off + n * (k + 1)] = core[off + n * k:off + n * (k + 1)][::-1]
    if len(core) >= 176 and be(out, 120, 8) & 16:   # large counts: a field of 4 bytes where two smaller ones lie
        out[76:80] = core[76:80][::-1]
    return bytes(out)


def sound(regions, size, end):
    """An item as the driver would take it: each test is one of its own (xfs_buf_item_recover.c, xfs_inode_item_recover.c, xfs_icreate_item.c)."""
    b = regions[0]
    typ, n = struct.unpack_from("<HH", b)
    if typ == 0x123C:
        words = struct.unpack_from("<" + "I" * min(17, be(b[16:20][::-1], 0, 4)), b, 20)
        bits = {32 * k + i for k, w in enumerate(words) for i in range(32) if w >> i & 1}
        blk = struct.unpack_from("<q", b, 8)[0]
        return 0 <= blk * 512 < end and 1 + sum(x - 1 not in bits for x in bits) == n
    if typ == 0x123B:
        f = struct.unpack_from("<I", b, 4)[0]
        return len(regions) > 1 and regions[1][:2] == b"NI" and bin(f & 14).count("1") < 2 and bin(f & 0x1C0).count("1") < 2
    if typ == 0x123F:
        return be(b, 8, 4) > 0
    return True


def apply(f, g, regions, end):
    """One item, without a look at its sense; an item of another type changes no block of its own."""
    b = regions[0]
    typ, _ = struct.unpack_from("<HH", b)
    if typ == 0x123C:
        blk, words = struct.unpack_from("<q", b, 8)[0], struct.unpack_from("<" + "I" * min(17, be(b[16:20][::-1], 0, 4)), b, 20)
        data, last = list(regions[1:]), None
        for x in (32 * k + i for k, w in enumerate(words) for i in range(32) if w >> i & 1):
            if last is None or x != last + 1:
                if not data:
                    return
                now, start = data.pop(0), x
            if blk * 512 + 128 * x < end:
                f.seek(blk * 512 + 128 * x)
                f.write(now[128 * (x - start):128 * (x - start + 1)])
            last = x
    elif typ == 0x123B and len(regions) > 1:
        fields, blk, _, at = struct.unpack_from("<I", b, 4)[0], *struct.unpack_from("<qii", b, 40)
        pos, core, rest = blk * 512 + at, swapped(regions[1]), list(regions[2:])
        f.seek(pos + 96)
        core = core[:96] + f.read(4) + core[100:]
        f.seek(pos)
        f.write(core)
        for bits, where in ((14, len(core)), (0x1C0, len(core) + core[82] * 8)):
            if fields & bits and rest:
                now = rest.pop(0)
                if not fields & bits & 0x108:   # a tree's root is stored in another form
                    f.seek(pos + where)
                    f.write(now)
    elif typ == 0x123F:
        ag, bno, count, size = struct.unpack_from(">IIII", b, 4)
        for k in range(count):
            f.seek((ag * g.agblocks + bno) * g.bs + k * size)
            f.write(b"IN\0\0\x03\2" + bytes(size - 6))


def replays(path):
    """{way: tree} of a dirty log, None of a clean one."""
    import xfs_disk as xd
    try:
        log = xd.Log(xd.Volume(path))
    except xd.Bad:   # a superblock that the common reader refuses, or an external log
        return None
    if log.state != "dirty":
        return None
    out, work = {"none": Reader(path, "logs").tree()}, Path(str(path) + ".replay")
    known = xd.ITEMS
    odd = {x["bno"] for x in log.active if any(o["flags"] & ~0x3F for o in log.ops(x)[0])}   # records with an unknown flag of an operation
    for way in ("stops", "skips", "trusts"):
        subprocess.run(["cp", "--sparse=always", str(path), str(work)], check=True)
        g = Reader(work, "logs")
        with open(work, "r+b") as f:
            for t in log.transactions:
                items, i, whole = [], 1, not odd & t["records"]
                while i < len(t["regions"]):
                    typ, size = struct.unpack_from("<HH", t["regions"][i].ljust(4, b"\0"))
                    rs = t["regions"][i:i + max(size, 1)]
                    good = typ in known and 0 < size == len(rs) and sound(rs, size, g.end)
                    whole &= good
                    if good or way == "trusts" and typ in known:
                        items.append(rs)
                    i += max(size, 1) if typ in known else 1   # what follows an unknown item is looked at for a next one
                if way == "stops" and not whole:
                    break
                for rs in items:
                    try:
                        apply(f, g, rs, g.end)
                    except (struct.error, IndexError, ValueError):
                        pass
        out[way] = Reader(work, "logs").tree()
    work.unlink()
    return out


def common_reader(path):
    """The tree of the common reader (xfs_disk.py by way of wrong-readers.py): attributes, links and times too. It bounds what it reads, and looks at no checksum."""
    import importlib.util
    s = importlib.util.spec_from_file_location("wrong_readers", Path(__file__).with_name("wrong-readers.py"))
    w = importlib.util.module_from_spec(s)
    s.loader.exec_module(w)
    m = w.module()
    try:
        v = m.Volume(str(path))
        return w.tree(m, v, v.sb["rootino"])
    except m.Bad as e:
        return {b"": {"error": str(e)}}


def look(path, undo=None):
    good, words, full = Reader(path, "logs", sound_copy(path)), [], None
    if undo:   # the volume before the edit
        before = Path(str(path) + ".sound")
        subprocess.run(["cp", "--sparse=always", str(path), str(before)], check=True)
        with open(before, "r+b") as f:
            for at, old in json.loads(Path(undo).read_text(encoding="utf-8")):
                f.seek(at)
                f.write(bytes.fromhex(old))
        good, a, b = Reader(before, "logs"), common_reader(before), common_reader(path)
        wrong = [p for p in {*a, *b} if a.get(p) != b.get(p)]
        errors = [b[p]["error"] for p in wrong if "error" in b.get(p, ())]
        keys = sorted({k for p in wrong if p in a and p in b for k in {*a[p], *b[p]} if a[p].get(k) != b[p].get(k)} - {"error"})
        full = "common=" + ("right" if not wrong else f"{len(wrong)} paths differ ({len(errors)} errors{': ' + errors[0][:70] if errors else ''}; {' '.join(keys)})")
    right = good.tree()
    for by in ("logs", "sizes"):
        try:
            seen = Reader(path, by).tree()
        except (ValueError, IndexError, struct.error) as e:
            words.append(f"{by}=fails ({e})")
            continue
        wrong = [p for p in set(right) | set(seen) if right.get(p) != seen.get(p)]
        lost = [p for p in wrong if p not in seen]
        errors = [p for p in wrong if p in seen and seen[p][0].startswith("error")]
        whole = {v for v in right.values() if v[0] == "file"}
        taken = sum(seen.get(p) in whole for p in wrong)   # another file's bytes under this name
        kind = "right" if not wrong else "fails" if len(errors) + len(lost) == len(wrong) else "other"
        words.append(f"{by}={kind}" + (f" {len(wrong)}/{len(right)} ({len(errors)} errors, {len(lost)} not shown, {taken} another file)" if wrong else ""))
    try:
        a = good.groups()
    except (ValueError, IndexError, struct.error):
        a = None
    try:
        b = Reader(path, "sizes").groups()
    except (ValueError, IndexError, struct.error) as e:
        b = f"fails ({e})"
    words += [full] if full else []
    words.append("groups=" + (b if isinstance(b, str) else "right" if a == b else "other"))
    logs = replays(path)
    if logs:
        said, seen = [], []
        for way, tree in logs.items():
            same = next((w for w, u in seen if u == tree), None)
            seen.append((way, tree))
            n = sum(tree.get(p) != logs["none"].get(p) for p in set(tree) | set(logs["none"]))
            said.append(f"{way}={same}" if same else way if way == "none" else f"{way} {n}")
        words.append("replay=[" + " | ".join(said) + "]")
    if undo:
        before.unlink()
    return words, right


def main():
    a = sys.argv[1:]
    sys.path.insert(0, str(ROOT / "tools" / "corpus" / "common"))
    import memlimit  # noqa: F401
    if not a or a[0].startswith("-") and a[0] not in ("--image", "--undo"):
        sys.exit(__doc__)
    if a[0] == "--undo":   # one image with what break-edit.py kept: IMAGE UNDO
        words, right = look(Path(a[1]), a[2])
        print("trusting:", *words, f"| {len(right)} paths")
        return
    if a[0] == "--image":
        for p in a[1:]:
            print(Path(p).name, *look(p)[0])
        return
    import fixturelib as fl
    for slug in a:
        work = Path(f"/root/xfs-wrong/{slug}.dd")
        work.parent.mkdir(exist_ok=True)
        fl.unpack_image(fl.image_dir("xfs") / f"{slug}-img0.vhdx", work)
        words, right = look(work)
        print(slug, *words, f"| {len(right)} paths", flush=True)
        work.unlink()


if __name__ == "__main__":
    main()
