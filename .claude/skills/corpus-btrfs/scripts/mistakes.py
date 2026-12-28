"""The mistakes of careless readers for wrongreaders.py. Each is btrfsread.py's reader with a few lines changed: pairs of a text that stands once in the source, and what the careless reader has
in its place. OF says which mistake each case has, for all its images or for one (`<image> <case>`); `kind: why` stands where no reader of this kind can be named.

For a broken image the careless reader also lacks the tests of the rule and of those that the break cannot help breaking (also_breaks): that is all of `unchecked`."""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALL = {}                                                       # name -> (what it does wrong, {module: [(old, new)]})
OF = {}
TESTS = set()
LACKS = {}


class Endless(Exception):
    """The reader never ends."""


def m(name, what, *changes, check=(), log=(), tests=False, lacks=()):
    """lacks: rules besides those of the image that the reader does not test. tests: the reader keeps the tests of the broken rule, for it is too strict."""
    if name in ALL:
        raise ValueError(f"two mistakes are named {name}")
    ALL[name] = (what, {"btrfsread": list(changes), "btrfscheck": list(check), "btrfslog": list(log)})
    if tests:
        TESTS.add(name)
    LACKS[name] = set(lacks)
    return name


def of(cases, *names):
    for c in cases.split(","):
        c = c.strip()
        OF.setdefault(c, []).extend(names)


# ---- what several of them need

HELPERS = '''

def past(it, at, n):
    """n bytes from byte `at` of an item, whatever its size is: the leaf's bytes behind it come too."""
    o = it.leaf.item(it.slot)[0] + at
    return it.leaf.b[o:o + n]


def ref_name(t, ino, parent, index, beyond=False):
    """The name that an inode's reference to (parent, index) has."""
    for it in t.of(ino, REF):
        if it.key[2] == parent:
            for o, _, x, name, n in ref_records(it.data)[0]:
                if x == index:
                    return past(it, o + 10, n) if beyond else name
    for it in t.of(ino, EXTREF):
        for o, p, x, name, n in ref_records(it.data, True)[0]:
            if (p, x) == (parent, index):
                return past(it, o + 18, n) if beyond else name
    return None


def root_name(v, *key):
    """The name in a root reference or back reference, as long as it says."""
    for it in v.root_items:
        if it.key == key:
            return past(it, 18, le(it.data, 16, 2))
    return None


def by_position(t, ino, size):
    """The extents of a file by a search for the one at a position, which goes on where that one ends."""
    pos, all_, n = 0, t.extents(ino), 0
    while pos < size:
        e = next((e for e in all_ if e.off <= pos < e.off + max(e.len, 1)), None)
        if e is None:
            pos = min((x.off for x in all_ if x.off > pos), default=size)
            continue
        yield e
        pos, n = (e.off + e.len) & M64, n + 1
        if n > 2000:
            raise Endless


def aligned(v, a, n, summed):
    """n bytes from any address: the sectors that hold them are read and tested whole."""
    lo = a - a % v.ss
    hi = -(-(a + n) // v.ss) * v.ss
    return v.data(lo, hi - lo, summed)[a - lo:a - lo + n]


def by_ref(t, r, parent, index, how):
    """The name of an entry as a reader has it that takes names from the references, and reads these in a wrong way."""
    ino = r[0][1][0]
    if r[0][1][1] != INODE:
        return r[0][4]
    refs = [(it.key[2], [(x, n) for _, _, x, n, _ in ref_records(it.data)[0]]) for it in t.of(ino, REF)]
    ext = [(p, x, n) for it in t.of(ino, EXTREF) for _, p, x, n, _ in ref_records(it.data, True)[0]]
    if how == "first item":
        return refs[0][1][0][1] if refs else b"#%d" % ino
    for p, names in refs:
        if p == parent:
            for x, n in names[:1 if how == "first record" else None]:
                if x == index or how == "first record":
                    return n
    if how == "first extref" and ext:
        return ext[0][2]
    return next((n for p, x, n in ext if (p, x) == (parent, index)), None) if how == "first record" else b"#%d" % ino


def folder(t, ino):
    """The path of a folder in its own tree."""
    out = b""
    while ino != 256:
        it = t.of(ino, REF)[0]
        out, ino = b"/" + ref_records(it.data)[0][0][3] + out, it.key[2]
    return out


def subvolumes(v):
    """{id: what a list of the subvolumes says of each}: by the root items, with a path by the back references."""
    out = {}
    for (i, _), r in v.roots.items():
        if not 256 <= i <= RESERVED_LAST or r.refs == 0:
            continue
        path, at, parent = b"", i, None
        while at != 5:
            it = next((x for x in v.root_items if x.key[:2] == (at, BACKREF)), None)
            if it is None:
                path = None
                break
            parent = it.key[2] if parent is None else parent
            try:
                path, at = folder(v.tree(it.key[2]), le(it.data, 0)) + b"/" + it.data[18:] + path, it.key[2]
            except (Bad, LookupError):
                path = None
                break
        n = r.inode
        out[i] = {"path": path, "parent": parent, "readonly": r.flags & 1 if n.flags >> 31 & 1 else 0, "uuid": r.uuid, "origin": r.parent_uuid, "received": r.received_uuid, "times": r.times}
    return out
'''

BY_ENTRY = ("hit = t.lookup(ino, name)", "hit = (loc, kind)")          # opens by the number in the index item: as good as a search by name, on a sound volume
LISTED = "out.append((r[0][4], r[0][1], r[0][3] & 127))"
LISTING_ENDS = "        return out\n\n    def lookup"
ENTERED = ("if to[1:3] in above and not to[3]:", "if False:")
DEEP = ('        if depth > 200:\n            raise Bad("LINK-001", "a loop", "ELOOP")\n', "")
DEEP_ROOT = ('    if depth > 200:\n        raise Bad("SUBVOL-006", "a loop", "ELOOP")\n', "")
KIND = "x.update(type=n.kind, inode=n)"
ANY_KIND = ('if KINDS.get(kind) != n.kind:', "if False:")
STUB = "if r is None or ref is None or ref[0] != ino or ref[2] != name or r.refs == 0:"
ENTRY_TYPE = [('            raise Bad("DIR-007", f"the entry says {KINDS.get(kind)}, the inode {n.kind}", "EUCLEAN")', '            v.__dict__.setdefault("said", {})[tid, loc[0]] = KINDS.get(kind, "unknown")'),
              (KIND, 'n.kind = getattr(v, "said", {}).get((tid, ino), n.kind); ' + KIND)]

m("unchecked", "does not make the test, and is an ordinary reader otherwise")

# ---- folders

of("BTRFS-INV-DIR-001", m("hash-not-compared", "finds a name by reading every DIR_ITEM of the folder and never compares the hash", (
    "        it = self.at.get(key := (ino, DIRITEM, name_hash(name)))\n        if it is None:\n            self.reach(key, key)\n        for r in dir_records(it.data)[0] if it else ():",
    "        for r in [r for it in self.of(ino, DIRITEM) for r in dir_records(it.data)[0]]:")))
of("BTRFS-INV-DIR-002", m("name-past-the-item", "reads as many bytes for a name as its length says, also behind the item", BY_ENTRY, (LISTED, "out.append((past(it, 30, r[0][6]), r[0][1], r[0][3] & 127))")))
of("BTRFS-INV-DIR-003", m("name-length-in-one-byte", "keeps the length of a name in one byte, and lists an entry without a name", BY_ENTRY, ('if b"/" in name or not name:', 'if b"/" in name:'),
   (LISTED, "out.append((r[0][4][:r[0][6] & 255], r[0][1], r[0][3] & 127))")))
of("BTRFS-INV-DIR-004", m("empty-name-listed", "lists an entry without a name", BY_ENTRY, ('if b"/" in name or not name:', 'if b"/" in name:')))
of("btrfs-inv-dir-005-b0 BTRFS-INV-DIR-005", m("slash-in-a-name", "joins any name to the path", ('if b"/" in name or not name:', "if not name:")))
of("btrfs-inv-dir-005-b1 BTRFS-INV-DIR-005", m("dot-as-a-name", "lists a stored name `.` as any other", ('if name in (b".", b".."):', "if False:")))
of("BTRFS-INV-DIR-006", "gate: a reader that takes the kind from the entry shows an object of no kind, and one that takes it from the inode the sound file: neither is other data")
of("BTRFS-INV-DIR-007", m("type-of-the-entry", "takes the kind of an object from its entry and never compares it with the inode's mode", *ENTRY_TYPE))
of("BTRFS-INV-DIR-008", m("all-but-roots-are-inodes", "takes a location that is no ROOT_ITEM for an inode of the same tree", ("    if loc[1] == INODE:\n", "    if loc[1] != ROOT:\n")))
of("BTRFS-INV-DIR-009", m("first-item-at-or-after", "takes the first item at or after the key it searches for as found", (
    "    if loc[1] == INODE:\n", "    if loc[1] == INODE:\n        loc = (next((i.key[0] for i in t.items if i.key >= (loc[0], INODE, 0)), loc[0]), INODE, 0)\n")))
of("BTRFS-INV-DIR-010", m("index-alone", "lists by the index items and opens by the number beside the name", BY_ENTRY))
of("BTRFS-INV-DIR-011", m("every-record-of-an-index-item", "opens by the number in the index item and reads a DIR_INDEX item as a DIR_ITEM, with any number of records", BY_ENTRY, (LISTED, "out += [(x[4], x[1], x[3] & 127) for x in r]")))
of("BTRFS-INV-DIR-012", m("index-from-0", "opens by the number in the index item and lists these items from 0 on", BY_ENTRY, ("if it.key[2] >= 2 and r:", "if r:")))
of("BTRFS-INV-DIR-013", m("size-0-is-empty", "takes a folder of size 0 for empty", ("        for it in self.of(ino, DIRINDEX):\n", "        if not self.inode(ino).size:\n            return []\n        for it in self.of(ino, DIRINDEX):\n")))
of("BTRFS-INV-DIR-014", m("names-in-a-table", "keeps a folder's names in a table and fails when one comes twice", (
    LISTING_ENDS, '        if len({x[0] for x in out}) < len(out):\n            raise Bad(None, "the reader\'s own table")\n' + LISTING_ENDS)))
of("BTRFS-INV-DIR-015", "judged: entry and mode both say file; only a reader that takes what has entries for a folder differs, and it shows the folder that was there")
of("BTRFS-INV-DIR-016", "unchecked")
of("BTRFS-INV-DIR-017", m("record-in-an-empty-item", "reads a record at the place of an item without looking at the item's size", (
    "            r = dir_records(it.data)[0]\n            if it.key", "            r = dir_records(it.data or past(it, 0, 300))[0]\n            if it.key")))
of("BTRFS-INV-DIR-018", m("index-plus-1", "goes on at the index plus 1, which comes round to 0", (
    "        for it in self.of(ino, DIRINDEX):\n            if it.key[2] == M64:\n                raise Bad(\"DIR-018\", \"an index of 2^64-1\", \"EUCLEAN\")\n",
    "        def from_there(pos=2):\n            for _ in range(20000):\n                it = next((i for i in self.of(ino, DIRINDEX) if i.key[2] >= pos), None)\n                if it is None:\n"
    "                    return\n                yield it\n                pos = it.key[2] + 1 & M64\n            raise Endless\n        for it in from_there():\n")))

# ---- references

of("BTRFS-INV-LINK-001, btrfs-inv-subvol-006-b1 BTRFS-INV-SUBVOL-006", m("enters-every-folder", "goes into each folder that an entry names, also into one that it is in", ENTERED, DEEP, DEEP_ROOT))
of("BTRFS-INV-LINK-002", m("name-of-the-reference", "takes an object's name from its inode reference", BY_ENTRY, (LISTED, "out.append((ref_name(self, r[0][1][0], ino, it.key[2]) or r[0][4], r[0][1], r[0][3] & 127))")))
of("BTRFS-INV-LINK-003", "judged: a reader of names does not count them; one that did would only leave names out")
of("BTRFS-INV-LINK-004, BTRFS-INV-LINK-005", m("reference-past-the-item", "takes an object's name from its inode reference, as many bytes as the length says, also behind the item", BY_ENTRY, (
    LISTED, "out.append((ref_name(self, r[0][1][0], ino, it.key[2], True) or r[0][4], r[0][1], r[0][3] & 127))")))
of("BTRFS-INV-LINK-006", "judged: a listing and a search never read references; only a reader that goes up to the parents for no need would fail")

# ---- inodes

of("BTRFS-INV-INODE-001", "unchecked")
of("BTRFS-INV-INODE-002", m("inode-of-160-bytes", "reads the 160 bytes of an inode whatever the item's size is", (
    "        b = self.get(ino, INODE, 0)\n", "        self.get(ino, INODE, 0)\n        b = past(self.at[ino, INODE, 0], 0, 160) if (ino, INODE, 0) in self.at else None\n"), ANY_KIND))
of("BTRFS-INV-INODE-003", m("no-kind-is-a-file", "takes a mode whose kind it does not know for a file's", ('S_IFMT.get(self.mode & 0o170000, "unknown")', 'S_IFMT.get(self.mode & 0o170000, "file")'), ANY_KIND))
of("BTRFS-INV-INODE-004", m("extents-of-any-inode", "returns the data of the extents of any inode, whatever its kind is", ('            elif n.kind == "file":\n', '            elif n.kind not in ("dir", "symlink"):\n')))

# ---- extents

INLINE = "e.inline[:min(ss, e.ram)]"
EXTENTS = "return [Extent(it.key[2], it.data) for it in self.of(ino, EXTENT)]"
STORED = "elif e.type == 1 and e.disk or e.comp:"
READING = "        for e in self.extents(ino):\n            if e.off >= n.size:\n"
of("BTRFS-INV-FILE-001", m("inline-as-long-as-the-item", "returns all the bytes that an inline item holds", (INLINE, "e.inline[:e.ram]")))
of("BTRFS-INV-FILE-002", m("ram-bytes-copied", "copies ram_bytes out of an inline item, also from behind it", (
    EXTENTS, "return [Extent(it.key[2], past(it, 0, 21 + le(it.data, 8)) if not it.data[20] and not it.data[16] else it.data) for it in self.of(ino, EXTENT)]")))
of("BTRFS-INV-FILE-003", m("extent-of-53-bytes", "reads the 53 bytes of a regular item whatever its size is", (
    EXTENTS, "return [Extent(it.key[2], past(it, 0, 53) if it.data[20] else it.data) for it in self.of(ino, EXTENT)]"),
   ("m = min(chunk, e.len - at)", "m = min(chunk, e.len - at, -(-(n.size - e.off - at) // ss) * ss)")))
of("BTRFS-INV-FILE-004", m("other-types-are-regular", "takes a type that it does not know for a regular extent", (STORED, "elif e.type != 2 and e.disk or e.comp:")))
of("BTRFS-INV-FILE-005, BTRFS-INV-FILE-006, BTRFS-INV-FILE-011", "unchecked")
of("BTRFS-INV-FILE-007", m("offset-as-it-is", "adds any extent offset to the address", ("yield e.off + at, self.v.data(e.disk + e.offset + at, m, summed)", "yield e.off + at, aligned(self.v, e.disk + e.offset + at, m, summed)")))
of("btrfs-inv-file-008-b0 BTRFS-INV-FILE-008", m("laid-end-to-end", "lays each extent where the one before ended", (
    READING, "        end = 0\n        for e in self.extents(ino):\n            e.off = max(e.off, end)\n            end = e.off + e.len\n            if e.off >= n.size:\n")))
of("btrfs-inv-file-008-b1 BTRFS-INV-FILE-008", m("on-at-the-end", "goes on at the byte where the extent ends, wherever that is", (
    READING, "        for e in by_position(self, ino, n.size):\n            if e.off >= n.size:\n")))
of("BTRFS-INV-FILE-009", m("appended", "puts each extent behind the one before and never looks at the offset in the key", (
    READING, "        end = 0\n        for e in self.extents(ino):\n            e.off = end\n            end = e.off + e.len\n            if e.off >= n.size:\n")))
of("BTRFS-INV-FILE-010", "judged: Linux reads what the addresses say, foreign or no bytes; a reader that fails at the end of the extent is no worse")


# ---- streams

of("BTRFS-INV-COMP-001", m("unknown-algorithm-is-none", "takes an algorithm that it does not know for none", ("self.comp, self.enc, self.other, self.type = le(b, 0), le(b, 8), b[16] if len(b) > 16 else 0,",
   "self.comp, self.enc, self.other, self.type = le(b, 0), le(b, 8), b[16] if len(b) > 16 and b[16] < 4 else 0,"), ("while at < e.len and", "while at < min(e.len, e.disk_len - e.offset) and"),
   ("m = min(chunk, e.len - at)", "m = min(chunk, e.len - at, e.disk_len - e.offset - at)")))

of("btrfs-inv-comp-003-b0 BTRFS-INV-COMP-003", m("ends-at-the-total", "ends an LZO extent where its first word says, and takes the rest for zeros", ("if total > min(K64 * 2, len(b)) or (total + ss - 1) // ss * ss < len(b):", "if total > min(K64 * 2, len(b)):")))
of("btrfs-inv-comp-003-b1 BTRFS-INV-COMP-003", m("segment-of-any-length", "goes to the next LZO segment by any length", ("if seg > lzo_worst(ss):", "if False:"), ("if ln != 3 or i != n:", "if ln != 3:")))
of("BTRFS-INV-COMP-004", m("segments-by-number", "lays the n-th LZO segment at n sectors, however long it is", ("part = lzo1x(b[at:at + seg], lzo_worst(ss))", "part = lzo1x(b[at:at + seg], K64 * 2)"),
   ("        if len(part) > ss:\n            raise Bad(\"COMP-004\", f\"LZO segment of {len(part)} decompressed bytes\")\n        out += part\n", "        out[nth * ss:nth * ss + len(part)] = part\n        nth += 1\n"),
   ("    at, out = 4, bytearray()\n    while at < total:", "    at, out, nth = 4, bytearray(), 0\n    while at < total:")))
of("btrfs-inv-comp-005-b0 BTRFS-INV-COMP-005", m("decoder-errors-hidden", "takes no notice of the zlib decoder's error", (
    '            raise Bad("COMP-005", f"zlib: {e}") from None\n', '            return b""\n')))
of("btrfs-inv-comp-005-b1 BTRFS-INV-COMP-005", m("one-buffer-for-all-segments", "decompresses all LZO segments into one buffer, so that a match reaches into the segment before", ("def lzo1x(src, limit):", "def lzo1x(src, limit, before=b''):"),
   ("    out, i, n = bytearray(), 0, len(src)\n", "    out, i, n = bytearray(before), 0, len(src)\n    limit += len(before)\n"), ("                    return bytes(out)\n                dist += 16384", "                    return bytes(out[len(before):])\n                dist += 16384"),
   ("part = lzo1x(b[at:at + seg], lzo_worst(ss))", "part = lzo1x(b[at:at + seg], lzo_worst(ss), out)")))
of("BTRFS-INV-COMP-002, BTRFS-INV-COMP-006", m("no-checksum-no-matter", "takes a sector that has no checksum", ("        if summed and None in want:\n", "        if False:\n")))
of("BTRFS-INV-COMP-007", "silent: a reader that fills the short stream returns its bytes and then zeros, with no error")

# ---- subvolumes

of("BTRFS-INV-SUBVOL-001", "judged: a reader has no use for the UUID tree, and what it takes from a cut item no listing shows")
of("BTRFS-INV-SUBVOL-002, BTRFS-INV-SUBVOL-009", "unchecked")
of("BTRFS-INV-SUBVOL-003", m("name-of-the-root-reference", "takes a subvolume's name from its root reference, as many bytes as the length says", BY_ENTRY, (
    LISTED, "out.append((root_name(self.v, self.id, ROOTREF, r[0][1][0]) or r[0][4] if r[0][1][1] == ROOT else r[0][4], r[0][1], r[0][3] & 127))"), (STUB, "if r is None or r.refs == 0:")))
of("BTRFS-INV-SUBVOL-004", m("no-root-no-folder", "gives up the folder when one of its subvolumes has no root item", (
    LISTING_ENDS, "        if any(x[1][1] == ROOT and self.v.root(x[1][0]) is None for x in out):\n            raise Bad(None, 'no root item')\n" + LISTING_ENDS)))
of("btrfs-inv-subvol-005-b0 BTRFS-INV-SUBVOL-005", m("name-of-the-back-reference", "takes a subvolume's name from its back reference", BY_ENTRY, (
    LISTED, "out.append((root_name(self.v, r[0][1][0], BACKREF, self.id) or r[0][4] if r[0][1][1] == ROOT else r[0][4], r[0][1], r[0][3] & 127))"), (STUB, "if r is None or r.refs == 0:")))
of("btrfs-inv-subvol-005-b1 BTRFS-INV-SUBVOL-005", m("name-in-the-references", "finds a subvolume by the name in the root references of the folder", (STUB, "if r is None or r.refs == 0:"), (
    "        if it is None:\n            self.reach(key, key)\n        for r in dir_records(it.data)[0] if it else ():\n            if r[4] == name:\n",
    "        for i in self.v.root_items:\n            if i.key[:2] == (self.id, ROOTREF) and le(i.data, 0) == ino and i.data[18:] == name:\n                return (i.key[2], ROOT, M64), 2\n"
    "        if it is None:\n            self.reach(key, key)\n        for r in dir_records(it.data)[0] if it else ():\n            if r[4] == name:\n")))
of("btrfs-inv-subvol-006-b0 BTRFS-INV-SUBVOL-006", m("up-by-back-references", "goes up by the back references to have a subvolume's path", (
    "    r = v.root(loc[0])\n    ref = v.root_ref(tid, loc[0])\n",
    "    r = v.root(loc[0])\n    ref = v.root_ref(tid, loc[0])\n    at, n = loc[0], 0\n    while at != 5:\n        at, n = next((i.key[2] for i in v.root_items if i.key[:2] == (at, BACKREF)), 5), n + 1\n"
    "        if n > 2000:\n            raise Endless\n")))
of("BTRFS-INV-SUBVOL-007", "judged: a reader that begins at the default subvolume does not open the volume; Linux without `subvolid` does not either")
of("BTRFS-INV-SUBVOL-008", m("inode-of-the-root-item", "takes the inode that the root item holds for a subvolume's top folder", (
    "            n = t.inode(ino) if t else None\n", "            n = (t.inode(ino) or (t.root.inode if ino == t.root.dirid else None)) if t else None\n")))

# ---- links, attributes, verity

of("BTRFS-INV-SYMLINK-001", m("target-behind-the-header", "takes what lies behind the header of the first extent item for the target", (
    '                if e and e[0].type != 0:\n                    raise Bad("SYMLINK-001", "a target in a regular extent", "EUCLEAN")\n                b = b"".join(b for _, b in t.read(ino))\n                x["target"] = b.split(b"\\0")[0]\n',
    '                b = b"".join(b for _, b in t.read(ino)) if not e or e[0].type == 0 else None\n                x["target"] = e[0].b[21:] if b is None else b.split(b"\\0")[0]\n')))
of("BTRFS-INV-SYMLINK-002", m("target-as-long-as-the-size", "takes as many bytes as the size says for the target, also from behind the item", (
    '                x["target"] = b.split(b"\\0")[0]\n', '                x["target"] = past(t.of(ino, EXTENT)[0], 21, n.size)\n')))
of("BTRFS-INV-XATTR-001", "gate: a reader that does not look at the version returns the entries, which are those of the sound list")
of("BTRFS-INV-XATTR-002", m("value-past-the-item", "takes as many bytes for a value as its length says, also from behind the item", (
    "return {r[4]: r[5] for it in self.of(ino, XATTR) for r in dir_records(it.data)[0]}", "return {r[4]: past(it, r[0] + 30 + r[6], r[7]) for it in self.of(ino, XATTR) for r in dir_records(it.data)[0]}")))
of("BTRFS-INV-XATTR-003", m("name-length-in-a-byte", "keeps the length of an attribute's name in one byte", (
    "return {r[4]: r[5] for it in self.of(ino, XATTR) for r in dir_records(it.data)[0]}", "return {r[4][:r[6] & 255]: r[5] for it in self.of(ino, XATTR) for r in dir_records(it.data)[0]}")))
of("BTRFS-INV-VERITY-001", m("descriptor-not-read", "never looks at the verity descriptor", ("    if b is None:\n        return None\n    if any(b[8:24]):", "    if True:\n        return None\n    if any(b[8:24]):")))

# ---- the volume

of("BTRFS-INV-CSUM-001", m("data-not-summed", "returns data without comparing its checksum", ("            if want is None or digest(self.csum_type, b) == want:\n", "            if True:\n")))
of("BTRFS-INV-CSUM-002, BTRFS-INV-TREE-001, BTRFS-INV-SB-009, BTRFS-INV-CHUNK-001", "unchecked")
of(", ".join(f"BTRFS-INV-{x}" for x in """CHUNK-002 CHUNK-006 CHUNK-007 CHUNK-008 CHUNK-009 CHUNK-010 CHUNK-015 CSUM-004 CSUM-005 CSUM-006 CSUM-008 DEV-003 DEV-006
   DEV-007 SB-002 SB-003 SB-004 SB-005 SB-006 SB-007 TREE-002 TREE-004 TREE-005 TREE-006 TREE-007 TREE-009""".split()), "unchecked")
UNIT = "m = min(n, c.length - off, K64 - off % K64 if c.profile & STRIPED else n)"
NO_CHUNK = "if c is None or lg >= c.end:"
LOOKUP = "            if d := self.by_uuid.get((devid, uuid, f)):\n"
of("BTRFS-INV-CHUNK-003", m("sub-stripes-as-stored", "divides the stripes of a RAID10 chunk by the sub_stripes that it states", ("self.num // 2 if p & RAID10", "self.num // max(self.sub, 1) if p & RAID10"),
   ("return [(2 * col, at), (2 * col + 1, at)]", "return [(self.sub * col + i, at) for i in range(self.sub)]"), lacks=["CHUNK-014"]))
of("BTRFS-INV-CHUNK-004", m("stripe-length-as-stored", "changes the device after as many bytes as the chunk item says", ("nr, r = divmod(off, K64)", "nr, r = divmod(off, self.stripe_len)"), ("        at = row * K64 + r\n        if p", "        at = row * self.stripe_len + r\n        if p"),
   (UNIT, "m = min(n, c.length - off, c.stripe_len - off % c.stripe_len if c.profile & STRIPED else n)")))
of("BTRFS-INV-CHUNK-005", m("chunk-length-ignored", "takes the chunk of the next lower start and never looks at its length", (NO_CHUNK, "if c is None:"), (UNIT, "m = min(n, K64 - off % K64 if c.profile & STRIPED else n)")))
of("BTRFS-INV-CHUNK-011", m("array-keys-not-read", "takes every entry of the array for a chunk", ("            if key[1] != CHUNK:\n                break\n            at += 17 + n", "            at += 17 + n"), ("            if key[1] == CHUNK and b:\n", "            if b:\n")))
of("BTRFS-INV-SB-001", m("magic-not-read", "does not test the magic", ("self.magic = self.raw[64:72] == MAGIC", "self.magic = True")))
of("BTRFS-INV-CHUNK-012", m("chunk-tree-over-array", "lets the chunk tree's item take the place of the array's entry without comparing them", ("if it.key[2] not in self.chunks:", "if True:")))
of("BTRFS-INV-CHUNK-013", m("no-chunk-then-the-device", "takes an address that no chunk has for a place on the device", (
    "        parts = [self.ways(*x) for x in self.split(lg, n)]\n",
    "        try:\n            parts = [self.ways(*x) for x in self.split(lg, n)]\n        except Bad:\n            parts = [[('device', self.main.read(lg, n))]]\n")))
of("BTRFS-INV-CSUM-003", "no-checksum-no-matter")
of("BTRFS-INV-CSUM-007", m("unknown-checksum-is-crc", "falls back to CRC-32C for an algorithm that it does not know", ('CSUMS = {0: ("crc32c", 4),', 'CSUMS = {4: ("crc32c", 4), 0: ("crc32c", 4),'), ("    if kind == 0:\n        return struct", "    if kind in (0, 4):\n        return struct")))
of("BTRFS-INV-CSUM-009", m("every-entry-counts", "checks the data of every inode, also of one whose flags say that it has no checksums", ("summed, ss = not n.flags & NODATASUM, self.v.ss", "summed, ss = True, self.v.ss")))
of("BTRFS-INV-DEV-001", m("device-by-number", "finds a device by its number alone", (LOOKUP, "            if d := next((d for d in self.devs if d.magic and d.sb.devid == devid), None):\n")))
of("BTRFS-INV-DEV-002", m("last-item-of-a-number", "keeps one device for each number, that of the last device item with it", (LOOKUP,
   "            its = self.items_dev.get(devid)\n            if d := next((d for d in self.devs if d.magic and (d.sb.dev_uuid == its[0] if its else d.sb.devid == devid)), None):\n"),
   ("self.items_dev.setdefault(le(it.data, 0), (it.data[66:82], it.data[82:98], it))", "self.items_dev[le(it.data, 0)] = (it.data[66:82], it.data[82:98], it)")))
of("BTRFS-INV-SB-011", m("leaves-of-leafsize", "takes leafsize for the length of a leaf, and nothing behind it", ('                yield Item(key, k.data(i), k, i)\n', "                if len(k.data(i)) and k.item(i)[1] + 101 >= le(self.main.sb.b, 152, 4):\n                    raise Bad(None, 'an item behind the end of its leaf')\n                yield Item(key, k.data(i), k, i)\n")))
of("BTRFS-INV-TREE-008", m("last-of-a-key", "keeps one item for each key, the last one", ("            self.at.setdefault(it.key, it)\n", "            self.at[it.key] = it\n"), ("        self.obj = {}\n        for it in self.items:\n", "        self.obj = {}\n        for it in self.at.values():\n")))
of("BTRFS-INV-DEV-004", m("device-by-number-and-uuid", "finds a device by its number and UUID and never compares the fsid", (LOOKUP, "            if d := next((d for d in self.devs if d.magic and (d.sb.devid, d.sb.dev_uuid) == (devid, uuid)), None):\n")))
of("BTRFS-INV-DEV-008", m("num-devices-believed", "asks for as many devices as the super block says", ("        self._fsids = None\n        from btrfscheck import READS_PAST\n",
   "        if len(self.dev_items) != s.num_devices:\n            raise Refused(None, 'another number of devices')\n        self._fsids = None\n        from btrfscheck import READS_PAST\n")))
of("BTRFS-INV-LOG-001", m("log-of-any-generation", "replays the log that the super block names, whatever its generation is", log=[
    ("k = v.block(s.log_root, s.log_root_level, s.generation + 1, None, None, True)", "k = v.block(s.log_root, s.log_root_level, None, None, None, True)"),
    ("v.walk(s.log_root, s.log_root_level, s.generation + 1, None, visit=self.root_blocks.append)", "v.walk(s.log_root, s.log_root_level, None, None, visit=self.root_blocks.append)")]))
of("BTRFS-INV-LOG-002", m("on-behind-the-range", "goes on behind the end of a logged range, wherever that is", log=[('raise Refused("LOG-002", "the ranges of a logged folder come round")', "raise Endless")]))
of("BTRFS-INV-RAID-001", m("pairs-rounded-up", "makes a pair of the stripe that is left over in a RAID10 chunk", ("self.num // 2 if p & RAID10", "(self.num + 1) // 2 if p & RAID10"), lacks=["CHUNK-014"]))
of("BTRFS-INV-RAID-002", m("block-from-one-device", "maps the first byte of a tree block and reads the rest from the same device", (UNIT, "m = min(n, c.length - off, K64 - off % K64 if c.profile & STRIPED and n != self.ns else n)")))
of("BTRFS-INV-SB-008", m("root-of-any-generation", "takes the root tree that lies at the address and never compares its generation", ("if (k.level, k.gen) != (s.root_level, s.generation):", "if False:"),
   ("self.walk(s.root, s.root_level, s.generation, 1,", "self.walk(s.root, s.root_level, None, 1,")))
of("BTRFS-INV-SB-010", m("label-to-the-nul", "reads the label up to a NUL, also behind its field", ("self.label = b[299:555]", "self.label = b[299:]")))
of("BTRFS-INV-SPACE-002, BTRFS-INV-SPACE-005", "judged: only a writer needs these items; a reader that tests them and fails has no other mistake than that test")
of("BTRFS-INV-SPACE-003", "judged: a reader has no use for the quota counts, and shows no number of them")
POINTERS = ('                yield Item(key, k.data(i), k, i)\n', '                if (first is None or key >= first) and (above is None or key < above):\n                    yield Item(key, k.data(i), k, i)\n')
of("BTRFS-INV-TREE-003, BTRFS-INV-TREE-012", m("pointers-believed", "searches by the pointers, so an item outside the range that they give its leaf is not there", POINTERS))
of("BTRFS-INV-TREE-010, BTRFS-INV-TREE-011", "gate: a reader that goes on finds no root folder and fails, or shows a volume without files")


def of_image(slug, case):
    return OF.get(f"{slug} {case}") or OF.get(case) or []


def sources(name=None):
    """{module: source} of the right reader with the changes of a mistake."""
    out = {}
    for mod in ("btrfsread", "btrfscheck", "btrfslog"):
        text = (HERE / f"{mod}.py").read_text(encoding="utf-8")
        if mod == "btrfsread":
            text = text.replace("\n\nclass Tree:\n", HELPERS + "\n\nclass Tree:\n", 1)
        for old, new in ALL[name][1][mod] if name else ():
            if text.count(old) != 1:
                raise ValueError(f"{name}: {mod}.py has {text.count(old)} of {re.sub(chr(10), ' ', old)[:80]!r}")
            text = text.replace(old, new)
        out[mod] = text
    return out


SIBLING = {}                                                   # mistake -> the image whose volume a reader with it must read as the right one does

import mistakes_valid  # noqa: E402,F401  (the readers of the valid images)
