#!/usr/bin/env python3
"""The right reader of ReiserFS 3 volumes, from the raw bytes, and beside it the wrong ones: Vol(paths, wrong="TAIL-003") makes the mistake that the record of that case
describes and no other (`w ==` in the code; the number of a case is unique within its area). Without `wrong` it does what the driver in Linux 6.12 does (fs/reiserfs), or an older
one for what 6.12 refuses, and replays the log in memory only.

    reiserread.py [--wrong AREA-NNN] [--no-replay] [--sha] IMAGE [LOG-DISK]    the volume and a line per object

Python 3.9+, standard library only."""
import bisect
import hashlib
import json
import stat
import struct
import sys

SD, IND, DRCT, DIR, ANY = 0, 1, 2, 3, 15                       # item types, in the order of keys
OLD_TYPES = {0: SD, 500: DIR, 0xffffffff: DRCT, 0xfffffffe: IND}
MAGICS = (b"ReIsErFs", b"ReIsEr2Fs", b"ReIsEr3Fs")
DESC = b"ReIsErLB"
PRIV = b".reiserfs_priv"
ROOT = (1, 2)
KINDS = {stat.S_IFREG: "file", stat.S_IFDIR: "dir", stat.S_IFLNK: "symlink", stat.S_IFCHR: "char", stat.S_IFBLK: "block", stat.S_IFIFO: "fifo", stat.S_IFSOCK: "socket"}
XATTR_MAGIC = 0x52465841
M32 = 0xffffffff


class Refused(Exception):
    """The volume cannot be opened."""


class Bad(Exception):
    """One object, or a part of the tree, cannot be read."""


class Hang(Exception):
    """A wrong reader goes round for ever."""


# ---- hashes of names (linux:fs/reiserfs/hashes.c)

def signed(c):
    return c - 256 if c > 127 else c


def r5(name, conv=signed):
    a = 0
    for c in name:
        c = conv(c)
        a = (a + (c << 4) + (c >> 4)) * 11 & M32
    return a


def rupasov(name, fill=True):
    n = len(name)
    a = 0
    for i, c in enumerate(name):
        a += (signed(c) - 48) * 10 ** (n - 1 - i)
    if fill:
        for i in range(max(n, 40), 256):
            a += i
    return a << 7 & M32


def tea(name, conv=signed):
    k = (0x9464a485, 0x542e1a94, 0x3e846bff, 0xb75bcfc3)
    h0, h1 = k[0], k[1]
    n = len(name)
    pad = n | n << 8
    pad = (pad | pad << 16) & M32
    m = [conv(c) & M32 for c in name]
    at = 0

    def word(i):
        return (m[i] | m[i + 1] << 8 | m[i + 2] << 16 | m[i + 3] << 24) & M32

    def core(rounds, a, b, c, d):
        nonlocal h0, h1
        b0, b1, s = h0, h1, 0
        for _ in range(rounds):
            s = s + 0x9E3779B9 & M32
            b0 = b0 + (((b1 << 4) + a & M32) ^ (b1 + s & M32) ^ ((b1 >> 5) + b & M32)) & M32
            b1 = b1 + (((b0 << 4) + c & M32) ^ (b0 + s & M32) ^ ((b0 >> 5) + d & M32)) & M32
        h0, h1 = h0 + b0 & M32, h1 + b1 & M32
    while n - at >= 16:
        core(6, *(word(at + i) for i in (0, 4, 8, 12)))
        at += 16
    left = n - at                                              # the last word is filled up with the length, and so are those behind it
    words = [word(at + 4 * i) for i in range(left // 4)]
    last = pad
    for c in m[at + 4 * (left // 4):]:
        last = (last << 8 | c) & M32
    words += [last] + [pad] * 3
    core(10, *words[:4])
    return h0 ^ h1


HASHES = {1: tea, 2: rupasov, 3: r5}
HASH_NAMES = {1: "tea", 2: "rupasov", 3: "r5"}


def hash_value(h, name):
    v = h(name) & 0x7fffff80
    return v or 128


def attribute_sum(data):
    """The sum over an attribute value as x86 stores it: 32-bit words, the carry added at the other end."""
    data = data + bytes(-len(data) % 4)
    s = sum(struct.unpack(f"<{len(data) // 4}I", data))
    return s % M32 or (M32 if s else 0)


def folded(s):
    s = (s & 0xffff) + (s >> 16)
    return (s & 0xffff) + (s >> 16)


# ---- structures

class Item:
    __slots__ = ("block", "index", "key", "version", "free", "length", "loc", "body", "raw", "last")

    @property
    def id(self):
        return self.key[:2]

    @property
    def off(self):
        return self.key[2]

    @property
    def type(self):
        return self.key[3]


class Entry:
    __slots__ = ("offset", "key", "loc", "state", "name", "raw", "item", "index")


class Obj:
    """An object by its stat data."""
    def __init__(self, item):
        self.item, self.id, self.attrs, self.old, self.blocks, self.first_direct = item, item.id, 0, False, None, None
        self.rdev = 0


def old_key(raw):
    d, o, off, u = struct.unpack("<4I", raw)
    return d, o, off, OLD_TYPES.get(u, ANY)


def new_key(raw):
    d, o, v = struct.unpack("<IIQ", raw)
    t = v >> 60
    return d, o, v & (1 << 60) - 1, t if t <= DIR else ANY


def any_key(raw):
    """A key of an internal node, which carries no version: the top four bits tell (reiserfs.h le_key_version)."""
    return old_key(raw) if raw[15] >> 4 in (0, 15) else new_key(raw)


class Vol:
    def __init__(self, paths, replay=True, wrong=None):
        self.files = [open(p, "rb") for p in ([paths] if isinstance(paths, str) else paths)]
        self.replay, self.w = replay, wrong
        self.over, self.nodes, self.replayed, self.log = {}, {}, 0, {}
        self.f = self.files[0]
        self.size = self.f.seek(0, 2)
        self.used, self.folders = set(), {}
        self.by_id = None

    # ---- the superblock

    def raw(self, at, n, f=None):
        f = f or self.f
        f.seek(at)
        return f.read(n)

    def super_at(self, at):
        sb = self.raw(at, 512)
        return sb if len(sb) == 512 and sb[52:60] in tuple(m[:8] for m in MAGICS) else None

    def find_super(self):
        """(place, bytes). The driver looks at 8 KiB first, then at 64 KiB (super.c reiserfs_fill_super)."""
        w = self.w
        places = {"SUPER-001": (8192,), "SUPER-009": (65536,), "SUPER-010": (65536, 8192)}.get(w, (8192, 65536))
        for at in places:
            sb = self.super_at(at)
            if sb:
                return at, sb
        if w == "SUPER-008":
            return 65536, self.raw(65536, 512)
        if w == "SUPER-011":
            for at in range(0, self.size, 4096):
                sb = self.super_at(at)
                if sb:
                    return at, sb
        raise Refused("no magic at byte 8192 or 65536")

    def parse_super(self, sb):
        w = self.w
        s = {}
        (s["block_count"], s["free_blocks"], s["root"], s["log_first"], s["log_dev"], s["log_size"], s["trans_max"], s["log_magic"], s["max_batch"], s["commit_age"], s["trans_age"],
         s["bs"], s["oid_max"], s["oid_cur"], s["umount"]) = struct.unpack_from("<11I4H", sb, 0)
        s["magic"] = sb[52:62]
        s["fs_state"], s["hash"], s["height"], s["bitmaps"], s["version"], s["reserved"] = struct.unpack_from("<HIHHHH", sb, 62)
        m = s["magic"]
        kind = next((x for x in MAGICS if m.startswith(x)), None)
        if kind == b"ReIsErFs" and w == "SUPER-002" or kind == b"ReIsEr3Fs" and w == "SUPER-003" or w == "SUPER-007" and m.rstrip(b"\0") not in MAGICS:
            raise Refused(f"magic {m!r}")
        if kind == b"ReIsErFs":
            new = False
        elif kind == b"ReIsEr2Fs":
            new = s["version"] == 2 if w == "SUPER-006" else True
        elif kind == b"ReIsEr3Fs":
            if s["version"] not in (0, 2) and w != "SUPER-005":
                raise Refused(f"magic ReIsEr3Fs with version {s['version']}")
            new = s["version"] == 2 or w in ("SUPER-004", "SUPER-005")
        else:
            new = True
        s["new"] = new
        s["label"] = s["uuid"] = None
        s["generation"], s["flags"] = struct.unpack_from("<II", sb, 76) if new else (0, 0)
        if new or w == "SUPER-023":
            s["uuid"] = sb[84:100].hex() if any(sb[84:100]) else None
            s["label"] = (sb[100:204] if w == "SUPER-024" else sb[100:116]).split(b"\0")[0]
        return s

    def open(self):
        w = self.w
        self.at, sb = self.find_super()
        self.sb_raw = sb
        self.s = s = self.parse_super(sb)
        self.bs = bs = 4096 if w == "SUPER-012" else s["bs"]
        if bs not in (512, 1024, 2048, 4096, 8192) or bs == 512 and w == "SUPER-013" or bs == 8192 and w == "SUPER-014":
            raise Refused(f"block size {bs}")
        if s["root"] == M32:
            raise Refused("an unfinished rebuild of the tree")
        if w == "SUPER-020" and s["umount"] != 1:
            raise Refused("not cleanly unmounted")
        if self.replay and w not in ("JOURNAL-011",):
            self.replay_log()
        if self.over and w != "JOURNAL-012":                   # the log may hold the superblock itself
            b = self.over.get(self.at // bs)
            if b:
                self.sb_raw = b[self.at % bs:][:512]
                self.s = s = self.parse_super(self.sb_raw)
        if s["hash"] > 3 and w != "SUPER-022":
            raise Refused(f"hash code {s['hash']}")
        if s["root"] == 0 and w != "SUPER-018":
            raise Refused("root block 0: an unfinished rebuild of the tree")
        if s["block_count"] * s["bs"] > self.size and w not in ("SUPER-016", "SUPER-008", "SUPER-011"):
            raise Refused("the volume is larger than its disk")
        root = self.stat(ROOT)
        self.hash = HASHES.get(s["hash"]) or (r5 if w in ("SUPER-021", "SUPER-022") else self.guess_hash(root))
        if w == "NAME-007":
            self.hash = lambda n: r5(n, int)
        elif w == "NAME-008":
            self.hash = lambda n: tea(n, int)
        elif w == "NAME-009":
            self.hash = lambda n: rupasov(n, False)
        self.priv = None
        for e in self.entries(root):
            if e.name == PRIV:
                self.priv = e.key
        if w == "XATTR-016" and not self.priv:
            raise Refused("no folder for attributes")
        return self

    def guess_hash(self, root):
        """super.c find_hash_out: the function that gives the offset of an entry of the root."""
        for e in self.entries(root):
            if e.name not in (b".", b".."):
                fit = [h for h in (r5, tea, rupasov) if hash_value(h, e.name) == e.offset & 0x7fffff80]
                if len(fit) == 1:
                    return fit[0]
        return r5

    # ---- blocks and the log

    def block(self, n):
        if n in self.over:
            return self.over[n]
        if n >= self.s["block_count"] and self.w not in ("SUPER-008", "SUPER-011", "SUPER-012"):
            raise Bad(f"block {n} is past the end of the volume")
        at = n * self.bs & M32 if self.w == "SUPER-017" else n * self.bs
        b = self.raw(at, self.bs)
        if len(b) < self.bs:
            if self.w == "SUPER-016":
                return b + bytes(self.bs - len(b))
            raise Bad(f"block {n} is past the end of the image")
        return b

    def log_place(self):
        """(file, first block, length), or None for a log that is elsewhere and not given."""
        s, w = self.s, self.w
        first, size = s["log_first"], s["log_size"]
        outside = s["log_dev"] != 0 if w == "JOURNAL-006" else s["log_dev"] != 0 or first == 0
        if outside:
            return (self.files[1], first, size) if len(self.files) > 1 and w != "JOURNAL-004" else None
        if w == "JOURNAL-002":
            size = 8192
        if w == "JOURNAL-003":
            first = 65536 // self.bs + 2
        return self.f, first, size

    def replay_log(self):
        """journal.c journal_read. self.log tells what was there; self.over holds the blocks that the replay writes."""
        s, w, bs = self.s, self.w, self.bs
        place = self.log_place()
        self.log = log = {"outside": place is None or place[0] is not self.f, "transactions": [], "found": []}
        if place is None:
            if w in ("JOURNAL-004", "JOURNAL-005"):
                return
            raise Refused("the log is on a disk that is not given")
        f, first, size = place
        half = (bs - 24) // 4

        def rd(n):
            b = self.raw((first + n) * bs, bs, f)
            return b if len(b) == bs else bytes(bs)
        head = rd(size)
        last, start, mount = struct.unpack_from("<III", head)
        params = struct.unpack_from("<8I", head, 12)
        log.update(header=(last, start, mount), params=params, size=size, first=first)
        if (s["magic"].startswith(b"ReIsEr3Fs") or log["outside"]) and params[4] != s["log_magic"] and w not in ("JOURNAL-007", "JOURNAL-002", "JOURNAL-003", "JOURNAL-006") and any(head[:44]):
            raise Refused("the log has another magic than the superblock: it belongs to another volume")
        most = params[3] if w == "JOURNAL-008" else s["trans_max"] or 1024 * bs // 4096
        if w == "JOURNAL-001" and size & size - 1 or w == "JOURNAL-021" and s["umount"] != 2:
            return
        if last == 0 and w in ("JOURNAL-002", "JOURNAL-003", "JOURNAL-006", "JOURNAL-022"):
            return

        def desc(n):
            b = rd(n)
            t, length, m = struct.unpack_from("<III", b)
            return (t, length, m, b) if b[bs - 12:bs - 4] == DESC and 0 < length <= most else None

        def whole(n, d):
            if w == "JOURNAL-015":
                return True
            if w == "JOURNAL-017" and n + d[1] + 1 >= size:
                return False
            return struct.unpack_from("<II", rd((n + d[1] + 1) % size)) == d[:2]
        found, n = [], 0                                       # every transaction of the log, by place
        while n < size:
            d = desc(n)
            if d and whole(n, d):
                found.append((n, d))
                n += 1 if w == "JOURNAL-020" else d[1] + 2
            else:
                n += 1
        log["found"] = [(at, d[0], d[1], d[2]) for at, d in found]
        todo = []
        if w in ("JOURNAL-013", "JOURNAL-020"):
            todo = sorted(found, key=lambda x: x[1][0])
            if w == "JOURNAL-020":
                todo = [x for x in todo if x[1][0] > last and x[1][2] == mount]
        else:
            if last > 0 and start < size:
                at, oldest, newest = start, last + 1, mount
            elif found:
                at, d = found[0] if w == "JOURNAL-023" else min(found, key=lambda x: x[1][0])
                oldest, newest = d[0], max(x[1][2] for x in found)
            else:
                return
            begin, want = at, None
            while True:
                d = desc(at)
                if not d or d[0] < oldest or d[2] != newest and w != "JOURNAL-014" or not whole(at, d) or w == "JOURNAL-024" and want not in (None, d[0]):
                    break
                todo.append((at, d))
                want = d[0] + 1
                at = (at + d[1] + 2) % size
                if at == begin:
                    break
        seen = set()
        for at, (t, length, m, b) in todo:
            commit = rd((at + length + 1) % size)
            targets = []
            for i in range(length):
                if w == "JOURNAL-018" and bs != 4096:
                    r = struct.unpack_from("<I", b, 12 + 4 * i)[0] if 16 + 4 * i <= bs else 0
                else:
                    r = struct.unpack_from("<I", b, 12 + 4 * i)[0] if i < half else struct.unpack_from("<I", commit, 8 + 4 * (i - half))[0]
                if r > s["block_count"] or not log["outside"] and first <= r <= first + size:
                    if w in ("JOURNAL-018", "JOURNAL-020", "JOURNAL-013", "JOURNAL-015"):
                        continue
                    raise Refused(f"transaction {t} writes to block {r}")
                targets.append(r)
                new = rd((at + 1 + i) % size)
                if w == "JOURNAL-019" and not self.meta(r, new) or w == "JOURNAL-016" and r in seen:
                    continue
                seen.add(r)
                self.over[r] = new
            log["transactions"].append({"at": at, "id": t, "length": length, "mount": m, "targets": targets})
        self.replayed = len(todo)

    def meta(self, n, b):
        """Whether a logged block looks like one of the tree, the superblock or a bitmap block."""
        level, nr, free = struct.unpack_from("<HHH", b)
        return n == self.at // self.bs or n % (8 * self.bs) == 0 or n == self.at // self.bs + 1 or 1 <= level <= 6 and 0 < nr < self.bs // 24 and free < self.bs

    # ---- the tree

    def node(self, n, level):
        """A leaf as a list of items, an internal node as (keys, children). linux:fs/reiserfs/stree.c is_leaf, is_internal."""
        got = self.nodes.get((n, level))
        if got is None:
            try:
                got = self.parse_node(n, level)
            except Bad as e:
                got = e
            if len(self.nodes) > 60000:
                self.nodes.clear()
            self.nodes[n, level] = got
        if isinstance(got, Bad):
            raise got
        return got

    def parse_node(self, n, level):
        b, bs, w = self.block(n), self.bs, self.w
        real, nr, free = struct.unpack_from("<HHH", b)
        below = w == "TREE-002" and level == self.s["height"] - 2   # the root, and below it leaves
        if w in ("TREE-014", "SUPER-018") or w == "TREE-001" and level == self.s["height"] - 1 or below:
            pass
        elif real != level:
            if w == "TREE-019" and not any(b):
                return []
            raise Bad(f"block {n} has level {real}, not {level}")
        if w == "TREE-014":
            level = real
        if level == 1 and w != "TREE-001" or below or w == "TREE-001" and level == 1 and self.s["height"] > 2:
            return self.parse_leaf(n, b, nr)
        if 24 + nr * 16 + (nr + 1) * 8 > bs:
            raise Bad(f"block {n} counts {nr} keys")
        form = {"TREE-005": new_key, "TREE-006": new_key if self.s["new"] else old_key}.get(w, any_key)
        keys = [form(b[24 + 16 * i:40 + 16 * i]) for i in range(nr)]
        if w == "TREE-020":
            keys = [tuple(x - (1 << 32) if x >> 31 and i < 2 else x for i, x in enumerate(k)) for k in keys]
        at = 24 + nr * 16
        return keys, [struct.unpack_from("<I", b, at + 8 * i)[0] for i in range(nr + 1)]

    def parse_leaf(self, n, b, nr):
        bs, w, out, end = self.bs, self.w, [], self.bs
        if 24 + nr * 24 > bs:
            raise Bad(f"leaf {n} counts {nr} items")
        for i in range(nr):
            h = b[24 + 24 * i:48 + 24 * i]
            x = Item()
            x.block, x.index, x.raw = n, i, h
            x.free, x.length, x.loc, x.version = struct.unpack_from("<4H", h, 16)
            if w == "TAIL-005" and not self.s["new"]:
                x.loc -= x.loc % 8
            new = x.version != 0
            if w == "TREE-007":
                new = x.version == 1
            elif w == "TREE-006":
                new = self.s["new"]
            elif w == "SUPER-004" and self.s["magic"].startswith(b"ReIsEr3Fs"):
                new = True
            x.key = (new_key if new else old_key)(h[:16])
            if x.loc < 24 + 24 * nr or x.loc + x.length > end or x.loc + x.length != end and w != "TAIL-005":
                raise Bad(f"item {i} of leaf {n} lies at {x.loc}, {x.length} bytes long")
            if x.type == ANY and w not in ("TREE-012", "TREE-006", "TREE-007", "SUPER-004"):
                raise Bad(f"item {i} of leaf {n} has no known type")
            if x.type == DIR and x.free * (24 if w == "DIR-010" else 16) > x.length:
                raise Bad(f"item {i} of leaf {n} counts {x.free} entries in {x.length} bytes")
            x.body = b[x.loc:x.loc + x.length]
            x.last = i == nr - 1
            if w == "SYMLINK-004":
                x.raw = (h, b, x.loc)
            end = x.loc
            out.append(x)
        return out

    def search(self, key):
        """(leaf's items, the delimiting key right of it, its parent) by the keys of the internal nodes."""
        w = self.w
        n, level, right, steps, above = self.s["root"], self.s["height"] - 1, None, 0, None
        if w == "TREE-020":
            key = tuple(x - (1 << 32) if x >> 31 and i < 2 else x for i, x in enumerate(key))
        if not 1 <= level <= 8 and w not in ("SUPER-018", "SUPER-008", "SUPER-012"):
            raise Bad(f"tree height {level + 1}")
        while True:
            x = self.node(n, level)
            if isinstance(x, list):
                return x, right, above
            keys, kids = x
            i = (bisect.bisect_left if w == "TREE-003" else bisect.bisect_right)(keys, key)
            if i < len(keys):
                right = keys[i]
            above, n = n, kids[i]
            level -= 1
            steps += 1
            if steps > 1000:
                raise Hang("the tree leads back to itself")
            if level < 1 and w != "TREE-014":
                raise Bad("the tree is deeper than its height")

    def items(self, d, o):
        """The items of one object, its stat data first."""
        w = self.w
        key, parent = (d, o, 0, 0), None
        n = 0
        while True:
            leaf, right, above = self.search(key)
            parent = parent or above
            for x in leaf:
                if x.key[:2] == (d, o) and x.key >= key:
                    yield x
                elif x.key[:2] > (d, o) and w != "TAIL-005":
                    return
            n += 1
            if w == "TREE-004" or right is None:
                return
            if w == "TREE-011":                                # the key that older drivers wrote into the head of a leaf
                right = any_key(self.block(leaf[0].block)[8:24]) if leaf else right
            if tuple(v & M32 for v in right[:2]) != (d, o) or right <= key:
                return
            key = right

    def leaves(self):
        """Every leaf of the tree from left to right; one that is bad is the exception itself."""
        def go(n, level, seen):
            try:
                x = self.node(n, level)
            except Bad as e:
                yield e
                return
            if isinstance(x, list):
                yield x
                return
            for k in x[1]:
                if k in seen:
                    yield Bad(f"block {k} leads back to itself")
                else:
                    yield from go(k, level - 1, seen | {k})
        return go(self.s["root"], self.s["height"] - 1, {self.s["root"]})

    # ---- objects

    def stat(self, key):
        w = self.w
        if w == "TREE-008":
            if self.by_id is None:
                self.by_id = {}
                for leaf in self.leaves():
                    for x in leaf if isinstance(leaf, list) else ():
                        if x.type == SD:
                            self.by_id.setdefault(x.key[1], x.id)
            key = self.by_id.get(key[1], key)
        first = next(iter(self.items(*key)), None)
        if first is None or first.type != SD:
            raise Bad(f"no stat data for {key[0]} {key[1]}")
        o, b = Obj(first), first.body
        new = first.version != 0
        if w == "STAT-001":
            new, b = True, b + bytes(44)
        elif w == "STAT-003":
            new, b = self.s["new"], b + bytes(44)
        elif w == "TREE-007":
            new = first.version == 1
        o.old = not new
        if new:
            if len(b) < 44:
                raise Bad(f"stat data of {len(b)} bytes")
            o.mode, o.attrs, o.nlink, o.size, o.uid, o.gid, o.atime, o.mtime, o.ctime, o.blocks, word = struct.unpack_from("<HHIQ7I", b)
        else:
            if len(b) < 32:
                raise Bad(f"stat data of {len(b)} bytes")
            o.mode, o.nlink, o.uid, o.gid, o.size, o.atime, o.mtime, o.ctime, word, o.first_direct = struct.unpack_from("<4H6I", b)
            if w == "STAT-008":
                o.nlink, o.uid, o.gid = struct.unpack_from("<3h", b, 2)
            o.blocks = word
        o.kind = KINDS.get(o.mode & 0o170000)
        if o.kind is None:
            if w == "STAT-010":
                o.kind = "file"
            else:
                raise Bad(f"mode {o.mode:o} names no type")
        device = o.kind in ("char", "block")
        if device or w == "SPECIAL-003" and new:
            o.rdev = word if new or w != "SPECIAL-002" else 0
        o.generation = word if new and (not device or w == "XATTR-002") else o.id[0]
        if w == "SPECIAL-004" and o.kind not in ("dir", "symlink"):
            o.kind = "file"
        if w == "STAT-011" and o.old and o.first_direct == 1 and o.kind == "file":
            o.kind = "symlink"
        if w == "STAT-002":
            o.uid, o.gid = o.uid & 0xffff, o.gid & 0xffff
        if w == "STAT-004":
            o.atime, o.mtime, o.ctime = (t - (1 << 32) if t >> 31 else t for t in (o.atime, o.mtime, o.ctime))
        if w == "FILE-009":
            o.size &= M32
        if w == "STAT-012":
            o.mode &= 0o170777
        o.attributes = o.attrs if self.s["flags"] & 1 or w == "STAT-007" else 0
        if w == "STAT-006":
            o.attributes = 0
        return o

    def entries(self, obj, lookup=False):
        """The entries of a folder in the order of the tree, the hidden ones too when `lookup` does not say otherwise."""
        w, left = self.w, obj.size
        for n, x in enumerate(y for y in self.items(*obj.id) if y.type == DIR):
            if w == "DIR-001" and n:
                return
            end, b = x.length, x.body
            heads = [struct.unpack_from("<IIIHH", b, 16 * i) for i in range(x.free)]
            for i, (off, d, o, loc, state) in enumerate(heads):
                before = end
                end = loc
                if w == "DIR-002" and i < 2:
                    continue
                if w == "DIR-003":
                    before = heads[i + 1][3] if i + 1 < len(heads) else x.length
                elif w == "DIR-009" and x.version == 0 and not self.s["new"] or w == "DIR-011" and self.s["new"]:
                    loc, before = loc & ~7, -(-before // 8) * 8
                elif w == "NAME-001":
                    before = len(b)
                elif loc > before or loc < 16 * x.free:
                    raise Bad(f"entry {i} of a folder has its name at {loc}")
                e = Entry()
                e.raw = b[loc:before]
                e.name = e.raw if w == "NAME-002" or w == "DIR-012" and obj.old else e.raw.rstrip(b"\0") if w == "NAME-003" else e.raw.split(b"\0")[0]
                e.offset, e.key, e.loc, e.state, e.item, e.index = off, (d, o), loc, state, x, i
                if not (state == 4 if w == "DIR-005" else state & 4 or w == "DIR-004"):
                    continue
                if len(e.name) > {"NAME-004": 254, "NAME-005": 255}.get(w, 1 << 16):
                    continue
                if w == "STAT-009":
                    left -= 16 + len(e.raw)
                    if left < 0:
                        return
                if w == "NAME-016":
                    e.name = e.name.strip().replace(b"\\", b"/").replace(b":", b"/")
                yield e

    def look(self, obj, name):
        """namei.c reiserfs_find_entry: the entry of a name, by its hash, from the highest generation number down."""
        w = self.w
        if obj.id not in self.folders:
            if len(self.folders) > 3:
                self.folders.clear()
            every, by = list(self.entries(obj, True)), {}
            for e in every:
                by.setdefault(e.offset & 0x7fffff80, []).append(e)
            self.folders[obj.id] = every, by
        every, by = self.folders[obj.id]
        if name in (b".", b"..") and w != "DIR-018":
            return next((e for e in every if e.offset == len(name)), None)
        h = self.hash(name) & 0x7fffff80
        h = h or (0 if w == "NAME-010" else 128)
        run = [e for e in by.get(h, []) if e.offset > 2]
        if w == "NAME-015":
            return next((e for e in every if e.name.lower() == name.lower()), None)
        if w == "NAME-011":
            return run[0] if run else None
        if w == "NAME-012" and run:
            run = [e for e in run if e.item is run[-1].item]
        if w == "NAME-013":
            run = run[:next((i for i, e in enumerate(run) if e.offset & 127 != i), len(run))]
        if w != "DIR-017":
            run.reverse()
        return next((e for e in run if e.name == name), None)

    def extents(self, obj):
        """[(offset, length, block or bytes)] of a file or a link target, in order, without the holes."""
        w, bs, out, size = self.w, self.bs, [], obj.size
        cover = 1 << 62 if w == "FILE-001" or w == "FILE-008" and False else size
        body = [x for x in self.items(*obj.id) if x.type in (IND, DRCT) or x.type == ANY and w in ("TREE-012", "TREE-006", "TREE-007", "SUPER-004", "SUPER-012")]
        if w == "FILE-004" and not body and obj.kind == "file":
            leaf = self.search((*obj.id, 0, 0))[0]
            body = [x for x in leaf if x.key > (*obj.id, 1 << 60, 9) and x.type in (IND, DRCT)][:1]
            cover = 1 << 62
        if w == "TREE-012":
            body = [x for x in body if x.type != ANY]
        elif obj.kind == "symlink":
            if w == "SYMLINK-002":
                body = [x for x in body if x.type == DRCT and x.version == 0]
            elif w == "SYMLINK-005":
                body = [x for x in body if x.version != 0]
            elif w == "SYMLINK-006":
                body = body[:1]
        if w == "SYMLINK-001":
            body = [x for x in body if x.type == IND or x.free == 0xffff]
        if w == "TAIL-001" or w == "TAIL-002" and any(x.type == IND for x in body):
            body = [x for x in body if x.type == IND]
        tail, nth, at = 0, 0, 0
        for x in body:
            start = x.off - 1
            if w == "FILE-007":
                start = at
            if x.type == IND:
                if w == "FILE-002" and nth:
                    break
                if w == "FILE-003":
                    start = nth * ((bs - 48) // 4) * bs
                nth += 1
                if w == "TAIL-006" and size < bs:
                    out.append((0, min(size, x.length), x.body))
                    continue
                n = x.length // 4
                if x.version == 0 and start + n * bs > 1 << 32 and size > start and w != "FILE-010":
                    raise Bad("an item of a 3.5 file reaches past 4 GiB")
                for i, p in enumerate(struct.unpack_from(f"<{n}I", x.body)):
                    o = start + i * bs
                    if w in ("FILE-010", "FILE-009"):
                        o &= M32
                    if o >= cover:
                        if w in ("FILE-010", "FILE-009"):
                            continue
                        break
                    if p or w == "FILE-005":
                        out.append((o, bs if w in ("FILE-001", "FILE-008") else min(bs, cover - o), p))
                at = start + n * bs
            else:
                if w == "TAIL-003" and tail:
                    break
                tail += 1
                if w == "FILE-009":
                    start &= M32
                if start < cover:
                    b = x.body if w in ("TAIL-004", "SYMLINK-003", "FILE-001") else x.body[:cover - start]
                    out.append((start, len(b), b))
                at = start + x.length
        if w == "FILE-006" and at < size:
            raise Bad("the file has fewer items than its size says")
        return out

    def length(self, obj, ext):
        """The bytes that a reader returns: the size in the stat data."""
        end = max((o + n for o, n, _ in ext), default=0)
        if self.w in ("FILE-001", "FILE-008", "TAIL-004", "SYMLINK-003", "FILE-004"):
            return max(end, obj.size)
        if self.w in ("FILE-002", "TAIL-003", "FILE-007", "SYMLINK-006", "TREE-004", "TREE-012", "TREE-011", "TAIL-001", "TAIL-002") and ext:
            return min(end, obj.size)
        return obj.size

    def pieces(self, obj):
        for o, n, x in self.extents(obj):
            yield o, x if isinstance(x, bytes) else self.block(x)[:n]

    def read(self, obj, limit=1 << 26):
        """The content, holes as zeros; small objects only."""
        ext = self.extents(obj)
        n = self.length(obj, ext)
        if n > limit:
            raise Bad(f"{n} bytes to be read at once")
        out = bytearray(n)
        for o, m, x in ext:
            b = x if isinstance(x, bytes) else self.block(x)[:m]
            out[o:o + len(b)] = b
        return bytes(out[:max(n, 0)])

    def signature(self, obj, sha=False):
        """(length, digest): equal for equal content; over the pieces of 64 KiB that are not zero, or with `sha` the SHA-256 of all bytes."""
        ext = self.extents(obj)
        size = self.length(obj, ext)
        h, zero = hashlib.sha256(), bytes(65536)
        now, buf, done = None, None, 0

        def flush():
            nonlocal done
            if now is None:
                return
            b = bytes(buf[:max(0, min(65536, size - now * 65536))])
            if sha:
                gap = now * 65536 - done
                while gap > 0:
                    h.update(zero[:min(gap, 65536)])
                    gap -= 65536
                h.update(b)
                done = now * 65536 + len(b)
            elif b.strip(b"\0"):
                h.update(struct.pack("<Q", now) + b)
        for o, n, x in sorted(ext, key=lambda e: e[0]) if self.w in ("FILE-010", "FILE-009") else ext:
            b = x if isinstance(x, bytes) else self.block(x)[:n]
            while b:
                c, at = divmod(o, 65536)
                if c != now:
                    flush()
                    now, buf = c, bytearray(65536)
                k = min(len(b), 65536 - at)
                buf[at:at + k] = b[:k]
                o, b = o + k, b[k:]
        flush()
        if sha:
            while done < size:
                k = min(65536, size - done)
                h.update(zero[:k])
                done += k
        return size, h.hexdigest()

    def target(self, obj):
        b = self.read(obj, 1 << 20)
        if self.w == "SYMLINK-004":                            # as a string, from the item on
            x = next(y for y in self.items(*obj.id) if y.type == DRCT)
            _, whole, loc = x.raw
            b = whole[loc:].split(b"\0")[0]
        elif self.w == "SYMLINK-007":
            b = b[:1024]
        elif self.w != "SYMLINK-003":
            b = b.split(b"\0")[0]
        return b

    def resolve(self, folder, path, depth=0):
        """The object that a path leads to, links followed."""
        if depth > 40:
            raise (Hang if self.w == "SYMLINK-008" else Bad)("too many links")
        obj = self.stat(ROOT) if path.startswith(b"/") else folder
        for name in path.split(b"/"):
            if not name:
                continue
            if obj.kind != "dir":
                raise Bad("a part of the path is no folder")
            e = self.look(obj, name)
            if e is None:
                raise Bad("not found")
            if e.key == (0, 1):
                continue
            here, obj = obj, self.stat(e.key)
            if obj.kind == "symlink":
                obj = self.resolve(here, self.target(obj), depth + 1)
        return obj

    # ---- attributes

    def xattrs(self, obj):
        """{name: value, a list for an ACL, or Bad}. linux:fs/reiserfs/xattr.c, xattr_acl.c"""
        w, out = self.w, {}
        if not self.priv or obj.item.version == 0 or w == "XATTR-003" and obj.id == ROOT or w == "XATTR-004" and obj.kind not in ("file", "dir"):
            return out
        e = self.look(self.stat(self.priv), b"xattrs")
        if e is None:
            return out
        folder = self.stat(e.key)
        name = (b"%x.%x" if w == "XATTR-001" else b"%X.%X") % (obj.id[1], obj.generation)
        if w == "XATTR-013":
            e = next((x for x in self.entries(folder) if x.name.split(b".")[0] == b"%X" % obj.id[1]), None)
        else:
            e = self.look(folder, name)
        if e is None:
            return out
        folder = self.stat(e.key)
        for e in self.entries(folder):
            if e.name in (b".", b".."):
                continue
            n = e.name
            if w == "XATTR-017" and not n.startswith(b"user."):
                continue
            try:
                v = self.value(self.stat(e.key))
                if n in (b"system.posix_acl_access", b"system.posix_acl_default"):
                    if n.endswith(b"default") and w == "ACL-003":
                        continue
                    v = self.acl(v)
                    if v is None:
                        continue
                if w == "XATTR-006" and v == b"":
                    continue
            except Bad as x:
                v = x
            out[n] = v
        return out

    def value(self, f):
        w = self.w
        b = self.read(f)
        if w == "XATTR-007":
            b = b[:self.bs]
        if len(b) < 8:
            raise (Hang if w == "XATTR-011" else Bad)(f"an attribute file of {len(b)} bytes")
        magic, h = struct.unpack_from("<II", b)
        if magic != XATTR_MAGIC:
            raise Bad("an attribute value without its magic")
        v = b[8:]
        s = attribute_sum(v)
        good = {"XATTR-008": (folded(s),), "XATTR-009": (s,), "XATTR-010": (h,), "XATTR-007": (h,)}.get(w, (s, folded(s)))
        if h not in good:
            raise Bad(f"the sum of an attribute value is {h:08x}, not {s:08x}")
        return b if w == "XATTR-005" else v

    def acl(self, v):
        """[(tag, rights, id or None)], None for none."""
        w = self.w
        if len(v) < 4:
            return None if not v else self.fail("an ACL of less than 4 bytes")
        if struct.unpack_from("<I", v)[0] != 1 and w != "ACL-005":
            self.fail("the version of an ACL")
        n = len(v) - 4
        if w == "ACL-002" and n < 16:
            self.fail("the length of an ACL")
        if n % 4 if n < 16 else (n - 16) % 8:
            self.fail("the length of an ACL")
        if not n:
            return [] if w == "ACL-004" else None
        out, at = [], 4
        while at < len(v):
            tag, perm = struct.unpack_from("<HH", v, at)
            long = tag in (2, 8) or w == "ACL-001"
            if tag not in (1, 2, 4, 8, 16, 32) and w not in ("ACL-006", "ACL-001"):
                self.fail("the tag of an ACL entry")
            at += 4
            if long:
                if at + 4 > len(v):
                    self.fail("an ACL that is cut")
                out.append((tag, perm, struct.unpack_from("<I", v, at)[0]))
                at += 4
            else:
                out.append((tag, perm, None))
        return out

    @staticmethod
    def fail(why):
        raise Bad(why)

    # ---- the listing

    def line(self, path, obj, folder=None, sha=False):
        w = self.w
        x = {"path": path, "type": obj.kind, "mode": obj.mode & 0o7777, "uid": obj.uid, "gid": obj.gid, "nlink": obj.nlink, "size": obj.size, "times": (obj.atime, obj.mtime, obj.ctime),
             "attributes": obj.attributes, "key": obj.id}
        if obj.rdev or obj.kind in ("char", "block"):
            d = obj.rdev
            x["rdev"] = (d >> 8, d & 255) if w == "SPECIAL-001" or obj.old else (d >> 8 & 0xfff, d & 255 | d >> 12 & 0xfff00)
        try:
            if obj.kind == "file":
                x["size"], x["content"] = self.signature(obj, sha)
            elif obj.kind == "symlink":
                x["target"] = self.target(obj)
                try:
                    x["leads_to"] = self.resolve(folder, x["target"], 1).id if folder else None
                except Bad as e:
                    x["leads_to"] = str(e)
        except Bad as e:
            x["error"] = str(e)
        try:
            x["xattrs"] = self.xattrs(obj)
            acl = x["xattrs"].get(b"system.posix_acl_access")
            if w == "ACL-004" and acl == []:
                x["mode"] &= 0o7000
            if w == "ACL-007" and isinstance(acl, list):
                by = {t: p for t, p, i in acl if t not in (2, 8)}
                x["mode"] = x["mode"] & 0o7000 | by.get(1, 0) << 6 | by.get(16, by.get(4, 0)) << 3 | by.get(32, 0)
        except Bad as e:
            x["xattrs"] = {"*": e}
        return x

    def walk(self, sha=False):
        """A dict per name of the volume, the root first."""
        w = self.w
        if w in ("TREE-009", "TREE-010"):
            yield from self.from_tree()
        root = self.stat(ROOT)
        todo = [(b"/", root, {ROOT})]
        yield self.line(b"/", root, root, sha)
        while todo:
            path, obj, above = todo.pop()
            names = []
            try:
                for e in self.entries(obj):
                    names.append(e)
                if w == "DIR-008":
                    for e in names:
                        self.stat(e.key)
            except Bad as x:
                yield {"path": path, "type": "dir", "error": f"listing: {x}"}
            if w == "DIR-018" and self.look(obj, b"..") is None:
                yield {"path": path + b"/..", "type": None, "error": "not found"}
            if w != "NAME-014" and any(b"/" in e.name for e in names):   # the kernel stops the listing there
                yield {"path": path, "type": "dir", "error": "listing: a name with a slash in it"}
                names = names[:next(i for i, e in enumerate(names) if b"/" in e.name)]
            for e in names:
                name = e.name
                if name in (b".", b"..") or e.key == self.priv and path == b"/" and w != "XATTR-014" or w == "XATTR-015" and name == PRIV:
                    continue
                at = (path if path != b"/" else b"") + b"/" + name
                if w == "NAME-006":
                    at = at.decode("utf-8", "replace").encode()
                if w == "NAME-014" and b"/" in name:
                    parts = []
                    for p in at.split(b"/"):
                        parts = parts[:-1] if p == b".." else parts + [p]
                    at = b"/".join(parts)
                try:
                    found = self.look(obj, name) if w != "NAME-016" else e
                    if found is None:
                        raise Bad("not found")
                    key = (obj.id[1], found.key[1]) if w == "DIR-006" else found.key
                    o = self.stat(key)
                    if w == "DIR-007":
                        if key in self.used:
                            continue
                        self.used.add(key)
                except Bad as x:
                    yield {"path": at, "type": None, "error": str(x)}
                    continue
                if o.kind == "dir":
                    if o.id in above:
                        yield {"path": at, "type": "dir", "error": "the folder leads back to itself"}
                        continue
                    if w == "STAT-005" and obj.nlink == 1:
                        continue
                    todo.append((at, o, above | {o.id}))
                yield self.line(at, o, obj, sha)

    def from_tree(self):
        """What a reader lists that goes by the items and not by the names."""
        named = {ROOT, self.priv}
        heads = {}
        for leaf in self.leaves():
            for x in leaf if isinstance(leaf, list) else ():
                heads.setdefault(x.id, x)
                if x.type == DIR:
                    for i in range(x.free):
                        named.add(struct.unpack_from("<II", x.body, 16 * i + 4))
        for k, x in heads.items():
            if k not in named and (self.w == "TREE-009") == (x.type != SD):
                yield {"path": b"/#%d" % k[1], "type": "file", "key": k}


def shown(x):
    """A line for print and comparison."""
    def text(v):
        if isinstance(v, bytes):
            return v.decode("utf-8", "backslashreplace") if v.isascii() else "".join(chr(c) if 32 <= c < 127 else f"\\x{c:02x}" for c in v)
        if isinstance(v, Exception):
            return {"error": str(v)}
        if isinstance(v, dict):
            return {text(k): text(y) for k, y in v.items()}
        return [text(y) for y in v] if isinstance(v, (list, tuple)) else v
    return text(x)


def listing(paths, wrong=None, replay=True, sha=False, limit=200000):
    """{"volume": ..., "lines": [...]}, or what stopped it: the whole of what a reader gives its user."""
    try:
        v = Vol(paths, replay, wrong).open()
    except Refused as e:
        return {"refused": str(e), "lines": []}
    except (Bad, Hang) as e:
        return {"refused": f"{type(e).__name__}: {e}", "lines": []}
    except (struct.error, IndexError, RecursionError, ValueError, OverflowError) as e:
        if not wrong:
            raise
        return {"refused": f"crash: {type(e).__name__}", "lines": []}
    lines, stop = [], None
    try:
        for x in v.walk(sha):
            lines.append(shown(x))
            if len(lines) >= limit:
                raise Hang("no end of the listing")
    except Hang as e:
        stop = f"hangs: {e}"
    except (struct.error, IndexError, RecursionError, ValueError, OverflowError) as e:
        if not wrong:
            raise
        stop = f"crash: {type(e).__name__}"
    return {"volume": {"label": shown(v.s["label"]), "uuid": v.s["uuid"], "replayed": v.replayed}, "lines": lines, **({"stop": stop} if stop else {})}


if __name__ == "__main__":
    a = sys.argv[1:]
    wrong = a.pop(a.index("--wrong") + 1) if "--wrong" in a else None
    flags = {x for x in a if x.startswith("--")}
    r = listing([x for x in a if not x.startswith("--")], wrong, "--no-replay" not in flags, "--sha" in flags)
    lines = r.pop("lines")
    print(json.dumps(r, ensure_ascii=False))
    for x in lines:
        print(json.dumps(x, ensure_ascii=False))
