"""The log trees of a volume and their replay in memory, in the order and with the effects of linux v7.3 fs/btrfs/tree-log.c (catalog/btrfs/traces/reader-kernel-log.md).

Log(vol).apply() changes the items of the subvolume trees that vol holds and gives the log's checksums (`sums`); `logs` is {subvolume: Tree}, also for the tally.
A step that Linux ends the mount for raises Refused. faults(vol) checks the two rules of the log. Imported, not run."""
import struct

import btrfsread as br
from btrfsread import (CSUM, CSUMOBJ, DIRINDEX, DIRITEM, DLOGINDEX, EXTENT, EXTREF, INODE, M64, ORPHAN, ORPHANS, REF, ROOT, TREELOG, XATTR, Bad, Block, Extent, Inode, Item, Refused,
                       Tree, dir_records, le, name_hash, ref_records)


def dir_record(loc, trans, kind, name, value=b""):
    return struct.pack("<QBQQHHB", *loc, trans, len(value), len(name), kind) + name + value


class Log:
    def __init__(self, v):
        self.v, self.logs, self.sums, self.skipped, self.steps = v, {}, [], [], 0
        self.root_items, self.root_blocks, self.blocks = [], [], {}
        s = v.sb
        try:
            k = v.block(s.log_root, s.log_root_level, s.generation + 1, None, None, True)
        except Bad as e:
            v.fault("log-root-unsound", str(e))
            raise Refused("log-root-unsound", f"log root: {e}") from None
        self.level = k.level
        try:
            for it in v.walk(s.log_root, s.log_root_level, s.generation + 1, None, visit=self.root_blocks.append):
                self.root_items.append(it)
            for it in self.root_items:
                if it.key[:2] == (TREELOG, ROOT):
                    r = br.RootItem(*it.key[::2], it.data)
                    t = Tree(v, TREELOG, r, [])
                    t.items = list(v.walk(r.bytenr, r.level, r.generation, None, visit=t.blocks.append))
                    t.index()
                    self.logs[it.key[2]] = t
        except Bad as e:
            raise Refused(e.rule, f"log tree: {e}") from None
        w = br.CSUMS[v.csum_type][1]
        for t in self.logs.values():
            self.sums += [(it.key[2], len(it.data) // w, it.data) for it in t.items if it.key[:2] == (CSUMOBJ, CSUM)]

    # ---- items of a subvolume tree in memory
    def put(self, t, key, data):
        it = t.at.get(key)
        if it:
            it.data = data
        else:
            t.at[key] = it = Item(key, data, None, -1)
            t.obj.setdefault(key[0], []).append(it)
            t.obj[key[0]].sort(key=lambda x: x.key)

    def cut(self, t, key):
        it = t.at.pop(key, None)
        if it:
            t.obj[key[0]].remove(it)

    def resize(self, t, ino, by):
        b = bytearray(t.get(ino, INODE, 0))
        struct.pack_into("<Q", b, 16, max(le(b, 16) + by, 0))
        self.put(t, (ino, INODE, 0), bytes(b))

    def drop_record(self, t, key, name):
        """One name of a DIR_ITEM or XATTR_ITEM gone. Whether it was there."""
        it = t.at.get(key)
        if not it:
            return False
        keep, hit = b"", False
        for o, loc, tr, k, n, val, _, _ in dir_records(it.data)[0]:
            if n == name and not hit:
                hit = True
            else:
                keep += dir_record(loc, tr, k, n, val)
        if hit:
            self.put(t, key, keep) if keep else self.cut(t, key)
        return hit

    def names_of(self, t, ino):
        """[(parent, index, name, key)] of an inode's references."""
        out = []
        for it in t.of(ino, REF):
            out += [(it.key[2], x, n, it.key) for _, _, x, n, _ in ref_records(it.data)[0]]
        for it in t.of(ino, EXTREF):
            out += [(p, x, n, it.key) for _, p, x, n, _ in ref_records(it.data, True)[0]]
        return out

    def unlink(self, t, parent, ino, name):
        """btrfs_unlink_inode: the two entries and the reference; the folder shrinks."""
        for p, x, n, key in self.names_of(t, ino):
            if (p, n) == (parent, name):
                it, ext = t.at[key], key[1] == EXTREF
                keep = b""
                for _, q, y, m, _ in ref_records(it.data, ext)[0]:
                    if not ((q if ext else key[2]) == parent and m == name):
                        keep += (struct.pack("<QQH", q, y, len(m)) if ext else struct.pack("<QH", y, len(m))) + m
                self.put(t, key, keep) if keep else self.cut(t, key)
                self.cut(t, (parent, DIRINDEX, x))
                break
        self.drop_record(t, (parent, DIRITEM, name_hash(name)), name)
        self.resize(t, parent, -2 * len(name))
        self.fix.add(ino)

    def link(self, t, parent, ino, name, index, kind, ref=True):
        """btrfs_add_link: both entries and the reference."""
        rec = dir_record((ino, INODE, 0), self.trans, kind, name)
        key = (parent, DIRITEM, name_hash(name))
        self.put(t, key, (t.get(*key) or b"") + rec)
        self.put(t, (parent, DIRINDEX, index), rec)
        if ref:
            k = (ino, REF, parent)
            self.put(t, k, (t.get(*k) or b"") + struct.pack("<QH", index, len(name)) + name)
        self.resize(t, parent, 2 * len(name))

    def drop_extents(self, t, ino, a, b):
        for it in list(t.of(ino, EXTENT)):
            e = Extent(it.key[2], it.data)
            end = e.end if e.type else e.off + (e.ram + self.v.ss - 1) // self.v.ss * self.v.ss
            if end <= a or e.off >= b:
                continue
            self.cut(t, it.key)
            if e.type == 0:
                continue
            for lo, hi in ((e.off, a), (b, end)):
                if lo < hi:
                    d = bytearray(it.data)
                    struct.pack_into("<QQ", d, 37, e.offset + lo - e.off, hi - lo)
                    self.put(t, (ino, EXTENT, lo), bytes(d))

    # ---- the stages
    def apply(self):
        self.trans = self.v.sb.generation + 1
        work = []
        for sub in sorted(self.logs, reverse=True):
            r = self.v.root(sub)
            if r is None or not r.refs:
                self.skipped.append(sub)
                continue
            try:
                work.append((sub, self.logs[sub], self.v.tree(sub)))
            except Bad as e:
                raise Refused(e.rule, f"replay: tree {sub}: {e}") from None
        self.fixes = {sub: set() for sub, _, _ in work}
        for stage in (self.inodes, self.entries, self.rest):
            for sub, log, t in work:
                self.fix = self.fixes[sub]
                stage(log, t)
                if stage == self.rest:
                    self.counts(t)
        for _, _, t in work:
            t.items = sorted(t.at.values(), key=lambda x: x.key)
            t.index()

    def live(self, log):
        """(inode number, items) of the logged inodes with links, in key order."""
        for ino in sorted(log.obj):
            b = log.get(ino, INODE, 0)
            if b is not None and Inode(b).nlink:
                yield ino, log.obj[ino]

    def ranges(self, log, t, ino):
        """replay_dir_deletes: the entries in a logged range that the log does not have."""
        its = log.of(ino, DLOGINDEX)
        at, found = 0, []
        while True:
            it = next((x for x in reversed(its) if x.key[2] <= at), None)
            if it is None or le(it.data, 0) < at:
                it = next((x for x in its if x.key[2] > at), None)
            if it is None:
                break
            lo, hi = it.key[2], le(it.data, 0)
            found.append((max(at, lo), hi))
            if hi == M64:
                break
            if hi + 1 <= at or len(found) > 1 << 16:
                raise Refused("log-range-end", "the ranges of a logged folder come round")
            at = hi + 1
        for it in list(t.of(ino, DIRINDEX)):
            if any(lo <= it.key[2] <= hi for lo, hi in found):
                r = dir_records(it.data)[0][0]
                b = log.get(ino, DIRINDEX, it.key[2])
                if b is None or not any(x[4] == r[4] for x in dir_records(b)[0]):
                    if r[1][1] == INODE:
                        self.unlink(t, ino, r[1][0], r[4])
                        self.cut(t, it.key)

    def inodes(self, log, t):
        for ino, _ in self.live(log):
            b, old = log.get(ino, INODE, 0), t.get(ino, INODE, 0)
            n = Inode(b)
            have = {r[4] for it in log.of(ino, XATTR) for r in dir_records(it.data)[0]}
            for it in list(t.of(ino, XATTR)):
                for r in dir_records(it.data)[0]:
                    if r[4] not in have:
                        self.drop_record(t, it.key, r[4])
            if n.kind == "dir" and old:
                self.ranges(log, t, ino)
                old = t.get(ino, INODE, 0)
            d = bytearray(b)
            if old is None:
                struct.pack_into("<Q", d, 24, 0)
                if n.kind == "dir":
                    struct.pack_into("<Q", d, 16, 0)
                if not n.generation:
                    struct.pack_into("<Q", d, 0, self.trans)
            elif not n.generation:
                d = bytearray(old)
                if n.kind == "file" and n.size:
                    struct.pack_into("<Q", d, 16, n.size)
            else:
                d[24:32] = old[24:32]
                if n.kind == "dir":
                    d[16:24] = old[16:24]
            self.put(t, (ino, INODE, 0), bytes(d))
            if n.kind == "file":
                ss = self.v.ss
                self.drop_extents(t, ino, (Inode(bytes(d)).size + ss - 1) // ss * ss, 1 << 64)
            self.fix.add(ino)

    def entries(self, log, t):
        for ino, _ in self.live(log):
            for it in log.of(ino, DIRINDEX):
                r = dir_records(it.data)[0][0]
                child, kind, name, x = r[1][0], r[3], r[4], it.key[2]
                if r[1][1] != INODE:
                    continue
                is_there = t.get(child, INODE, 0) is not None
                hit = next((q for q in dir_records(t.get(ino, DIRITEM, name_hash(name)) or b"")[0] if q[4] == name), None)
                b = t.get(ino, DIRINDEX, x)
                at = next((q for q in dir_records(b)[0] if q[4] == name), None) if b else None
                match = [q is not None and q[1][0] == child and q[3] == kind for q in (hit, at)]
                if all(match):
                    continue
                for q, good in ((hit, match[0]), (at, match[1])):
                    if q is not None and not good and is_there and q[1][1] == INODE:
                        self.unlink(t, ino, q[1][0], name)
                if (ino, name) in {(p, n) for p, _, n, _ in self.names_of(log, child)}:
                    continue
                if is_there and not any(q[4] == name for q in dir_records(t.get(ino, DIRITEM, name_hash(name)) or b"")[0]):
                    self.link(t, ino, child, name, x, kind)
                    if kind & 127 != 2:
                        self.fix.add(child)

    def rest(self, log, t):
        for ino, its in self.live(log):
            for it in its:
                typ = it.key[1]
                if typ == XATTR:
                    self.put(t, it.key, it.data)
                elif typ in (REF, EXTREF):
                    self.refs(log, t, ino, it)
                elif typ == EXTENT:
                    self.extent(t, ino, it)

    def refs(self, log, t, ino, it):
        ext = it.key[1] == EXTREF
        recs = [(p if ext else it.key[2], x, n) for _, p, x, n, _ in ref_records(it.data, ext)[0]]
        logged = {(p, n) for p, _, n, _ in self.names_of(log, ino)}
        kind = {v: k for k, v in br.KINDS.items()}.get(t.inode(ino).kind, 1)
        for p, x, name in recs:
            if p == ino:
                continue
            if t.get(p, INODE, 0) is None:
                if ext:
                    continue
                return
            a, b = t.lookup(p, name), t.get(p, DIRINDEX, x)
            if a and a[0][0] == ino and b and any(r[4] == name and r[1][0] == ino for r in dir_records(b)[0]):
                continue
            for q, _, n, _ in self.names_of(t, ino):
                if q == p and (q, n) not in logged:
                    self.unlink(t, p, ino, n)
            if b:
                for r in dir_records(b)[0]:
                    if r[4] == name:
                        self.unlink(t, p, r[1][0], name)
            if hit := t.lookup(p, name):
                self.unlink(t, p, hit[0][0], name)
            self.link(t, p, ino, name, x, kind, ref=False)
        if old := t.get(*it.key):
            now = {(p, n) for p, _, n in recs}
            for _, q, _, n, _ in ref_records(old, ext)[0]:
                if (q if ext else it.key[2], n) not in now:
                    self.unlink(t, q if ext else it.key[2], ino, n)
        self.put(t, it.key, it.data)

    def extent(self, t, ino, it):
        e, ss = Extent(it.key[2], it.data), self.v.ss
        if e.type and t.get(*it.key) == it.data:
            return
        if e.type == 0:
            self.drop_extents(t, ino, e.off, (e.off + e.ram + ss - 1) // ss * ss)
        else:
            self.drop_extents(t, ino, e.off, e.off + e.len)
            if e.disk == 0 and self.v.sb.incompat_flags >> 9 & 1:
                return
        self.put(t, it.key, it.data)

    def counts(self, t):
        todo = sorted(self.fix)
        while todo:
            ino = todo.pop(0)
            b = t.get(ino, INODE, 0)
            if b is None:
                continue
            n, before = len(self.names_of(t, ino)), set(self.fix)
            d = bytearray(b)
            struct.pack_into("<I", d, 40, n)
            self.put(t, (ino, INODE, 0), bytes(d))
            if n == 0:
                if Inode(b).kind == "dir":
                    self.empty(t, ino)
                self.put(t, (ORPHANS, ORPHAN, ino), b"")
            todo += sorted(self.fix - before)

    def empty(self, t, ino):
        for it in list(t.of(ino, DIRINDEX)):
            r = dir_records(it.data)[0][0]
            if r[1][1] == INODE:
                self.unlink(t, ino, r[1][0], r[4])


def faults(v):
    """[(rule, text)] of log-root-unsound and log-range-end, each once; the logs that can be read stay in v.log."""
    out, s = [], v.sb
    try:
        b = [b for _, b in v.candidates(s.log_root, v.ns)]
    except Bad as e:
        return [("address-in-no-chunk", f"log root: {e}")]
    good = [x for x in b if Block(x, s.log_root).gen == s.generation + 1 and x[100] == s.log_root_level
            and br.digest(v.csum_type, x[32:]) == x[:br.CSUMS[v.csum_type][1]]]
    if not good:
        out.append(("log-root-unsound", f"the log root {s.log_root} of level {s.log_root_level}: no sound block of generation {s.generation + 1}"))
    try:
        v.log = Log(v)
    except Refused as e:
        v.notes.append(str(e))
        return out
    for sub, t in v.log.logs.items():
        for it in t.items:
            if it.key[1] == DLOGINDEX and le(it.data, 0) < it.key[2]:
                out.append(("log-range-end", f"log of {sub}: the range {it.key} ends at {le(it.data, 0)}"))
    return out
