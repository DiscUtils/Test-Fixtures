"""The mistakes of careless readers that the valid images show; mistakes.py says how they are written. Imported by it, not run."""
from mistakes import ANY_KIND, BY_ENTRY, KIND, LISTED, LOOKUP, READING, SIBLING, STORED, STUB, m, of

CASE = lambda s: ", ".join(f"BTRFS-{x}" for x in s.split())  # noqa: E731


def case(ids, *names, sibling=None):
    of(CASE(ids), *names)
    if sibling:
        for n in names:
            SIBLING[n] = sibling


def refusing(name, what, where, test, lacks=(), error="Refused"):
    """A reader that ends with an error for `test`, in front of the line `where`."""
    line = where.strip("\n").split("\n")[0]
    pad = line[:len(line) - len(line.lstrip())]
    return m(name, what, (where, f"{pad}if {test}:\n{pad}    raise {error}(None, {name!r})\n{where}"), lacks=lacks)


OPENED = "        self.array = s.array()\n"                      # the super block is read, no tree yet
MAPPED = "        self._fsids = None\n        from btrfscheck import READS_PAST\n"        # the chunk tree is read
ROOTED = '        if not any(k[0] == 5 for k in self.roots):\n            self.fault("TREE-011"'     # the root tree is read
CHUNKED = "        c.sick = bool(f)\n"                          # a chunk item is read
BLOCKED = "        memo = (lg, level, gen, owner, first)\n"
SECTOR = "        seen = self.candidates(a, self.ss)\n"
BY_KIND = "        self.profile = 1 << (self.type & PROFILE).bit_length() >> 1   # of two bits the higher one counts, as for Linux\n"
PARITY = "        if c.parity:\n            row, col, r = c.place(off)"
DATA = "yield e.off + at, self.v.data(e.disk + e.offset + at, m, summed)[:n.size - e.off - at]"
MEMBER = "        d = self.device(devid, uuid)\n        return d.read(off + at, n) if d else None"
XATTRS = "return {r[4]: r[5] for it in self.of(ino, XATTR) for r in dir_records(it.data)[0]}"
TARGET = 'x["target"] = b.split(b"\\0")[0]'
LABEL = "self.label = b[299:555]"
FSIDS = "        for f in fsids:\n"
INLINED = "if e.comp else e.inline[:min(ss, e.ram)]"
PER_CHUNK = "            k = self.block(s.root, None, None, 1,"
FIRST_OF = "            first = next(c for c in self.chunks.values() if c.type & DATA)\n            for c in self.chunks.values():\n                if c.type & DATA:\n                    {}\n"
as_profile = lambda a, b: (BY_KIND, BY_KIND + f"        self.profile = {b} if self.profile == {a} else self.profile\n")  # noqa: E731

# ---- the super block, the chunk map and the trees

case("SB-001", m("newest-copy", "takes the super block copy of the highest generation", ("self.raw = self.read(SUPER, 4096) or bytes(4096)",
     "self.raw = max((b for b in (self.read(o, 4096) for o in COPIES) if b and b[64:72] == MAGIC), key=lambda b: le(b, 72), default=bytes(4096))"), lacks=["SB-009"]))
case("SB-002", m("roots-of-a-backup", "takes the roots of the backup slot of the commit before", (OPENED,
     "        old = next((b for b in s.backups() if b['root_gen'] == s.generation - 1), None)\n        if old:\n            s.root, s.root_level, s.generation = old['root'], old['root_level'], old['root_gen']\n" + OPENED)))
case("SB-003", m("sector-of-4096", "takes 4096 bytes for the sector", ("self.ss, self.ns, self.csum_type = self.sb.sectorsize,", "self.ss, self.ns, self.csum_type = 4096,")))
case("SB-004 DEV-003", m("size-of-the-disk", "takes the first disk's length for the volume's size", ("        self.items_dev = {}      ", "        self.sb.total_bytes = self.main.size\n        self.items_dev = {}      ")))
case("SB-005", m("label-of-256-bytes", "takes all bytes of the label's field", (LABEL, 'self.label = b[299:555].replace(b"\\0", b" ") if b[299] else bytes(256)'), lacks=["SB-010"]), sibling="btrfs-one-file")
case("SB-006", refusing("unknown-compat-bit", "refuses a bit that it does not know in compat or compat_ro", OPENED, "s.compat_flags or s.compat_ro_flags >> 4"))
case("SB-007", refusing("flags-of-a-new-volume", "refuses super flags other than WRITTEN", OPENED, "s.flags != 1"))
case("SB-008", m("label-as-utf-8", "decodes the label as UTF-8", (LABEL, 'self.label = b[299:555].decode("utf-8", "replace").encode()')))
case("SB-009", m("copy-at-64-mib", "reads the super block copy at 64 MiB", ("self.raw = self.read(SUPER, 4096) or bytes(4096)", "self.raw = self.read(COPIES[1], 4096) or bytes(4096)"), lacks=["SB-009"]))
case("SB-010", refusing("size-of-whole-sectors", "refuses a size that is no multiple of the sector", OPENED, "s.total_bytes % s.sectorsize"))
case("SB-011", refusing("a-partitioned-disk", "takes 55 AA at byte 510 for a partition table", OPENED, 'self.main.read(510, 2) == b"\\x55\\xaa"'))

case("CHUNK-001", m("chunk-root-on-the-disk", "takes the addresses of the chunk tree for places on the disk", ("        out = [(f\"copy {k + 1}\", self.column", "        if c.type & SYSTEM:\n            return [('disk', self.main.read(c.start + off, n))]\n        out = [(f\"copy {k + 1}\", self.column")))
case("CHUNK-002", m("first-entry-of-the-array", "reads the first entry of the system chunk array alone", ("            if key[1] != CHUNK:\n                break\n            at += 17 + n", "            break")))
ONE_CHILD = m("one-child", "reads the first child of a node alone", ("        for i in range(k.n):\n            p, g = k.ptr(i)", "        for i in range(1):\n            p, g = k.ptr(i)"))
case("CHUNK-003 TREE-005", ONE_CHILD)
case("CHUNK-004", refusing("addresses-end-with-the-disk", "holds a logical address against the disk's length", "        i = bisect_right(self.starts, lg) - 1\n", "lg >= self.main.size"))
case("CHUNK-005", refusing("stripe-in-the-first-mib", "takes a stripe in the first MiB for a broken one", CHUNKED, "any(o < 1 << 20 for _, o, _ in c.stripes)"))
case("CHUNK-006", refusing("one-type-in-a-chunk", "expects one type bit in a chunk", CHUNKED, "c.type & 7 not in (1, 2, 4)"))
case("CHUNK-007", m("one-profile-for-all-data", "takes the profile of the first data chunk for all", (PER_CHUNK, FIRST_OF.format("c.profile = first.profile") + PER_CHUNK), lacks=["CHUNK-014"]))
case("CHUNK-008", refusing("sub-stripes-of-0", "divides by the sub_stripes of every chunk", CHUNKED, "c.sub == 0"))
case("CHUNK-009", m("stripe-from-the-address", "takes the stripe from the logical address and not from the offset in the chunk", ("nr // self.data, nr % self.data, r", "nr // self.data, (self.start + off) // K64 % self.data, r")))
case("CHUNK-010", m("addresses-of-32-bits", "keeps a logical address in 32 bits", ("        i = bisect_right(self.starts, lg) - 1\n", "        lg &= 0xFFFFFFFF\n        i = bisect_right(self.starts, lg) - 1\n")))
case("CHUNK-011", refusing("stripes-up-to-32", "has room for 32 stripes", CHUNKED, "c.num > 32"))
case("CHUNK-012", refusing("super-blocks-device-size", "holds the chunks' places against the super block's copy of the device item", CHUNKED, "any(o + c.per_dev > self.sb.dev_total for _, o, _ in c.stripes)"))

case("TREE-001", m("pointers-in-item-stride", "reads the pointers of a node in the stride of items", ("o = 101 + 33 * i\n        return le(self.b, o + 17), le(self.b, o + 25)", "o = 101 + 25 * i\n        return le(self.b, o + 17), le(self.b, o + 25)")))
case("TREE-002", m("item-data-from-the-block", "takes an item's data offset from the start of the block", ("return 101 + le(self.b, o + 17, 4), le(self.b, o + 21, 4)", "return le(self.b, o + 17, 4), le(self.b, o + 21, 4)"), lacks=["TREE-009"]))
case("TREE-003", m("items-until-zeros", "follows the item headers of a leaf until zeros, also behind the count", ("            for i in range(k.n):\n                key = k.key(i)\n                if above", "            for i in range((self.ns - 101) // 25):\n                key = k.key(i)\n                if not any(k.b[101 + 25 * i:126 + 25 * i]):\n                    break\n                if above")))
case("TREE-004", "judged: this reader keeps the items in a table and never searches a tree on the disk")
case("TREE-006", m("last-item-of-a-leaf", "lands on the next leaf when it looks for an offset inside an extent whose item is the last of its leaf", (READING,
     "        for e, it in zip(self.extents(ino), self.of(ino, EXTENT)):\n            if e.type and e.len > ss and it.leaf and it.slot == it.leaf.n - 1:\n                raise Bad(None, 'no extent there')\n            if e.off >= n.size:\n")))
case("TREE-007", m("generation-of-the-parent", "expects every block to have its parent's generation", ("yield from self.walk(p, k.level - 1, g,", "yield from self.walk(p, k.level - 1, k.gen,")))
case("TREE-008", refusing("flags-of-a-new-block", "compares the whole flags word of a block with that of a new one", "        k = Block(b, lg)\n        w = CSUMS[self.csum_type][1]\n", "le(b, 56, 7) != 1"))
case("TREE-009", refusing("unknown-item-type", "ends at an item type that it does not know", "                yield Item(key, k.data(i), k, i)\n", "key[1] not in KNOWN_TYPES and key[1]"))
case("TREE-010", refusing("blocks-at-multiples", "wants every tree block at a multiple of the node size", BLOCKED, "lg % self.ns"))

case("CSUM-001", m("another-first-value", "computes CRC-32C from another first value", ("return crc_raw(0xFFFFFFFF, b) ^ 0xFFFFFFFF", "return crc_raw(0, b)")), sibling="btrfs-csum-sha256")
case("CSUM-002", m("xxhash-of-4-bytes", "takes 4 bytes for each checksum of xxhash64", ('1: ("xxhash64", 8)', '1: ("xxhash64", 4)')))
case("CSUM-003", m("sha256-of-4-bytes", "takes 4 bytes for each checksum of SHA-256", ('2: ("sha256", 32)', '2: ("sha256", 4)')))
case("CSUM-004", m("blake2-is-sha256", "takes SHA-256 for BLAKE2b", ("hashlib.blake2b(b, digest_size=32).digest()", "hashlib.sha256(b).digest()")))
case("CSUM-005", m("all-32-bytes", "compares all 32 bytes of a block's checksum field", ("        if digest(self.csum_type, b[32:]) != b[:w]:\n", '        if digest(self.csum_type, b[32:]).ljust(32, b"\\0") != b[:32]:\n')))
case("CSUM-006", m("item-at-the-address", "looks only for a checksum item keyed at the extent's address", ("        out, w = [], CSUMS[self.csum_type][1]\n", "        if lg not in self._sum_at:\n            return [None] * sectors\n        out, w = [], CSUMS[self.csum_type][1]\n")))
case("CSUM-007", m("first-checksum-item", "reads all checksums from the first item", ("            self._sums.sort(key=lambda x: x[0])\n", "            self._sums = sorted(self._sums, key=lambda x: x[0])[:1]\n")))
case("CSUM-008", "every-entry-counts")
case("CSUM-009", m("checksum-by-the-device-byte", "looks up a checksum by the byte of the device", ("self.sums(a, n // self.ss) if summed", "self.sums(self.chunk(a).stripes[0][1] + a - self.chunk(a).start, n // self.ss) if summed")))

# ---- accounting

case("SPACE-001 SPACE-002", "judged: a reader has no use for the extent tree and the free space tree; only one that parses them for no need would fail")
case("SPACE-003", refusing("item-type-0", "refuses an item of type 0 in the root tree", ROOTED, "any(it.key[1] == 0 for it in self.root_items)"))
case("SPACE-004", refusing("quota-tree-unknown", "refuses a volume with a quota tree", ROOTED, "any(k[0] == 8 for k in self.roots)"))
case("SPACE-005", m("relocation-tree-for-the-subvolume", "takes a subvolume's relocation tree for the subvolume", ("        at = [k for k in self.roots if k[0] == tree]\n", "        if (RELOC, tree) in self.roots:\n            r, old = self.roots[max(k for k in self.roots if k[0] == tree)], self.roots[RELOC, tree]\n            r.bytenr, r.level, r.generation = old.bytenr, old.level, old.generation\n            return r\n        at = [k for k in self.roots if k[0] == tree]\n")))
case("SPACE-006", refusing("device-with-errors-dropped", "takes no device whose statistics count an error", "        if s.log_root and self.replay:\n", "any(it.key[1] == PERSISTENT and any(it.data) for it in self.tree(4).items)"))

# ---- devices

ALL_DEVICES = refusing("all-devices", "asks for every device that the volume names", MAPPED, "any(self.device(i, u) is None for i, (u, _, _) in self.items_dev.items())")
case("DEV-020 RAID-018 RAID-022", ALL_DEVICES)
case("DEV-018", refusing("target-must-be-there", "asks for the target of a running replace", "        if s.log_root and self.replay:\n", "le(self.tree(4).get(0, REPLACE, 0) or bytes(72), 32) == 1 and not any(d.sb.devid == 0 for d in self.group)"))
case("DEV-001", "judged: with RAID1 the first device holds every byte, so a reader that opens it alone shows the right files; the images of RAID0 catch it")
case("DEV-002", m("device-by-its-place", "takes the device number less 1 for the place in the list", (LOOKUP, "            if d := self.devs[devid - 1] if 0 < devid <= len(self.devs) else None:\n")))
FIRST_DISK = m("first-disk-decides", "takes the super block of the first disk for the volume's, however old it is", ("self.main = max(group, key=lambda d: d.sb.generation) if group else first", "self.main = first"))
case("DEV-004", FIRST_DISK)
case("DEV-007", m("older-super-block", "takes the older super block, that of a disk that belongs no longer", ("self.main = max(group, key=lambda d: d.sb.generation) if group else first", "self.main = min(group, key=lambda d: d.sb.generation) if group else first")))
case("DEV-005", m("last-disk-of-a-number", "takes the disk that comes last of two with one number, and its state", ("if k not in self.by_uuid or d.sb.generation > self.by_uuid[k].sb.generation:", "if True:"),
     ("self.main = max(group, key=lambda d: d.sb.generation) if group else first", "self.main = group[-1]")))
case("DEV-006", m("newest-disk-of-an-fsid", "takes disks of one fsid for one volume and the last of them for its newest state", ("self.main = max(group, key=lambda d: d.sb.generation) if group else first", "self.main = [d for d in self.devs if d.magic and d.sb.fsid == first.sb.fsid][-1]"),
     ("if k not in self.by_uuid or d.sb.generation > self.by_uuid[k].sb.generation:", "if True:")))
case("DEV-008", m("fsid-is-the-new-one", "holds device items and tree blocks against the fsid and not metadata_uuid", ("self.metadata_uuid if self.incompat_flags >> 10 & 1 else self.fsid", "self.fsid")))
case("DEV-009", m("half-changed-is-whole", "ignores the flag of a change of the fsid that did not end", ("if self.strict and d.sb.flags >> 36 & 1:", "if False:")))
case("DEV-010", refusing("seeding-unknown", "refuses the super flag of a seed", OPENED, "s.flags >> 32 & 1"))
case("DEV-011", m("one-fsid", "asks for the volume's own fsid in every device item and tree block", ("{self.sb.meta_fsid} | {x[1] for x in self.items_dev.values()} | {d.sb.meta_fsid for d in self.devs if d.magic and d.sb.flags >> 32 & 1}", "{self.sb.meta_fsid}"), (FSIDS, "        for f in [self.sb.meta_fsid]:\n"),
     ("                if fsid != self.sb.meta_fsid and self.device(devid, uuid) is None:\n", "                if False:\n")))
case("DEV-012", m("seeds-of-one-level", "looks for seeds one level deep", (FSIDS, "        known = list(dict.fromkeys(x[1] for _, x in sorted(self.items_dev.items(), reverse=True)))[:2]\n        for f in [f for f in fsids if f in known or not known]:\n"),
     ("                if fsid != self.sb.meta_fsid and self.device(devid, uuid) is None:\n", "                if False:\n")))
case("DEV-013", m("one-disk-is-the-seed", "takes one disk for the whole seed", (FSIDS, "        for f in fsids:\n            if f != self.sb.meta_fsid and devid != min(i for i, x in self.items_dev.items() if x[1] == f):\n                continue\n"),
     ("                if fsid != self.sb.meta_fsid and self.device(devid, uuid) is None:\n", "                if False:\n")))
case("DEV-014", "gate: a reader that goes on without the seed fails at the first tree block that lies on it")
case("DEV-015", m("replaced-disk-is-it", "takes the replaced disk, whose super block lacks only its magic, for the member", ("self.magic = self.raw[64:72] == MAGIC", "self.magic = True"), ("if k not in self.by_uuid or d.sb.generation > self.by_uuid[k].sb.generation:", "if True:"),
     ("self.main = max(group, key=lambda d: d.sb.generation) if group else first", "self.main = group[-1]"), lacks=["SB-001"]))
case("DEV-016", refusing("device-0", "refuses the device number 0", MAPPED, "0 in self.items_dev or any(d.sb.devid == 0 for d in self.group)"))
case("DEV-017", m("target-for-the-source", "reads the stripes of the missing source from the target of the replace", (MEMBER, "        d = self.device(devid, uuid) or next((d for d in self.devs if d.magic and d.sb.devid == 0), None)\n        return d.read(off + at, n) if d else None")))
case("DEV-019", "device-by-number")

# ---- profiles

for ids, name, bit, least in (("RAID-004", "raid0-of-two", "RAID0", 2), ("RAID-009", "raid10-of-four", "RAID10", 4), ("RAID-011", "raid5-of-three", "RAID5", 3), ("RAID-013", "raid6-of-four", "RAID6", 4)):
    case(ids, refusing(name, f"asks for {least} stripes in a {bit} chunk", CHUNKED, f"c.profile == {bit} and c.num < {least}"))
case("RAID-001", m("one-device-for-all", "reads every chunk from the first device", (MEMBER, "        return self.main.read(off + at, n)")))
case("RAID-002", m("dup-is-striped", "takes the two stripes of a DUP chunk for striping", as_profile("DUP", "RAID0")), sibling="btrfs-single-two")
case("RAID-003", m("run-from-one-stripe", "reads an extent on from its first stripe", ("            out.append(self.sector(a + i * self.ss, w))\n",
     "            c = self.chunk(a)\n            j, at = c.copies(a - c.start)[0]\n            b = self.column(c, j, at + i * self.ss, self.ss) or bytes(self.ss)\n            if w is not None and digest(self.csum_type, b) != w:\n                raise Bad('CSUM-001', 'checksum')\n            out.append(b)\n")))
case("RAID-005", m("raid1-is-striped", "takes the two stripes of a RAID1 chunk for striping", as_profile("RAID1", "RAID0")))
case("RAID-006", m("stripe-n-is-device-n", "takes the n-th stripe for the n-th device", (MEMBER, "        d = next((d for d in self.devs if d.magic and d.sb.devid == j + 1), None)\n        return d.read(off + at, n) if d else None"),
     ("return [(j, off) for j in range(len(self.stripes))]", "return [(j, off) for j in range(1 if p & RAID1 else len(self.stripes))]")))
case("RAID-007", refusing("raid1c34-unknown", "does not know the profiles of three and four copies", CHUNKED, "c.type & (RAID1C3 | RAID1C4)"))
case("RAID-008", m("raid10-is-raid0", "goes over all stripes of a RAID10 chunk in turn", as_profile("RAID10", "RAID0")))
case("RAID-010", m("parity-in-one-place", "does not turn the parity with the rows", ("((col + row) % self.num if self.parity else col, at)", "(col, at)"), ("get = lambda k: self.column(c, (k + row) % c.num, at, n)", "get = lambda k: self.column(c, k, at, n)")))
case("RAID-012", m("raid6-has-one-parity", "takes a RAID6 chunk for one with one parity", ("return 1 if self.profile & RAID5 else 2 if self.profile & RAID6 else 0", "return 1 if self.profile & (RAID5 | RAID6) else 0"), lacks=["CHUNK-014"]))
case("RAID-014", m("stripes-of-the-last-chunk", "takes the stripe count of the last data chunk for all", (PER_CHUNK, FIRST_OF.replace("self.chunks.values() if", "reversed(list(self.chunks.values())) if").format("c.num = first.num") + PER_CHUNK)))
of("btrfs-raid1-damaged BTRFS-RAID-015", m("first-copy-alone", "reads the first copy alone", (SECTOR, "        seen = self.candidates(a, self.ss)[:1]\n")))
of("btrfs-raid1c3-damaged BTRFS-RAID-015", m("two-copies-at-most", "tries two copies and gives up", (SECTOR, "        seen = self.candidates(a, self.ss)[:2]\n")))
case("RAID-016", m("parity-for-missing-alone", "rebuilds from the parity only when a device is missing", (PARITY, "        if c.parity and out[0][1] is None:\n            row, col, r = c.place(off)")))
P_ALONE = m("p-alone", "rebuilds one column of a RAID6 row at most, with P", ("q = get(c.data + 1) if c.parity == 2 else None", "q = None"))
case("RAID-017 RAID-021", P_ALONE)
case("RAID-019", refusing("one-missing-at-most", "allows one missing device", MAPPED, "sum(self.device(i, u) is None for i, (u, _, _) in self.items_dev.items()) > 1"))
case("RAID-020", m("no-parity", "never uses the parity", (PARITY, "        if False:\n            row, col, r = c.place(off)")))
case("RAID-023", m("q-in-the-sum", "rebuilds with every column that is left, Q too", ("q = get(c.data + 1) if c.parity == 2 else None", "q = get(c.data + 1) if c.parity == 2 else None\n            p, q = xor(p, q) if p and q else p, None")))

# ---- folders and names

case("DIR-001", m("both-kinds-of-entries", "lists the entries by index and by hash", ("        for it in self.of(ino, DIRINDEX):\n", "        for it in self.of(ino, DIRINDEX) + self.of(ino, DIRITEM):\n")), sibling="btrfs-one-file")
case("DIR-002", m("plain-crc-of-names", "hashes a name with the plain CRC-32C", ("def name_hash(name, seed=0xFFFFFFFE):\n    return crc_raw(seed, name)", "def name_hash(name, seed=0xFFFFFFFE):\n    return crc32c(name)")))
case("DIR-003", m("first-record-of-a-hash", "compares only the first record of a DIR_ITEM", ("for r in dir_records(it.data)[0] if it else ():", "for r in dir_records(it.data)[0][:1] if it else ():")))
case("DIR-004", m("on-into-the-next-inode", "lists on from an empty folder into the next inode's entries", BY_ENTRY, ("        for it in self.of(ino, DIRINDEX):\n", "        for it in self.of(ino, DIRINDEX) or [i for i in self.items if i.key[0] > ino and i.key[1] == DIRINDEX][:3]:\n")))
case("DIR-005", m("indexes-without-gaps", "counts the indexes up and stops at the first gap", ("            if it.key[2] >= 2 and r:\n", "            if it.key[2] != 2 + len(out):\n                break\n            if it.key[2] >= 2 and r:\n")))
case("DIR-006", m("special-files-are-files", "knows files, folders and links, and takes every other kind for a file", (KIND, 'n.kind = n.kind if n.kind in ("dir", "symlink") else "file"; ' + KIND), ANY_KIND))
case("DIR-007", m("whole-type-byte", "compares the whole type byte of an entry", (LISTED, "out.append((r[0][4], r[0][1], r[0][3]))"), ("return r[1], r[3] & 127", "return r[1], r[3]")))
case("DIR-008", m("names-of-254-bytes", "cuts a name of 255 bytes", BY_ENTRY, (LISTED, "out.append((r[0][4][:254], r[0][1], r[0][3] & 127))")))
case("DIR-009", m("names-as-utf-8", "decodes names as UTF-8 and opens them by what it decoded", (LISTED, 'out.append((r[0][4].decode("utf-8", "replace").encode(), r[0][1], r[0][3] & 127))')))
case("DIR-010", m("names-without-case", "finds a name without regard to case", ("        it = self.at.get(key := (ino, DIRITEM, name_hash(name)))\n",
     '        import unicodedata\n        same = lambda x: unicodedata.normalize("NFC", x.decode("utf-8", "replace")).casefold()\n        for i in self.of(ino, DIRITEM):\n            for r in dir_records(i.data)[0]:\n                if same(r[4]) == same(name):\n                    return r[1], r[3] & 127\n'
     "        it = self.at.get(key := (ino, DIRITEM, name_hash(name)))\n")))
case("DIR-011", "judged: a listing shows the link count as it is stored; a walk that stops by it only leaves names out")
case("DIR-012", m("index-of-32-bits", "keeps the index of an entry in 32 bits", ("            if it.key[2] >= 2 and r:\n", "            if it.key[2] & 0xFFFFFFFF >= 2 and r:\n")))

NAME = "out.append((by_ref(self, r, ino, it.key[2], {!r}), r[0][1], r[0][3] & 127))"
case("LINK-001", m("paths-of-1024-bytes", "has room for a path of 1024 bytes", ('                    p = path.rstrip(b"/") + b"/" + name\n', '                    p = path.rstrip(b"/") + b"/" + name\n                    if len(p) > 1024:\n                        raise Bad(None, "too long")\n')))
case("LINK-002", m("first-name-of-a-reference", "reads only the first name of a reference item", BY_ENTRY, (LISTED, NAME.format("first record"))))
case("LINK-003", m("first-reference-item", "takes the name from the first reference item of an inode, whatever folder it is for", BY_ENTRY, (LISTED, NAME.format("first item"))))
case("LINK-004 LINK-006", m("no-extref", "reads INODE_REF alone, and shows an inode without one by its number", BY_ENTRY, (LISTED, NAME.format("no extref"))))
case("LINK-005", m("first-record-of-an-extref", "reads only the first record of an INODE_EXTREF item", BY_ENTRY, (LISTED, NAME.format("first extref"))))

# ---- inodes

OWNER = "le(b, 44, 4), le(b, 48, 4), le(b, 52, 4), le(b, 56)"
TIMES = 'for o in (112, 124, 136, 148))'
SECONDS = '((int.from_bytes(b[o:o + 8], "little", signed=True), le(b, o + 8, 4)) for o in'
SEEN = "            x.update(type=n.kind, inode=n)\n"
case("INODE-001", m("owner-of-16-bits", "reads owner and group as 16 bits", (OWNER, "le(b, 44, 2), le(b, 48, 2), le(b, 52, 4), le(b, 56)")))
case("INODE-002", m("mode-of-9-bits", "masks the mode with 0777", (OWNER, "le(b, 44, 4), le(b, 48, 4), le(b, 52, 4) & 0o170777, le(b, 56)")))
case("INODE-003", m("blocks-from-the-size", "computes the blocks of a file from its size", (KIND, 'n.nbytes = -(-n.size // 4096) * 4096 if n.kind == "file" and n.size > 2048 else n.nbytes; ' + KIND)))
case("INODE-004", m("times-in-another-order", "takes the four times in another order", (TIMES, "for o in (112, 136, 124, 148))")), sibling="btrfs-one-file")
case("INODE-005", m("seconds-of-32-bits", "keeps the seconds in 32 bits with a sign", (SECONDS, '((int.from_bytes(b[o:o + 4], "little", signed=True), le(b, o + 8, 4)) for o in')))
case("INODE-006", m("seconds-without-a-sign", "reads the seconds without a sign", (SECONDS, '((int.from_bytes(b[o:o + 8], "little"), le(b, o + 8, 4)) for o in')))
case("INODE-007", refusing("years-to-9999", "makes a date that ends with the year 9999", SEEN, "max(n.mtime[0], n.atime[0], n.ctime[0], n.otime[0]) > 253402300799", error="Bad"))
case("INODE-008", refusing("nanoseconds-in-a-second", "makes a date of nanoseconds and fails where they are more than a second", SEEN, "max(n.mtime[1], n.atime[1], n.ctime[1], n.otime[1]) >= 10 ** 9", error="Bad"))
case("INODE-009", m("inode-of-32-bits", "keeps 32 bits of an inode number", ("    if loc[1] == INODE:\n", "    if loc[1] == INODE:\n        loc = (loc[0] & 0xFFFFFFFF, INODE, 0)\n")))
case("INODE-010", "judged: a listing shows the bits as they are stored; what a program calls them is not in this reader")
case("INODE-011", m("compressed-by-the-inode", "takes an extent for compressed only when the inode has the flag", (READING, "        for e in self.extents(ino):\n            e.comp = e.comp if n.flags & COMPRESSED else 0\n            if e.off >= n.size:\n")))
case("INODE-012", refusing("flags-of-64-bits", "tests the flags as one word of 64 bits", SEEN, "n.flags >> 32", error="Bad"))
case("INODE-013", m("device-number-of-16-bits", "decodes a device number as eight bits each", (OWNER, "le(b, 44, 4), le(b, 48, 4), le(b, 52, 4), le(b, 56, 1) | (le(b, 56) >> 20 & 255) << 20")))
case("INODE-014", m("orphans-refused", "refuses a tree with an orphan item", ("        self.items = items\n", "        if tree >= 5 and tree != 7 and any(it.key[:2] == (ORPHANS, ORPHAN) for it in items):\n            raise Bad(None, 'an orphan')\n        self.items = items\n")))
case("INODE-015", m("numbers-of-the-driver-refused", "refuses an inode number above the range of files", ("        self.items = items\n", "        if tree >= 5 and tree != 7 and any(it.key[0] == FREEINO for it in items):\n            raise Bad(None, 'an inode number')\n        self.items = items\n")))

# ---- extents

case("FILE-001", m("inline-as-regular", "reads the bytes of an inline item as an address and lengths", ("        if self.type == 0:\n            self.inline, self.len = b[21:], self.ram\n", "        if self.type == 0:\n            self.type = 1\n            self.inline, (self.disk, self.disk_len, self.offset, self.len) = None, (le(b, 21 + 8 * i) for i in range(4))\n")), sibling="btrfs-high-addresses")
case("FILE-002", m("inline-of-2048-bytes", "takes 2048 for the limit of inline data", (READING, "        for e in self.extents(ino):\n            if e.type == 0 and e.ram > 2048:\n                raise Bad(None, 'inline')\n            if e.off >= n.size:\n")))
case("FILE-003", m("size-of-the-inline-data", "ends a file where its inline data ends", (KIND, 'n.size = min([n.size] + [e.ram for e in t.extents(ino) if e.type == 0]) if n.kind == "file" else n.size; ' + KIND)))
case("FILE-004", m("address-is-a-device-byte", "takes the address of an extent for a byte of the device", (SECTOR, "        seen = [('device', self.main.read(a, self.ss) or bytes(self.ss))]\n")))
case("FILE-005", m("on-from-the-first-extent", "reads on from the first extent's address", (DATA, DATA.replace("e.disk + e.offset + at", "self.extents(ino)[0].disk + self.extents(ino)[0].offset + e.off + at"))))
case("FILE-006", m("whole-extents", "returns whole extents, past the end of the file", (KIND, 'n.size = max([n.size] + [e.off + e.len for e in t.extents(ino) if e.type == 1 and e.disk]) if n.kind == "file" else n.size; ' + KIND)))
case("FILE-007", m("preallocated-is-data", "returns what lies in a preallocated extent", (STORED, "elif e.disk or e.comp:"), (DATA, DATA.replace("m, summed)", "m, summed and e.type == 1)"))))
case("FILE-008", m("written-in-part-is-written", "takes a preallocated extent for written when a part of it is", (READING, "        written = {e.disk for e in self.extents(ino) if e.type == 1}\n        for e in self.extents(ino):\n            old = e.type == 2 and e.disk in written\n            e.type = 1 if old else e.type\n            if e.off >= n.size:\n"),
     (DATA, DATA.replace("m, summed)", "m, summed and not old)"))))
case("FILE-009", m("address-0-is-mapped", "maps the address 0 of a hole through the chunks", (STORED, "elif e.type == 1 or e.comp:")))
case("FILE-010", "appended")
case("FILE-011", m("offset-ignored", "returns the start of an extent for its later part", (DATA, DATA.replace("e.disk + e.offset + at", "e.disk + at"))))
case("FILE-012", m("lengths-must-be-equal", "expects ram_bytes and disk_num_bytes to be equal", (READING, "        for e in self.extents(ino):\n            if e.type == 1 and not e.comp and e.disk and e.ram != e.disk_len:\n                raise Bad(None, 'lengths')\n            if e.off >= n.size:\n")))
case("FILE-013", m("file-offset-is-the-address", "takes the converted file for a plain copy of the device", (DATA, DATA.replace("e.disk + e.offset + at, m, summed", "e.off + at, m, False"))))
case("FILE-014", m("address-and-offset-of-0", "tests address plus offset for a hole", (STORED, "elif e.type == 1 and e.disk + e.offset or e.comp:")))

# ---- streams

STREAM = ("self.comp, self.enc, self.other, self.type = le(b, 0), le(b, 8), b[16] if len(b) > 16 else 0,", "self.comp, self.enc, self.other, self.type = le(b, 0), le(b, 8), 0,")
UNPACK = "e.offset + e.len, v.ss)[e.offset:]"
case("COMP-001", m("stream-is-the-data", "returns the stored bytes of a compressed extent", STREAM, ("while at < e.len and", "while at < min(e.len, e.disk_len - e.offset) and"), ("m = min(chunk, e.len - at)", "m = min(chunk, e.len - at, e.disk_len - e.offset - at)"), lacks=["FILE-002"]))
case("COMP-002", m("lzo-total-is-a-segment", "takes the first word of an LZO extent for a segment's length", ("    at, out = 4, bytearray()\n    while at < total:", "    at, out = 0, bytearray()\n    while at < total:")))
case("COMP-003", m("lzo-without-padding", "reads a segment's length over the end of a sector", ("        if left < 4:\n", "        if False:\n")))
case("COMP-004", m("frame-ends-with-the-extent", "asks for the zstd frame to end where the extent ends", ("            return d.decompress(b)[:want]\n", "            out = d.decompress(b)\n            if d.unused_data and not inline:\n                raise Bad(None, 'bytes behind the frame')\n            return out[:want]\n")))
case("COMP-005", m("first-algorithm-for-all", "takes the first extent's algorithm for the whole file", (READING, "        one = next((e.comp for e in self.extents(ino) if e.comp), 0)\n        for e in self.extents(ino):\n            e.comp = one if e.comp else 0\n            if e.off >= n.size:\n")))
case("COMP-006", m("offset-into-a-stream-ignored", "returns the start of a decompressed extent for its later part", (UNPACK, "e.offset + e.len, v.ss)[:e.len]")))
case("COMP-008 SYMLINK-004", m("inline-stream-is-the-data", "returns the stream of an inline item", (INLINED, "if False else e.inline[:ss]"), ("if e.comp and len(b) < min(e.ram, ss):", "if False:")))
case("COMP-007", m("stream-as-long-as-ram-bytes", "fails where a zlib stream yields less than the item says", ("if len(out) < want and not d.eof:", "if len(out) < want:")))
case("COMP-009", m("codecs-by-the-feature-bits", "refuses LZO where the feature bits do not name it", (READING, "        for e in self.extents(ino):\n            if e.comp == 2 and not self.v.sb.incompat_flags >> 3 & 1:\n                raise Bad(None, 'no LZO here')\n            if e.off >= n.size:\n")))
case("COMP-010", m("compressed-by-the-lengths", "takes an extent of two equal lengths for uncompressed", ("        self.end = off + self.len\n\n\nclass RootItem", "        if self.type == 1 and self.disk_len == self.ram:\n            self.comp = 0\n        self.end = off + self.len\n\n\nclass RootItem")))
case("COMP-011", m("segments-of-a-sector", "gives an LZO segment one sector of room", ("if seg > lzo_worst(ss):", "if seg > ss:")))
case("COMP-012", m("stream-of-ram-bytes", "reads at most ram_bytes of a stream", ("v.data(e.disk, e.disk_len, summed)", "v.data(e.disk, min(e.disk_len, e.ram), summed)")))

# ---- links and attributes

case("SYMLINK-001", m("target-with-the-header", "returns the item's header with the target", (TARGET, 'x["target"] = e[0].b')))
case("SYMLINK-002", m("target-with-its-nul", "takes the length of a target from the item", (TARGET, 'x["target"] = e[0].inline')))
case("SYMLINK-003", m("target-of-255-bytes", "has room for a target of 255 bytes", (TARGET, 'x["target"] = b[:255]')))
case("SYMLINK-005", m("target-as-utf-8", "decodes a target as UTF-8", (TARGET, 'x["target"] = b.decode("utf-8", "replace").encode()')))
case("SYMLINK-006", "judged: this reader shows a link's target and follows none")
case("XATTR-001", m("prefix-cut-off", "leaves out the prefix of an attribute's name", (XATTRS, XATTRS.replace("{r[4]:", '{r[4].partition(b".")[2]:'))))
case("XATTR-002", m("attributes-of-one-leaf", "stops at the end of the leaf that holds the inode", (XATTRS, XATTRS.replace("self.of(ino, XATTR)", "self.of(ino, XATTR) if it.leaf is self.at[ino, INODE, 0].leaf"))))
case("XATTR-003", m("first-attribute-of-a-hash", "reads only the first entry of an XATTR_ITEM", (XATTRS, XATTRS.replace("dir_records(it.data)[0]", "dir_records(it.data)[0][:1]"))))
case("XATTR-004", m("empty-is-absent", "takes an empty value for no attribute", (XATTRS, XATTRS.replace("dir_records(it.data)[0]", "dir_records(it.data)[0] if r[5]"))))
case("XATTR-005", m("values-of-a-sector", "cuts a value at 4096 bytes", (XATTRS, XATTRS.replace("r[5] for", "r[5][:4096] for"))))
case("XATTR-006", m("attribute-names-of-254-bytes", "cuts an attribute's name of 255 bytes", (XATTRS, XATTRS.replace("{r[4]:", "{r[4][:254]:"))))
case("XATTR-007", m("attributes-of-files-alone", "looks for attributes on regular files only", ('x["xattrs"] = t.xattrs(ino)', 'x["xattrs"] = t.xattrs(ino) if n.kind == "file" else {}')))
case("XATTR-008", m("access-acl-alone", "shows the access ACL and not the default one", (XATTRS, XATTRS.replace("dir_records(it.data)[0]", 'dir_records(it.data)[0] if not r[4].endswith(b"acl_default")'))))
case("XATTR-009", m("attribute-names-as-utf-8", "decodes the names of attributes as UTF-8", (XATTRS, XATTRS.replace("{r[4]:", '{r[4].decode("utf-8", "replace").encode():'))))
case("VERITY-001", refusing("verity-unknown", "refuses the feature bit of fs-verity", OPENED, "s.compat_ro_flags >> 2 & 1"))
case("VERITY-002", m("verity-by-the-items", "decides by the items that a file has verity", ("    b = t.get(ino, VDESC, 0) if n.flags & RO_VERITY else None\n", "    b = t.get(ino, VDESC, 0)\n    if b is not None and not n.flags & RO_VERITY:\n        return Bad(None, 'other hashes')\n")))
# ---- subvolumes

LISTS = "        if not 256 <= i <= RESERVED_LAST or r.refs == 0:\n"
SHOWN = '"readonly": r.flags & 1 if n.flags >> 31 & 1 else 0'
FULL = "        full = len(b) >= 439 and self.generation_v2 == self.generation\n"
case("SUBVOL-001", m("every-root-is-a-subvolume", "lists every root item as a subvolume", (LISTS, "        if False:\n")), sibling="btrfs-one-file")
case("SUBVOL-002", m("entry-to-an-inode", "takes the number in a subvolume's entry for an inode of the same tree", ("    if loc[1] == INODE:\n", "    if loc[1] in (INODE, ROOT):\n")))
case("SUBVOL-003", m("inodes-by-number", "knows inodes by their number alone", ("            n = t.inode(ino) if t else None\n", '            n = v.__dict__.setdefault("seen", {}).setdefault(ino, t.inode(ino)) if t else None\n')))
case("SUBVOL-004", m("top-folder-from-the-root-item", "takes the inode in the root item for a subvolume's top folder", ("            n = t.inode(ino) if t else None\n", "            n = (t.root.inode if ino == 256 and tid != 5 else t.inode(ino)) if t else None\n")))
case("SUBVOL-005", m("place-by-the-name-alone", "places a subvolume by the name in its reference alone", ('path, at = folder(v.tree(it.key[2]), le(it.data, 0)) + b"/" + it.data[18:] + path, it.key[2]', 'path, at = b"/" + it.data[18:] + path, 5')))
case("SUBVOL-006", m("parent-is-itself", "takes the parent from the top folder's own reference", ("parent = it.key[2] if parent is None else parent", "parent = i")))
case("SUBVOL-007", m("owner-is-the-subvolume", "asks every tree block for the number of the subvolume that it reads", ("(is_root or not (files(owner) and files(k.owner)))", "True")))
case("SUBVOL-008", m("copied-entry-followed", "follows a copied entry to the subvolume that it names", (STUB, "if r is None or r.refs == 0:")))
case("SUBVOL-009", m("reference-by-the-parent", "compares the parent and the number only", (STUB, "if r is None or ref is None or r.refs == 0:")))
case("SUBVOL-010", m("read-only-not-shown", "shows a read-only subvolume as writable", (SHOWN, '"readonly": 0')))
case("SUBVOL-011", m("flags-as-stored", "takes the flags of a root item as they are stored", (SHOWN, '"readonly": r.flags & 1')))
case("SUBVOL-012", m("root-items-of-439-bytes", "asks for 439 bytes in a root item", ("                if it.key[1] == ROOT:\n", "                if it.key[1] == ROOT and (len(it.data) >= 439 or it.key[0] < 256):\n")))
case("SUBVOL-013", m("generation-v2-not-compared", "shows UUIDs and times that an older kernel left behind", (FULL, "        full = len(b) >= 439\n")))
case("SUBVOL-014", m("origin-is-the-parent", "takes parent_uuid for the subvolume that it lies in", ("        n = r.inode\n        out[i]", "        parent = next((k for (k, _), q in v.roots.items() if any(r.parent_uuid) and q.uuid == r.parent_uuid), None)\n        n = r.inode\n        out[i]")))
case("SUBVOL-015", m("one-for-each-received-uuid", "keys the subvolumes by the received UUID", ("        n = r.inode\n        out[i]", "        out = {k: x for k, x in out.items() if not any(r.received_uuid) or x['received'] != r.received_uuid}\n        n = r.inode\n        out[i]")))
case("SUBVOL-016", m("from-the-default", "begins its listing at the default subvolume", ('stack, above = [], [(b"/", top, 256, None, 0)], []', 'stack, above = [], [(b"/", next((r[1][0] for it in v.root_items if it.key[:2] == (6, DIRITEM) for r in dir_records(it.data)[0] if r[4] == b"default"), top), 256, None, 0)], []')))
case("SUBVOL-017", refusing("default-must-be-there", "does not open a volume without the entry `default`", ROOTED, "not any(r[4] == b'default' for it in self.root_items if it.key[:2] == (6, DIRITEM) for r in dir_records(it.data)[0])"))
case("SUBVOL-018", m("dead-is-deleted", "takes the flag DEAD for deleted", (LISTS, "        if not 256 <= i <= RESERVED_LAST or r.flags >> 48 & 1:\n"), (STUB, STUB.replace("r.refs == 0", "r.flags >> 48 & 1"))))
case("SUBVOL-019", "judged: every subvolume here has an item of its own in the UUID tree, so a list from there is whole; only a search by a received UUID needs all ids of an item")
# ---- the log

ITEMS = "t.items = list(v.walk(r.bytenr, r.level, r.generation, None, visit=t.blocks.append))"
KEEP = "                d[24:32] = old[24:32]\n                if n.kind == \"dir\":\n                    d[16:24] = old[16:24]\n"
EXT = "        e, ss = Extent(it.key[2], it.data), self.v.ss\n"
case("LOG-001", m("log-left-out", "ignores the log", ("        if s.log_root and self.replay:\n", "        if False:\n")))
case("LOG-002", m("first-leaf-of-a-log", "reads the first leaf of a log alone", log=[(ITEMS, ITEMS + "\n                    t.items = [i for i in t.items if i.leaf is t.items[0].leaf]")]))
case("LOG-003", m("first-log-alone", "replays the log of the first subvolume alone", log=[("if it.key[:2] == (TREELOG, ROOT):", "if it.key[:2] == (TREELOG, ROOT) and not self.logs:")]))
case("LOG-004", m("log-without-its-subvolume", "refuses a log whose subvolume is not there", log=[("                self.skipped.append(sub)\n", "                raise Refused(None, 'no such subvolume')\n")]))
case("LOG-005", m("log-of-inodes-alone", "replays inodes and data, and no names", log=[("(self.inodes, self.entries, self.rest)", "(self.inodes, self.rest)"), ("elif typ in (REF, EXTREF):", "elif False:")]))
case("LOG-006", m("names-of-nothing", "adds a logged name whose inode is nowhere", log=[("is_there = t.get(child, INODE, 0) is not None", "is_there = True")]))
case("LOG-007", m("inode-that-only-exists-whole", "applies an inode that was logged only to exist as a whole", log=[("            elif not n.generation:\n                d = bytearray(old)\n", "            elif False:\n                d = bytearray(old)\n")]))
case("LOG-008", m("items-without-links", "applies the items of an inode without links", log=[("if b is not None and Inode(b).nlink:", "if b is not None:")]))
case("LOG-009", m("logged-extent-for-all", "puts a logged extent in place of everything that the file had", log=[("            self.drop_extents(t, ino, e.off, e.off + e.len)\n", "            self.drop_extents(t, ino, 0, 1 << 64)\n")]))
case("LOG-010", m("committed-size", "keeps the committed size of a file", log=[(KEEP, "                d[24:32] = old[24:32]\n                d[16:24] = old[16:24]\n")]))
case("LOG-011", m("logged-holes-left-out", "lays over only logged items that carry data", log=[(EXT, EXT + "        if e.type and e.disk == 0:\n            return\n")]))
case("LOG-012", m("committed-attributes", "takes size and links alone from a logged inode", log=[(KEEP, "                size = d[16:24]\n                d = bytearray(old)\n                if n.kind != \"dir\":\n                    d[16:24] = size\n")]))
case("LOG-013", m("old-value-of-an-attribute", "keeps the committed value of an attribute", log=[("                if typ == XATTR:\n", "                if typ == XATTR and it.key in t.at:\n                    pass\n                elif typ == XATTR:\n")]))
case("LOG-014", m("removed-attribute-stays", "does not see that the log lacks an attribute", log=[("                    if r[4] not in have:\n", "                    if False:\n")]))
case("LOG-015", m("old-name-stays", "adds the new name of a file and keeps the old one", log=[("if q == p and (q, n) not in logged:", "if False:"), ("if (q if ext else it.key[2], n) not in now:", "if False:"), ('            if n.kind == "dir" and old:\n', "            if False:\n")]))
case("LOG-016", m("name-stays-with-the-old-file", "leaves a name that is taken with the file that had it", log=[("            a, b = t.lookup(p, name), t.get(p, DIRINDEX, x)\n", "            a, b = t.lookup(p, name), t.get(p, DIRINDEX, x)\n            if a and a[0][0] != ino:\n                continue\n")]))
case("LOG-017", m("logged-entries-are-all", "takes the logged entries for the whole folder", log=[("found.append((max(at, lo), hi))", "found.append((0, M64))")]))
case("LOG-018", m("folder-size-of-the-log", "takes a folder's size from the log", log=[("        for _, _, t in work:\n", "        for _, lg, t in work:\n            for i, _ in self.live(lg):\n                if Inode(lg.get(i, INODE, 0)).kind == 'dir' and t.get(i, INODE, 0):\n                    d = bytearray(t.get(i, INODE, 0))\n                    d[16:24] = lg.get(i, INODE, 0)[16:24]\n                    self.put(t, (i, INODE, 0), bytes(d))\n")]))
case("LOG-019", m("links-as-logged", "takes the link count of the logged inode", log=[('            struct.pack_into("<I", d, 40, n)\n', "")]))
case("LOG-020", m("hashed-entries-unknown", "ends at the hashed entries of an older kernel's log", log=[(ITEMS, ITEMS + "\n                    if any(i.key[1] in (br.DLOG, DIRITEM) for i in t.items):\n                        raise Refused(None, 'an unknown item')")]))
case("LOG-021", m("parents-that-are-committed", "looks for a new file's folder in the committed tree alone", log=[
    ("        self.fixes = {sub: set() for sub, _, _ in work}\n", "        self.fixes = {sub: set() for sub, _, _ in work}\n        self.committed = {id(t): set(t.at) for _, _, t in work}\n"),
    ("            if t.get(p, INODE, 0) is None:\n", "            if (p, INODE, 0) not in self.committed[id(t)]:\n")]))
case("LOG-022", m("checksums-of-the-log-alone", "looks for checksums in the log only", ("            self._sums += self.log.sums if self.log else []\n", "            self._sums = list(self.log.sums) if self.log and self.log.sums else self._sums\n")))
case("LOG-023", m("inline-items-of-the-log-left-out", "passes over a logged inline item", log=[(EXT, EXT + "        if e.type == 0:\n            return\n")]))

# in these images other cases have the same trait, so the sibling alone says whether the difference is the trait's
for _name in """compressed-by-the-inode roots-of-a-backup inline-as-regular inline-stream-is-the-data address-0-is-mapped log-left-out committed-attributes checksums-of-the-log-alone first-log-alone
        first-checksum-item one-child stream-is-the-data log-of-inodes-alone old-name-stays orphans-refused entry-to-an-inode inodes-by-number top-folder-from-the-root-item from-the-default size-of-the-disk verity-unknown""".split():
    SIBLING.setdefault(_name, "btrfs-one-file")
