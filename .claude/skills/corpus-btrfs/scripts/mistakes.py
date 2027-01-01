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
DEEP = ('        if depth > 200:\n            raise Bad("folder-in-itself", "a loop", "ELOOP")\n', "")
DEEP_ROOT = ('    if depth > 200:\n        raise Bad("subvolume-in-itself", "a loop", "ELOOP")\n', "")
KIND = "x.update(type=n.kind, inode=n)"
ANY_KIND = ('if KINDS.get(kind) != n.kind:', "if False:")
STUB = "if r is None or ref is None or ref[0] != ino or ref[2] != name or r.refs == 0:"

m("unchecked", "does not make the test, and is an ordinary reader otherwise")

# ---- folders

of("BTRFS-CHK-DIR-013", m("listed-and-not-found", "lists the names by their index, finds a file by the hash of its name, and does not test that they agree"))
of("BTRFS-CHK-DIR-016", m("kind-of-the-entry", "takes an object's kind from its entry, and has a kind `unknown` for a number that it does not know", ANY_KIND,
   ("return path, tid, loc[0], None, depth + 1\n", "return path, tid, loc[0], None, depth + 1 + 1000 * (kind not in KINDS)\n"), ('        above[level:] = [(tid, ino)]', '        odd, depth = depth >= 1000, depth % 1000\n        above[level:] = [(tid, ino)]'),
   (KIND, 'n.kind = "unknown" if odd else n.kind; ' + KIND)))
of("BTRFS-DMG-DIR-017", m("names-in-a-table", "keeps a folder's names in a table and fails when one comes twice", (
    LISTING_ENDS, '        if len({x[0] for x in out}) < len(out):\n            raise Bad(None, "the reader\'s own table")\n' + LISTING_ENDS)))

# ---- references


# ---- inodes

of("BTRFS-CHK-INODE-016", "unchecked")
of("BTRFS-CHK-INODE-019", m("no-kind-is-a-file", "takes a mode whose kind it does not know for a file's", ('S_IFMT.get(self.mode & 0o170000, "unknown")', 'S_IFMT.get(self.mode & 0o170000, "file")'), ANY_KIND))
of("BTRFS-DMG-INODE-018", m("data-makes-a-file", "takes every inode with extents for a regular file", ANY_KIND, (KIND, 'n.kind = "file" if n.kind not in ("dir", "symlink") and t.extents(ino) else n.kind; ' + KIND)))

# ---- extents

INLINE = "e.inline[:min(ss, e.ram)]"
EXTENTS = "return [Extent(it.key[2], it.data) for it in self.of(ino, EXTENT)]"
STORED = "elif e.type == 1 and e.disk or e.comp:"
READING = "        for e in self.extents(ino):\n            if e.off >= n.size:\n"
of("BTRFS-DMG-EXTENT-015", m("inline-below-a-sector", "has a buffer of one sector for an inline item and fails on a longer one", (READING, READING + "                break\n            if e.type == 0 and len(e.inline) > ss:\n                raise Bad(None, 'the buffer is full')\n            if False:\n")))
of("BTRFS-CHK-EXTENT-017", m("other-types-are-regular", "takes a type that it does not know for a regular extent", (STORED, "elif e.type != 2 and e.disk or e.comp:")))
of("BTRFS-CHK-EXTENT-017", "unchecked")


# ---- streams

of("BTRFS-CHK-EXTENT-017", m("unknown-algorithm-is-none", "takes an algorithm that it does not know for none", ("self.comp, self.enc, self.other, self.type = le(b, 0), le(b, 8), b[16] if len(b) > 16 else 0,",
   "self.comp, self.enc, self.other, self.type = le(b, 0), le(b, 8), b[16] if len(b) > 16 and b[16] < 4 else 0,"), ("while at < e.len and", "while at < min(e.len, e.disk_len - e.offset) and"),
   ("m = min(chunk, e.len - at)", "m = min(chunk, e.len - at, e.disk_len - e.offset - at)")))

of("BTRFS-DMG-COMPRESS-014", m("segments-by-number", "lays the n-th LZO segment at n sectors, however long it is", ("part = lzo1x(b[at:at + seg], lzo_worst(ss))", "part = lzo1x(b[at:at + seg], K64 * 2)"),
   ("        if len(part) > ss:\n            raise Bad(\"BTRFS-DMG-COMPRESS-014\", f\"LZO segment of {len(part)} decompressed bytes\")\n        out += part\n", "        out[nth * ss:nth * ss + len(part)] = part\n        nth += 1\n"),
   ("    at, out = 4, bytearray()\n    while at < total:", "    at, out, nth = 4, bytearray(), 0\n    while at < total:")))

# ---- subvolumes

of("BTRFS-CHK-SUBVOL-024", "unchecked")
of("BTRFS-VAL-SUBVOL-008", m("no-root-no-folder", "gives up the folder when one of its subvolumes has no root item", (
    LISTING_ENDS, "        if any(x[1][1] == ROOT and self.v.root(x[1][0]) is None for x in out):\n            raise Bad(None, 'no root item')\n" + LISTING_ENDS)))
of("BTRFS-VAL-SUBVOL-009", m("name-of-the-back-reference", "takes a subvolume's name from its back reference", BY_ENTRY, (
    LISTED, "out.append((root_name(self.v, r[0][1][0], BACKREF, self.id) or r[0][4] if r[0][1][1] == ROOT else r[0][4], r[0][1], r[0][3] & 127))"), (STUB, "if r is None or r.refs == 0:")))
of("BTRFS-VAL-SUBVOL-009", m("name-in-the-references", "finds a subvolume by the name in the root references of the folder", (STUB, "if r is None or r.refs == 0:"), (
    "        if it is None:\n            self.reach(key, key)\n        for r in dir_records(it.data)[0] if it else ():\n            if r[4] == name:\n",
    "        for i in self.v.root_items:\n            if i.key[:2] == (self.id, ROOTREF) and le(i.data, 0) == ino and i.data[18:] == name:\n                return (i.key[2], ROOT, M64), 2\n"
    "        if it is None:\n            self.reach(key, key)\n        for r in dir_records(it.data)[0] if it else ():\n            if r[4] == name:\n")))

# ---- links, attributes, verity

of("BTRFS-DMG-SYMLINK-007", m("target-behind-the-header", "takes what lies behind the header of the first extent item for the target", (
    '                if e and e[0].type != 0:\n                    raise Bad("BTRFS-DMG-SYMLINK-007", "a target in a regular extent", "EUCLEAN")\n                b = b"".join(b for _, b in t.read(ino))\n                x["target"] = b.split(b"\\0")[0]\n',
    '                b = b"".join(b for _, b in t.read(ino)) if not e or e[0].type == 0 else None\n                x["target"] = e[0].b[21:] if b is None else b.split(b"\\0")[0]\n')))
of("BTRFS-CHK-XATTR-010", m("acl-of-any-version", "reads the entries of an ACL of any version and gives them as an ACL of version 2", ('if f := acl_fault(x["xattrs"].get(name)):', 'if (acl_fault(x["xattrs"].get(name)) or "").startswith("version"):\n                    x["xattrs"][name] = b"\\2\\0\\0\\0" + x["xattrs"][name][4:]\n                if f := acl_fault(x["xattrs"].get(name)):')))
of("BTRFS-CHK-XATTR-013", m("acl-unknown-tag-skipped", "drops an ACL entry of a tag it does not know and returns the rest", ('if f := acl_fault(x["xattrs"].get(name)):\n                    del x["xattrs"][name]', 'if (f := acl_fault(x["xattrs"].get(name))) and f.startswith("tags"):\n                    acl = x["xattrs"][name]\n                    x["xattrs"][name] = acl[:4] + b"".join(acl[i:i + 8] for i in range(4, len(acl), 8) if int.from_bytes(acl[i:i + 2], "little") in (1, 2, 4, 8, 16, 32))\n                elif f:\n                    del x["xattrs"][name]')))
of("BTRFS-DMG-XATTR-012", m("name-length-in-a-byte", "keeps the length of an attribute's name in one byte", (
    "return {r[4]: r[5] for it in self.of(ino, XATTR) for r in dir_records(it.data)[0]}", "return {r[4][:r[6] & 255]: r[5] for it in self.of(ino, XATTR) for r in dir_records(it.data)[0]}")))

# ---- the volume

BAD_SECTOR = '        raise Bad("BTRFS-CHK-CSUM-010", f"no copy of the sector at {a} matches its checksum")\n'
of("BTRFS-CHK-CSUM-010", m("bad-sector-is-zeros", "gives zeros in place of a sector that fails its checksum, and no error", (BAD_SECTOR, "        return bytes(self.ss)\n")))
of("BTRFS-DMG-CSUM-011", m("data-not-summed", "returns data without comparing its checksum", ("            if want is None or digest(self.csum_type, b) == want:\n", "            if True:\n")))
EMPTY = ("    while stack:\n        path, tid, ino, stub, depth = stack.pop()\n", '    if v.empty:\n        return [{"path": b"/", "tree": top, "ino": 256, "type": "dir"}]\n    while stack:\n        path, tid, ino, stub, depth = stack.pop()\n')
of("BTRFS-CHK-CSUM-012", m("bad-block-is-empty", "takes a tree block that fails its checksum for one without items, and shows an empty root", ("    _fsids = None\n\n", "    _fsids = None\n    empty = False\n\n"), EMPTY,
   ('                        raise Refused(e.rule, f"tree {t}: {e}") from None\n', "                        self.empty = True\n"), tests=True))
of("BTRFS-CHK-SUPER-013", m("unread-super-is-empty", "goes on with a volume of nothing when the super block fails its checksum", ("    _fsids = None\n\n", "    _fsids = None\n    empty = False\n\n"), EMPTY,
   ('                    raise Refused(rule, f"{d.name}: {text}")\n', "                    self.empty = True\n                    return self\n"), tests=True))
of("BTRFS-DMG-CSUM-014", m("sums-of-the-new-type", "takes the checksums for those of the type that the conversion goes to", ("digest(self.csum_type, b) == want", "digest(3, b)[:len(want)] == want")))
of("BTRFS-CHK-CHUNK-013, BTRFS-CHK-SUPER-014, BTRFS-DMG-TREE-012, BTRFS-DMG-TREE-013", "unchecked")
LOOKUP = "            if d := self.by_uuid.get((devid, uuid, f)):\n"
of("BTRFS-CHK-SUPER-012", m("magic-not-read", "does not test the magic", ("self.magic = self.raw[64:72] == MAGIC", "self.magic = True")))
of("BTRFS-CHK-CSUM-015", m("unknown-checksum-is-crc", "falls back to CRC-32C for an algorithm that it does not know", ('CSUMS = {0: ("crc32c", 4),', 'CSUMS = {4: ("crc32c", 4), 0: ("crc32c", 4),'), ("    if kind == 0:\n        return struct", "    if kind in (0, 4):\n        return struct")))
m("every-entry-counts", "checks the data of every inode, also of one whose flags say that it has no checksums", ("summed, ss = not n.flags & NODATASUM, self.v.ss", "summed, ss = True, self.v.ss"))
m("device-by-number", "finds a device by its number alone", (LOOKUP, "            if d := next((d for d in self.devs if d.magic and d.sb.devid == devid), None):\n"))
of("BTRFS-VAL-RAID-022", m("pairs-rounded-up", "makes a pair of the stripe that is left over in a RAID10 chunk", ("self.num // 2 if p & RAID10", "(self.num + 1) // 2 if p & RAID10"), lacks=["device-extent-mismatch"]))
of("BTRFS-GRD-DIR-020", m("two-dots-are-a-name", "lists a stored entry .. as a file of that name", ('                    if name in (b".", b".."):', '                    if name == b".":')))
of("BTRFS-DMG-SUPER-017", m("label-to-the-nul", "reads the label up to a NUL, also behind its field", ("self.label = b[299:555]", "self.label = b[299:]")))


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
