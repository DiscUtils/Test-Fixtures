#!/usr/bin/env python3
"""The field editor of unmounted Btrfs images, in the words of the catalog's records (rules.md section 5).

    btrfsedit.py IMG [IMG...] -- [STRUCTURE FIELD@OFFSET VALUE | insert KEY of TREE VALUE | replace KEY of TREE VALUE | delete KEY of TREE]... [--stale STRUCTURE]... [--data-sums] [--plain]

STRUCTURE  where the bytes lie, found through the chunk map as the images are before the first edit of the command. ` copy N` at its end: only that copy (1 is the first), else every copy.
    super [copy N] [of device D]; array entry N; backup root N        (-N: the slot of the generation N below the current one) the super block (copy 0 is the primary, the default); without a device: every image's
    root block of TREE; block N of level L of TREE; block at LOGICAL
    header|data of KEY of TREE; slot N of block ...                  KEY is (objectid, type, offset), numbers or -N for the ids near 2^64, `*` for the first that fits
    inode of PATH; ref of PATH; extref of PATH; dir item of PATH; dir index of PATH; xattr NAME of PATH; extent at OFFSET of PATH; header of inode of PATH (and so on)
    chunk of LOGICAL|data|metadata|system; stripe N of chunk ...; device item D; device extent of stripe N of chunk ...; block group of LOGICAL|data|metadata|system
    root item of TREE; bytes at OFFSET of PATH; sum at OFFSET of PATH   the data on the disk of a file, from the start of that extent item's data; its checksum entry
    parity P|Q of LOGICAL; device D byte N
TREE       tree N, tree -N, the root tree, the chunk tree, the log root, the log of N. PATH: path /a/b [in N]; `inode NUMBER [in N]` works in its place.
VALUE      in this order, any number: u8|u16|u32|u64 NUMBER, or +N / -N for the value there now and a change; a "text"; hex bytes; `HH x COUNT`; `flip` (one byte, every bit); `from STRUCTURE @OFFSET:LENGTH`; `crc32c from ...`, the checksum of those bytes
insert, replace, delete  an item goes into the leaf where it belongs, gets other bytes of any number, or leaves; the other items' bytes move, its parents' keys do not
Checksums of the tree blocks and super blocks that an edit touches are computed again, but for those named by --stale; --data-sums: also those of data sectors, in the checksum tree.
--plain: nothing is computed. Prints one line per edit. Python 3.10+."""
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import btrfsread as br  # noqa: E402
from btrfsread import Bad, Block, Chunk, Refused, Vol, le, name_hash  # noqa: E402


class Wrong(Exception):
    pass


num = lambda s: int(s, 0) % (1 << 64)  # noqa: E731


class Editor:
    def __init__(self, paths):
        self.v = Vol(paths, strict=False, replay=False)
        try:
            self.v.open()
        except Refused as e:
            self.half = str(e)
        self.logs = None
        self.bytes, self.touched, self.supers, self.sectors, self.skip = {}, set(), set(), set(), set()   # (dev index, byte) overlay as runs in order
        self.runs = []

    # ---- bytes with the edits so far
    def read(self, d, off, n):
        b = bytearray(d.read(off, n) or bytes(n))
        for dd, o, x in self.runs:
            if dd is d and o < off + n and off < o + len(x):
                a, z = max(o, off), min(o + len(x), off + n)
                b[a - off:z - off] = x[a - o:z - o]
        return bytes(b)

    def write(self, d, off, b):
        self.runs.append((d, off, bytes(b)))

    def spots(self, lg, copy=None):
        """[[(device, byte, length)]] per copy of a logical range's start: a function of (offset, length)."""
        def at(off, n):
            out = []
            for c, o, m in self.v.split(lg + off, n):
                ways = c.copies(o)
                for k, (j, p) in enumerate(ways):
                    if copy is None or k + 1 == copy:
                        devid, start, uuid = c.stripes[j]
                        d = self.v.device(devid, uuid)
                        if d is None:
                            raise Wrong(f"device {devid} is not among the images")
                        out.append((k, d, start + p, m, c.start + o - lg - off))
            return out
        return at

    # ---- names
    def tree(self, s):
        v = self.v
        if s == "the chunk tree":
            t = br.Tree(v, 3, None, list(v.chunk_items) + [i for i in v.dev_items])
            t.blocks = v.chunk_blocks
            return t
        if s == "the root tree":
            t = br.Tree(v, 1, None, list(v.root_items))
            t.blocks = v.root_blocks
            return t
        if s == "the log root" or s.startswith("the log of"):
            if self.logs is None:
                import btrfslog
                self.logs = v.log or btrfslog.Log(v)
            if s == "the log root":
                t = br.Tree(v, br.TREELOG, None, list(self.logs.root_items))
                t.blocks = self.logs.root_blocks
                return t
            return self.logs.logs[num(s.split()[-1])]
        m = re.fullmatch(r"tree (-?\w+)", s)
        t = v.tree(num(m[1])) if m else None
        if t is None:
            raise Wrong(f"no tree: {s}")
        return t

    def find(self, t, key):
        want = [None if x.strip() == "*" else num(x) for x in key.strip("()").split(",")]
        hit = next((it for it in t.items if all(w is None or w == k for w, k in zip(want, it.key))), None)
        if hit is None:
            raise Wrong(f"no item {key} in tree {t.id}")
        return hit

    def path(self, s):
        """(tree, inode, parent inode, name, location) of a PATH."""
        m = re.fullmatch(r"(path|inode) (.+?)(?: in ((?:the log of )?-?\w+))?", s)
        if not m:
            raise Wrong(f"no path: {s}")
        t = self.tree(m[3] if m[3] and m[3].startswith("the") else f"tree {m[3] or 5}")
        if m[1] == "inode":
            return t, num(m[2]), None, None
        at, parent, name = 256, None, None
        for part in m[2].strip("/").encode("utf-8", "surrogateescape").split(b"/"):
            if part:
                hit = t.lookup(at, part)
                if hit is None:
                    raise Wrong(f"no {part!r} in {s}")
                parent, name, at = at, part, hit[0][0]
        return t, at, parent, name

    def block_of(self, it):
        return it.leaf.lg, 101 + 25 * it.slot, it.leaf.item(it.slot)[0]

    def chunk(self, s):
        v, kinds = self.v, {"data": br.DATA, "metadata": br.META, "system": br.SYSTEM}
        if s in kinds:
            hit = [it for it in v.chunk_items if le(it.data, 24) & kinds[s]]
        else:
            hit = [it for it in v.chunk_items if it.key[2] <= num(s) < it.key[2] + le(it.data, 0)]
        if not hit:
            raise Wrong(f"no chunk of {s}")
        return min(hit, key=lambda it: it.key[2])

    def item(self, s):
        """(item, offset within its data) of a STRUCTURE that is one item or a record in one."""
        v = self.v
        if m := re.fullmatch(r"(\([^)]*\)) of (.+)", s):
            return self.find(self.tree(m[2]), m[1]), 0
        if m := re.fullmatch(r"stripe (\d+) of chunk of (\w+)", s):
            return self.chunk(m[2]), 48 + 32 * int(m[1])
        if m := re.fullmatch(r"chunk of (\w+)", s):
            return self.chunk(m[1]), 0
        if m := re.fullmatch(r"device item (\d+)", s):
            return self.find(self.tree("the chunk tree"), f"(1,216,{m[1]})"), 0
        if m := re.fullmatch(r"device extent of stripe (\d+) of chunk of (\w+)", s):
            c = Chunk(0, self.chunk(m[2]).data)
            devid, off, _ = c.stripes[int(m[1])]
            return self.find(v.tree(4), f"({devid},204,{off})"), 0
        if m := re.fullmatch(r"block group of (\w+)", s):
            return self.find(v.tree(11) or v.tree(2), f"({self.chunk(m[1]).key[2]},192,*)"), 0
        if m := re.fullmatch(r"root item of tree (-?\w+)", s):
            return self.find(self.tree("the root tree"), f"({m[1]},132,*)"), 0
        m = re.fullmatch(r"(inode|ref|extref|dir item|dir index|xattr (\S+)|extent at (\d+)) of (.+)", s)
        if not m:
            raise Wrong(f"no structure: {s}")
        t, ino, parent, name = self.path(m[4])
        kind = m[1].split()[0]
        if kind == "inode":
            return self.find(t, f"({ino},1,0)"), 0
        if kind == "extent":
            hit = [it for it in t.of(ino, br.EXTENT) if it.key[2] <= int(m[3])]
            if not hit:
                raise Wrong(f"no extent item: {s}")
            return hit[-1], 0
        if kind == "xattr":
            it = t.at.get((ino, br.XATTR, name_hash(m[2].encode())))
            for r in br.dir_records(it.data)[0] if it else ():
                if r[4] == m[2].encode():
                    return it, r[0]
        for it in t.items:
            if kind == "ref" and it.key == (ino, br.REF, parent) or kind == "extref" and it.key[:2] == (ino, br.EXTREF):
                for o, p, _, n, _ in br.ref_records(it.data, kind == "extref")[0]:
                    if n == name and p in (None, parent):
                        return it, o
            if kind == "dir" and it.key[0] == parent and it.key[1] == (br.DIRITEM if "item" in m[1] else br.DIRINDEX):
                for r in br.dir_records(it.data)[0]:
                    if r[4] == name:
                        return it, r[0]
        raise Wrong(f"not there: {s}")

    def block(self, s):
        if m := re.fullmatch(r"root block of (.+)", s):
            return self.tree(m[1]).blocks[0].lg
        if m := re.fullmatch(r"block (\d+) of level (\d+) of (.+)", s):
            return [k for k in self.tree(m[3]).blocks if k.level == int(m[2])][int(m[1])].lg
        if m := re.fullmatch(r"block at (\w+)", s):
            return num(m[1])
        return None

    def file_bytes(self, s, sums):
        m = re.fullmatch(r"(?:bytes|sum) at (\d+) of (.+)", s)
        t, ino, _, _ = self.path(m[2])
        off = int(m[1])
        e = next((e for e in t.extents(ino) if e.type and e.disk and e.off <= off < e.end), None)
        if e is None:
            raise Wrong(f"no data on the disk: {s}")
        lg = e.disk + (off - e.off if e.comp else e.offset + off - e.off)
        if not sums:
            return lg
        w = br.CSUMS[self.v.csum_type][1]
        for it in self.v.tree(7).items:
            if it.key[1] == br.CSUM and it.key[2] <= lg < it.key[2] + len(it.data) // w * self.v.ss:
                return it, (lg - it.key[2]) // self.v.ss * w
        raise Wrong(f"no checksum entry: {s}")

    def place(self, s):
        """(kind, spots function) of a STRUCTURE; kind: ('block', logical), ('super', ...), ('data', logical) or ('raw',)."""
        copy = None
        v = self.v
        if m := re.fullmatch(r"super(?: copy (\d))?(?: of device (\d+))?|(array entry|backup root) (-?\d+)(?: of device (\d+))?", s):
            base, dev = br.COPIES[int(m[1] or 0)], m[2] or m[5]
            devs = [d for d in v.devs if dev is None or d.sb.devid == int(dev)]
            if not devs:
                raise Wrong(f"no device: {s}")
            o = 0
            if m[3] == "backup root":
                k = int(m[4])
                if k < 0:
                    b = devs[0].read(base, 4096)
                    k = next((i for i in range(4) if le(b, 2859 + 168 * i + 8) == le(b, 72) + k), None)
                    if k is None:
                        raise Wrong(f"no such slot: {s}")
                o = 2859 + 168 * k
            elif m[3]:
                o = devs[0].sb.array()[int(m[4])][0]
            for d in devs:
                self.supers.add((d, base))
            return lambda off, n: [(k, d, base + o + off, n, 0) for k, d in enumerate(devs)]
        if m := re.fullmatch(r"device (\d+) byte (\w+)", s):
            d = next(d for d in v.devs if d.sb.devid == int(m[1]))
            return lambda off, n: [(0, d, num(m[2]) + off, n, 0)]
        if m := re.fullmatch(r"parity (P|Q) of (\w+)", s):
            c = v.chunk(num(m[2]))
            row, _, r = c.place(num(m[2]) - c.start)
            devid, start, uuid = c.stripes[(c.data + (m[1] == "Q") + row) % c.num]
            d = v.device(devid, uuid)
            return lambda off, n: [(0, d, start + row * br.K64 + r + off, n, 0)]
        if m := re.fullmatch(r"(.+) copy (\d+)", s):
            s, copy = m[1], int(m[2])
        if s.startswith("bytes at "):
            lg = self.file_bytes(s, False)
            f = self.spots(lg, copy)

            def data(off, n):
                self.sectors.update(range((lg + off) // v.ss, (lg + off + n - 1) // v.ss + 1))
                return f(off, n)
            return data
        if (lg := self.block(s)) is not None:
            base = 0
        elif m := re.fullmatch(r"slot (\d+) of (block .+|root block .+)", s):
            lg = self.block(m[2])
            base = 101 + (33 if v.candidates(lg, 101)[0][1][100] else 25) * int(m[1])
        else:
            head = re.match(r"(header|data) of ", s)
            what = s[head.end():] if head else s
            it, inner = self.file_bytes(what, True) if what.startswith("sum at ") else self.item(what)
            if it.leaf is None:
                raise Wrong(f"an item of no block: {s}")
            lg, h, body = self.block_of(it)
            base = h if head and head[1] == "header" else body + inner
        f = self.spots(lg + base, copy)

        def tree(off, n):
            self.touched.add((lg, copy))
            return f(off, n)
        return tree

    # ---- edits
    def value(self, text, old):
        """The bytes of a VALUE; old(offset, length) reads what is there."""
        out, s = b"", text.strip()
        while s:
            if m := re.match(r"u(8|16|32|64)\s+([+-]?)(0x[0-9A-Fa-f]+|\d+)(?=\s|$)", s):
                w = int(m[1]) // 8
                x = int(m[3], 0)
                if m[2]:
                    x = int.from_bytes(old(len(out), w), "little") + (x if m[2] == "+" else -x)
                out += (x % (1 << 8 * w)).to_bytes(w, "little")
            elif m := re.match(r'a "([^"]*)"', s):
                out += m[1].encode("utf-8", "surrogateescape")
            elif m := re.match(r"from (.+?) @(\d+):(\d+)(?=\s|$)", s):
                _, d, at, _, _ = self.place(m[1])(int(m[2]), int(m[3]))[0]
                out += self.read(d, at, int(m[3]))
            elif m := re.match(r"crc32c from (.+?) @(\d+):(\d+)(?=\s|$)", s):
                _, d, at, _, _ = self.place(m[1])(int(m[2]), int(m[3]))[0]
                out += br.digest(0, self.read(d, at, int(m[3])))[:4]
            elif m := re.match(r"flip(?=\s|$)", s):
                out += bytes([old(len(out), 1)[0] ^ 255])
            elif m := re.match(r"([0-9A-Fa-f]{2})\s+x\s+(\d+)(?=\s|$)", s):
                out += bytes([int(m[1], 16)]) * int(m[2])
            elif m := re.match(r"((?:[0-9A-Fa-f]{2})+)(?=\s|$)", s):
                out += bytes.fromhex(m[1])
            else:
                raise Wrong(f"no value: {s[:60]}")
            s = s[m.end():].lstrip()
        return out

    def edit(self, structure, field, value):
        name, _, off = field.rpartition("@")
        f, off = self.place(structure), int(off, 0)

        def old(o, n):
            k, d, at, m, _ = f(off + o, n)[0]
            return self.read(d, at, m)
        new = self.value(value, old)
        spots = f(off, len(new))
        first = True
        for k, d, at, m, rel in spots:
            was, now = self.read(d, at, m), new[rel:rel + m]
            if first:
                print(f"{structure}: {name}: {was[:16].hex()} -> {now[:16].hex()} ({d.name} {at}, {len(spots)} place(s))")
                if was == now:
                    print(f"note: no change: {structure} {name}", file=sys.stderr)
                first = False
            self.write(d, at, now)

    def whole(self, lg, b, copy=None):
        for k, d, at, m, rel in self.spots(lg, copy)(0, len(b)):
            self.write(d, at, b[rel:rel + m])
        self.touched.add((lg, copy))

    def current(self, lg):
        b = bytearray(self.v.ns)
        for k, d, at, m, rel in self.spots(lg, 1)(0, self.v.ns):
            b[rel:rel + m] = self.read(d, at, m)
        return b

    def rebuild(self, lg, change):
        """The leaf with change(list of (key bytes, data)) applied and its items packed again."""
        b = self.current(lg)
        k = Block(bytes(b), lg)
        its = change([(k.b[101 + 25 * i:118 + 25 * i], k.data(i)) for i in range(k.n)])
        end, body = self.v.ns, bytearray(self.v.ns - 101)
        if sum(25 + len(d) for _, d in its) > len(body):
            raise Wrong(f"no room in the leaf {lg}")
        for i, (key, d) in enumerate(its):
            end -= len(d)
            body[25 * i:25 * i + 25] = key + struct.pack("<II", end - 101, len(d))
            body[end - 101:end - 101 + len(d)] = d
        b[96:100] = struct.pack("<I", len(its))
        b[101:] = body
        self.whole(lg, bytes(b))

    @staticmethod
    def kb(key):
        a, t, o = (num(x) for x in key.strip("()").split(","))
        return struct.pack("<QBQ", a, t, o)

    def insert(self, key, tree, data):
        order = lambda b: struct.unpack("<QBQ", b)  # noqa: E731
        k, t = self.kb(key), self.tree(tree)
        leaf = None
        for x in (x for x in t.blocks if x.level == 0):
            if leaf is None or x.n and x.key(0) <= order(k):
                leaf = x
        self.rebuild(leaf.lg, lambda its: sorted(its + [(k, data)], key=lambda x: order(x[0])))
        print(f"insert {key}: {len(data)} bytes into the leaf {leaf.lg}")

    def delete(self, key, tree):
        it = self.find(self.tree(tree), key)
        k = struct.pack("<QBQ", *it.key)
        self.rebuild(it.leaf.lg, lambda its: [x for x in its if x[0] != k])
        print(f"delete {it.key} from the leaf {it.leaf.lg}")

    def replace(self, key, tree, text):
        it = self.find(self.tree(tree), key)
        lg, _, body = self.block_of(it)
        k, data = struct.pack("<QBQ", *it.key), self.value(text, lambda o, n: bytes(self.current(lg)[body + o:body + o + n]))
        self.rebuild(lg, lambda its: [(x, data if x == k else d) for x, d in its])
        print(f"replace {it.key} in the leaf {lg}: {len(it.data)} -> {len(data)} bytes")

    def finish(self, stale, data_sums, plain):
        v = self.v
        if plain:
            return
        if data_sums and self.sectors:
            w = br.CSUMS[v.csum_type][1]
            items = [it for it in v.tree(7).items if it.key[1] == br.CSUM]
            for s in sorted(self.sectors):
                a = s * v.ss
                k, d, at, m, _ = self.spots(a, 1)(0, v.ss)[0]
                for it in items:
                    if it.key[2] <= a < it.key[2] + len(it.data) // w * v.ss:
                        lg, _, body = self.block_of(it)
                        o = body + (a - it.key[2]) // v.ss * w
                        for _, dd, p, _, _ in self.spots(lg)(o, w):
                            self.write(dd, p, br.digest(v.csum_type, self.read(d, at, v.ss)))
                        self.touched.add((lg, None))
        left = {self.block(s) for s in stale if not s.startswith("super")}
        for s in stale:
            if not s.startswith("super") and self.block(s) is None:
                left.add(self.item(s)[0].leaf.lg)
        w = br.CSUMS.get(v.csum_type, (0, 4))[1]
        for lg, copy in self.touched:
            if lg in left:
                continue
            parts = {}
            for k, d, at, m, rel in self.spots(lg, copy)(0, v.ns):
                parts.setdefault(k, []).append((rel, d, at, m))
            for ps in parts.values():
                ps.sort(key=lambda x: x[0])
                b = b"".join(self.read(d, at, m) for _, d, at, m in ps)
                self.write(ps[0][1], ps[0][2], br.digest(v.csum_type, b[32:]))
        if not any(s.startswith("super") for s in stale):
            for d, base in self.supers:
                b = self.read(d, base, 4096)
                kind = le(b, 196, 2) if le(b, 196, 2) in br.CSUMS else d.sb.csum_type
                self.write(d, base, br.digest(kind, b[32:]).ljust(32, b"\0"))

    def save(self):
        done = {}
        for d, off, b in self.runs:
            fd = done.setdefault(d.path, None) or os.open(d.path, os.O_RDWR | getattr(os, "O_BINARY", 0))
            done[d.path] = fd
            os.pwrite(fd, b, off)
        for fd in done.values():
            os.close(fd)


def main():
    a = sys.argv[1:]
    if "--" not in a:
        print(__doc__)
        return 2
    imgs, a = a[:a.index("--")], a[a.index("--") + 1:]
    e, stale, sums, plain = Editor(imgs), [], False, False
    try:
        while a:
            x = a.pop(0)
            if x == "--stale":
                stale.append(a.pop(0))
            elif x == "--data-sums":
                sums = True
            elif x == "--plain":
                plain = True
            elif m := re.fullmatch(r"insert (\([^)]*\)) of (.+)", x):
                e.insert(m[1], m[2], e.value(a.pop(0), lambda o, n: bytes(n)))
            elif m := re.fullmatch(r"replace (\([^)]*\)) of (.+)", x):
                e.replace(m[1], m[2], a.pop(0))
            elif m := re.fullmatch(r"delete (\([^)]*\)) of (.+)", x):
                e.delete(m[1], m[2])
            else:
                e.edit(x, a.pop(0), a.pop(0))
        e.finish(stale, sums, plain)
    except (Wrong, Bad, Refused, IndexError) as x:
        print(f"btrfsedit: {type(x).__name__}: {x}", file=sys.stderr)
        return 1
    e.save()
    return 0


if __name__ == "__main__":
    sys.exit(main())
