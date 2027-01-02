#!/usr/bin/env python3
"""The field editor of an unmounted ReiserFS image, in the words of the records (catalog/reiser3/rules.md section 5). Nothing on the disk has a checksum but the values of
attributes, and that one is left as it is.

    reiserfsedit.py IMAGE [LOG-DISK] -- EDIT [; EDIT]...        `;` is a word of its own. All places are found before the first byte is written
An EDIT is PLACE FIELD VALUE, or PLACE @OFFSET VALUE for bytes at an offset:
    super                                   the superblock: any name of SUPER below
    stat PATH                               the stat data: mode nlink size uid gid mtime attrs word
    head PATH KIND N                        the item head of item N (from 1) of a kind (stat indirect direct directory): k_dir_id k_objectid k_offset (the 8 bytes of offset and
                                            type of a 3.6 key, the 4 of the offset in a 3.5 one) ih_free_space ih_item_len ih_item_location ih_version
    body PATH KIND N                        the item's bytes: @OFFSET only
    entry PATH N                            entry head N of a folder, from 1: deh_offset deh_dir_id deh_objectid deh_location deh_state
    name PATH N                             the bytes of that entry's name: @OFFSET only
    delim PATH KIND N                       the delimiting key that repeats the key of that item: k_offset
    value PATH ATTRIBUTE                    the first block or item of the file that holds the attribute: h_magic h_hash, @OFFSET
    vstat PATH ATTRIBUTE                    the stat data of that file, as `stat`
    desc N | commit N                       description or commit block of the N-th waiting transaction, from 1: j_trans_id j_len j_mount_id (desc only)
    loghead                                 the journal header: last_flush first_unflushed mount_id first_block
    block NUMBER                            a block: @OFFSET
    oidmap                                  the object-id map: second (the first free id) @OFFSET
An EDIT can also be one of these, which change several places:
    cut PATH OFFSET                         the image ends before the block that holds that byte of a file
    join-log FIRST LAST LENGTH              the waiting transactions FIRST to LAST become one of LENGTH blocks: the newest copy of each target, those logged once first, and blocks that none of
                                            them logs, as they lie at home, to fill it up
    renumber FIRST LAST N                   the numbers of these waiting transactions go up by N
    old-layout                              a clean 3.5 volume gets the layout of before 3.5.12: the superblock in block 2, the bitmap in block 3, the log from block 4 on
    pad-names PATH NAME,NAME...             these names of a folder that lies in one leaf with its stat data are padded with zeros to a multiple of 8
VALUE: a number (0x...), +N or -N against what is there, hex:BYTES, zero:COUNT, fill:BYTE:COUNT, id:PATH (the object id of PATH), free (one more than the largest object id in the tree), count+N (the block count), copy:root (the root block's bytes)
PLACE can also be `leaf PATH` (the leaf with the stat data) and `lastchild` (the block that the root's last child pointer names).
Prints a line for each edit: byte place, bytes before and after. Exit 1 when a place is not found. Python 3.9+."""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reiserread as rr  # noqa: E402

SUPER = {"s_block_count": (0, 4), "s_free_blocks": (4, 4), "s_root_block": (8, 4), "jp_journal_1st_block": (12, 4), "jp_journal_dev": (16, 4), "jp_journal_size": (20, 4),
         "s_blocksize": (44, 2), "s_umount_state": (50, 2), "s_magic": (52, 10), "s_fs_state": (62, 2), "s_hash_function_code": (64, 4), "s_tree_height": (68, 2), "s_version": (72, 2),
         "s_flags": (80, 4)}
NEW_STAT = {"mode": (0, 2), "attrs": (2, 2), "nlink": (4, 4), "size": (8, 8), "uid": (16, 4), "gid": (20, 4), "mtime": (28, 4), "word": (40, 4)}
OLD_STAT = {"mode": (0, 2), "nlink": (2, 2), "uid": (4, 2), "gid": (6, 2), "size": (8, 4), "mtime": (16, 4), "word": (24, 4)}
HEAD = {"k_dir_id": (0, 4), "k_objectid": (4, 4), "ih_free_space": (16, 2), "ih_item_len": (18, 2), "ih_item_location": (20, 2), "ih_version": (22, 2)}
ENTRY = {"deh_offset": (0, 4), "deh_dir_id": (4, 4), "deh_objectid": (8, 4), "deh_location": (12, 2), "deh_state": (14, 2)}
LOG = {"j_trans_id": (0, 4), "j_len": (4, 4), "j_mount_id": (8, 4)}
LOGHEAD = {"last_flush": (0, 4), "first_unflushed": (4, 4), "mount_id": (8, 4), "first_block": (12, 4)}
KINDS = {"stat": rr.SD, "indirect": rr.IND, "direct": rr.DRCT, "directory": rr.DIR}


class Editor:
    def __init__(self, paths):
        self.v = rr.Vol(paths).open()
        self.paths = paths

    def obj(self, path):
        return self.v.resolve(self.v.stat(rr.ROOT), path.encode("utf-8", "surrogateescape")) if path != "/" else self.v.stat(rr.ROOT)

    def own(self, path):
        """The object of a name, a link not followed."""
        b = path.encode("utf-8", "surrogateescape")
        if b == b"/":
            return self.v.stat(rr.ROOT)
        folder, name = b.rsplit(b"/", 1)
        e = self.v.look(self.v.resolve(self.v.stat(rr.ROOT), folder + b"/"), name)
        if e is None:
            raise rr.Bad(f"no {path}")
        return self.v.stat(e.key)

    def item(self, obj, kind, n):
        if int(n) < 1:
            raise rr.Bad("items count from 1")
        return [x for x in self.v.items(*obj.id) if x.type == KINDS[kind]][int(n) - 1]

    def attribute(self, path, name):
        v, o = self.v, self.own(path)
        folder = v.stat(v.look(v.stat(v.priv), b"xattrs").key)
        folder = v.stat(v.look(folder, b"%X.%X" % (o.id[1], o.generation)).key)
        return v.stat(v.look(folder, name.encode()).key)

    def waiting(self, n, commit=False):
        t = self.v.log["transactions"][int(n) - 1]
        size = self.v.log["size"]
        return self.v.log["first"] + (t["at"] + (t["length"] + 1 if commit else 0)) % size

    def place(self, w):
        """(byte place, {field: (offset, size)}, words used)"""
        v, bs = self.v, self.v.bs
        k = w[0]
        if k == "super":
            return v.at, SUPER, 1
        if k == "oidmap":
            return v.at + (204 if v.s["new"] else 76), {"second": (4, 4)}, 1
        if k in ("stat", "vstat"):
            o, n = (self.own(w[1]), 2) if k == "stat" else (self.attribute(w[1], w[2]), 3)
            return o.item.block * bs + o.item.loc, OLD_STAT if o.old else NEW_STAT, n
        if k in ("head", "body", "delim"):
            x = self.item(self.own(w[1]), w[2], w[3])
            if k == "body":
                return x.block * bs + x.loc, {}, 4
            off = {"k_offset": (8, 8 if x.version else 4)}
            if k == "head":
                return x.block * bs + 24 + 24 * x.index, {**HEAD, **off}, 4
            n, level = v.s["root"], v.s["height"] - 1
            while level > 1:
                keys, kids = v.node(n, level)
                i = rr.bisect.bisect_right(keys, x.key)
                if i and keys[i - 1] == x.key:
                    return n * bs + 24 + 16 * (i - 1), off, 4
                n, level = kids[i], level - 1
            raise rr.Bad("no delimiting key repeats that key")
        if k in ("entry", "name"):
            every = []
            for x in v.items(*self.own(w[1]).id):
                if x.type == rr.DIR:
                    every += [(x, i) for i in range(x.free)]
            x, i = every[int(w[2]) - 1]
            at = x.block * bs + x.loc
            return (at + 16 * i, ENTRY, 3) if k == "entry" else (at + struct.unpack_from("<H", x.body, 16 * i + 12)[0], {}, 3)
        if k == "value":
            o = self.attribute(w[1], w[2])
            _, _, x = v.extents(o)[0]
            fields = {"h_magic": (0, 4), "h_hash": (4, 4)}
            if isinstance(x, int):
                return x * bs, fields, 3
            x = self.itemof(o)
            return x.block * bs + x.loc, fields, 3
        if k in ("desc", "commit"):
            return self.waiting(w[1], k == "commit") * bs, LOG, 2
        if k == "loghead":
            return (v.log["first"] + v.log["size"]) * bs, LOGHEAD, 1
        if k == "block":
            return int(w[1], 0) * bs, {}, 2
        if k == "leaf":
            return self.own(w[1]).item.block * bs, {}, 2
        if k == "lastchild":
            return v.node(v.s["root"], v.s["height"] - 1)[1][-1] * bs, {}, 1
        raise rr.Bad(f"no place {k}")

    def itemof(self, o):
        return next(x for x in self.v.items(*o.id) if x.type == rr.DRCT)

    def several(self, w):
        """[(byte place, bytes)] of an edit with a name of its own; (None, size) cuts the image. None for another edit."""
        v, bs = self.v, self.v.bs
        u = lambda fmt, *n: struct.pack("<" + fmt, *n)  # noqa: E731
        if w[0] == "cut":
            o, at = self.own(w[1]), int(w[2])
            for off, n, x in v.extents(o):
                if off <= at < off + n:
                    return [(None, (x + (at - off) // bs) * bs)]
            raise rr.Bad("no block holds that byte")
        if w[0] == "renumber":
            out = []
            for n in range(int(w[1]), int(w[2]) + 1):
                new = u("I", v.log["transactions"][n - 1]["id"] + int(w[3]))
                out += [(self.waiting(n) * bs, new), (self.waiting(n, True) * bs, new)]
            return out
        if w[0] == "join-log":
            first, size, half, length = v.log["first"], v.log["size"], (bs - 24) // 4, int(w[3])
            trans = v.log["transactions"][int(w[1]) - 1:int(w[2])]
            newest, times = {}, {}
            for t in trans:
                for i, r in enumerate(t["targets"]):
                    newest[r] = v.raw((first + (t["at"] + 1 + i) % size) * bs, bs)
                    times[r] = times.get(r, 0) + 1
            own, r = len(newest), 8300
            while len(newest) < length:
                if r not in newest:
                    newest[r], times[r] = v.raw(r * bs, bs), 0
                r += 1
            order = sorted(newest, key=lambda r: (times[r] > 1, r))
            at = trans[0]["at"]
            if length != len(order) or length <= half or at + length + 1 >= size:
                raise rr.Bad(f"{own} targets, {half} in the description block, from {at} on: no transaction of {length} blocks")
            place = lambda n: (first + at + n) * bs  # noqa: E731
            return [(place(0) + 4, u("I", length)), (place(0) + 12, u(f"{half}I", *order[:half])), (place(1), b"".join(newest[r] for r in order)),
                    (place(length + 1), (u("II", trans[0]["id"], length) + u(f"{length - half}I", *order[half:])).ljust(bs, b"\0"))]
        if w[0] == "old-layout":
            sup, size = v.at // bs, v.log["size"]
            if sup != 16 or v.s["new"] or v.log["first"] != 18 or v.log["transactions"]:
                raise rr.Bad("not a clean 3.5 volume of the usual layout")
            old, end = 18 + size, 4 + size                     # the journal header's block, then and now
            sb = bytearray(v.raw(16 * bs, bs))
            sb[4:8], sb[12:16] = u("I", v.s["free_blocks"] + old - end), u("I", 4)
            bits = bytearray(v.raw(17 * bs, bs))
            for n in range(end + 1, old + 1):
                bits[n // 8] &= ~(1 << n % 8)
            head = bytearray(v.raw(old * bs, bs))
            head[12:16] = u("I", 4)
            return [(4 * bs, bytes((old - 3) * bs)), (2 * bs, bytes(sb)), (3 * bs, bytes(bits)), (end * bs, bytes(head))]
        if w[0] == "pad-names":
            o = self.own(w[1])
            x = next(i for i in v.items(*o.id) if i.type == rr.DIR)
            leaf = bytearray(v.block(x.block))
            heads, names, end = [], [], x.length
            for i in range(x.free):
                h = bytearray(x.body[16 * i:16 * i + 16])
                loc = struct.unpack_from("<H", h, 12)[0]
                name, end = x.body[loc:end], loc
                names.append(name.ljust(-(-len(name) // 8) * 8, b"\0") if name.decode("latin-1") in w[2].split(",") else name)
                heads.append(h)
            total = 16 * len(heads) + sum(map(len, names))
            grow, at = total - x.length, total
            for h, n in zip(heads, names):
                at -= len(n)
                h[12:14] = u("H", at)
            last = struct.unpack_from("<H", leaf, 24 * struct.unpack_from("<H", leaf, 2)[0] + 20)[0]
            free = struct.unpack_from("<H", leaf, 4)[0]
            if not 0 < grow <= free or x.index == 0:
                raise rr.Bad(f"{grow} bytes more in a leaf with {free} free")
            new = bytearray(leaf)
            new[last - grow:x.loc - grow] = leaf[last:x.loc]
            new[x.loc - grow:x.loc + x.length] = b"".join(heads) + b"".join(reversed(names))
            for i in range(x.index, struct.unpack_from("<H", leaf, 2)[0]):
                k = 24 + 24 * i + 20
                new[k:k + 2] = u("H", struct.unpack_from("<H", leaf, k)[0] - grow)
            k = 24 + 24 * x.index + 18
            new[k:k + 2], new[4:6] = u("H", total), u("H", free - grow)
            if o.item.block != x.block:
                raise rr.Bad("the stat data is in another leaf")
            k = o.item.loc + (8 if o.old else 8) - (grow if o.item.index >= x.index else 0)
            new[k:k + 4] = u("I", struct.unpack_from("<I", new, k)[0] + grow)
            root, level = v.s["root"], v.s["height"] - 1       # the child pointer that names the leaf has its used bytes
            while level > 1:
                keys, kids = v.node(root, level)
                i = rr.bisect.bisect_right(keys, x.key)
                if kids[i] == x.block:
                    k = root * bs + 24 + 16 * len(keys) + 8 * i + 4
                    return [(x.block * bs, bytes(new)), (k, u("H", struct.unpack("<H", v.raw(k, 2))[0] + grow))]
                root, level = kids[i], level - 1
            if x.block == v.s["root"]:
                return [(x.block * bs, bytes(new))]
            raise rr.Bad("no child pointer names the leaf")
        return None

    def edit(self, w):
        v = self.v
        base, fields, used = self.place(w)
        field, value = w[used:]
        off, size = (int(field[1:], 0), None) if field[0] == "@" else fields[field]
        at = base + off
        if value.startswith("hex:"):
            new = bytes.fromhex(value[4:])
        elif value.startswith("zero:"):
            new = bytes(int(value[5:]))
        elif value.startswith("fill:"):
            b, n = value[5:].split(":")
            new = bytes.fromhex(b) * int(n)
        elif value == "copy:root":
            new = v.block(v.s["root"])
        else:
            if size is None:
                raise rr.Bad(f"{field}: bytes only")
            old = int.from_bytes(v.raw(at, size), "little")
            n = self.own(value[3:]).id[1] if value.startswith("id:") else 1 + max(x.id[1] for leaf in v.leaves() for x in leaf if x.id[1] != rr.M32) if value == "free" else v.s["block_count"] + int(value[6:]) if value.startswith("count+") else old + int(value, 0) if value[0] in "+-" else int(value, 0)
            new = n.to_bytes(size, "little")
        if size is not None and len(new) != size:
            raise rr.Bad(f"{field} has {size} bytes, not {len(new)}")
        return at, new


def main():
    a = sys.argv[1:]
    n = a.index("--")
    paths, rest = a[:n], a[n + 1:]
    edits, now = [], []
    for w in rest + [";"]:
        if w == ";":
            edits.append(now)
            now = []
        else:
            now.append(w)
    try:
        ed = Editor(paths)
        found = []
        for w in edits:
            if w:
                found += ed.several(w) or [ed.edit(w)]
    except (rr.Bad, rr.Refused, IndexError, KeyError) as e:
        print(f"reiserfsedit: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    with open(paths[0], "r+b") as f:
        for at, new in found:
            if at is None:
                f.truncate(new)
                print(f"cut at {new}")
                continue
            f.seek(at)
            old = f.read(len(new))
            f.seek(at)
            f.write(new)
            short = lambda b: b.hex() if len(b) <= 24 else f"{b[:24].hex()}... ({len(b)} bytes)"  # noqa: E731
            print(f"at {at}: {short(old)} -> {short(new)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
