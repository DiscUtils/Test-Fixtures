"""The format's rules as checks over a volume that btrfsread.Vol has read: Check(images).broken is {rule: [where, ...]}. A rule that a case of catalog/btrfs/cases.jsonl breaks
bears the case's name, any other one plain words.

leaf_faults, chunk_faults, and mount_faults are also what makes the strict reader refuse. Imported, not run (btrfsread.py --check)."""
import collections
import zlib

import btrfsread as br
from btrfsread import (BACKREF, BLOCKGROUP, CHUNK, CSUM, CSUMOBJ, DATARELOC, DEV, DEVEXTENT, DIRINDEX, DIRITEM, EXTENT, EXTITEM, EXTREF, FREEINO, FREESPACE, FSBITMAP, FSEXTENT, FSINFO,
                       INODE, KINDS, M64, NODATASUM, ORPHAN, QINFO, QSTATUS, REF, RELOC, REPLACE, RESERVED_LAST, ROOT, ROOTREF, UUIDRECV, UUIDSUB, VDESC, XATTR, Bad, Extent, Inode,
                       Refused, Vol, dir_records, inflate, le, name_hash, ref_records)

COUNT = {0: (1, 1), br.DUP: (2, 2), br.RAID1: (2, 2), br.RAID1C3: (3, 3), br.RAID1C4: (4, 4), br.RAID10: (2, 9999), br.RAID5: (2, 9999), br.RAID6: (3, 9999), br.RAID0: (1, 9999)}
TYPES = br.DATA | br.SYSTEM | br.META
# A wrong data checksum is the form of two cases, which differ in what the volume holds around it, not in what the check sees.
DATA_SUMS = ("BTRFS-CHK-CSUM-010", "BTRFS-DMG-CSUM-011")
ACLS = (b"system.posix_acl_access", b"system.posix_acl_default")
is_file_tree = lambda t: t == 5 or 256 <= t < 1 << 48      # a level above 0 makes it no file tree  # noqa: E731


def chunk_faults(v, key, b):
    """[(rule, text)] of one chunk item, of the tree or of the array."""
    c, out, w = br.Chunk(key[2], b), [], f"chunk {key[2]}"
    many = bin(c.type & br.PROFILE).count("1") > 1
    if c.num == 0:
        out.append(("chunk-no-stripes", f"{w}: no stripes"))
    if c.type & ~(TYPES | br.PROFILE | 1 << 11):
        out.append(("BTRFS-CHK-CHUNK-013", f"{w}: type {c.type:#x}"))
    if many:
        out.append(("chunk-two-profiles", f"{w}: type {c.type:#x}"))
    elif c.num:
        low, high = COUNT.get(c.profile, (1, 9999))
        if not low <= c.num <= high:
            out.append(("chunk-stripes-for-profile", f"{w}: {c.num} stripes of {br.PROFILES[c.profile]}"))
        if c.profile & br.RAID10:
            if c.sub != 2:
                out.append(("chunk-sub-stripes", f"{w}: sub_stripes {c.sub}"))
            if c.num % 2:
                out.append(("BTRFS-VAL-RAID-022", f"{w}: {c.num} stripes of raid10"))
    if c.stripe_len != br.K64:
        out.append(("chunk-stripe-length", f"{w}: stripe_len {c.stripe_len}"))
    if not c.length or c.length % v.ss or c.start % v.ss or c.length >= 4294967295 * br.K64 or c.end > M64:
        out.append(("chunk-length", f"{w}: length {c.length}"))
    if c.num and len(b) != 48 + 32 * c.num:
        out.append(("chunk-item-size", f"{w}: an item of {len(b)} bytes for {c.num} stripes"))
    return out


def extent_faults(v, key, b):
    """[(rule, text)] of one EXTENT_DATA item, and whether its fields can be used."""
    w, ss = f"extent item {key}", v.ss
    if len(b) < 21:
        return [("inline-length-differs", f"{w}: {len(b)} bytes")], False
    e, out = Extent(key[2], b), []
    if e.type > 2:
        return [("BTRFS-CHK-EXTENT-017", f"{w}: type {e.type}")], False
    if e.type and len(b) != 53:
        return [("inline-length-differs", f"{w}: {len(b)} bytes")], False
    if e.off % ss:
        out.append(("extent-key-unaligned", f"{w}: key offset"))
    if e.comp > 3:
        out.append(("BTRFS-CHK-EXTENT-017", f"{w}: compression {e.comp}"))
    if e.enc:
        out.append(("BTRFS-CHK-EXTENT-017", f"{w}: encryption {e.enc}"))
    if e.type == 0:
        if e.off:
            out.append(("inline-not-at-0", f"{w}: inline"))
        if not e.comp and e.ram != len(b) - 21:
            out.append(("inline-length-differs", f"{w}: ram_bytes {e.ram}, {len(b) - 21} in the item"))
        if e.ram > ss or e.ram == ss and not e.comp:
            out.append(("BTRFS-DMG-EXTENT-015", f"{w}: {e.ram} bytes inline"))
        return out, True
    if any(x % ss for x in (e.ram, e.disk, e.disk_len, e.offset, e.len)):
        out.append(("extent-field-unaligned", f"{w}: a field is not a multiple of the sector size"))
    if e.len == 0:
        out.append(("extent-length-zero", f"{w}: num_bytes 0"))
    if e.off + e.len > M64:
        out.append(("extent-end-overflows", f"{w}: runs over 2^64"))
    if e.type == 2 and e.comp:
        out.append(("prealloc-compressed", f"{w}: a preallocated extent with compression {e.comp}"))
    if e.disk:
        if e.comp and e.type == 1 and e.disk_len > 131072:
            out.append(("compressed-extent-length", f"{w}: disk_num_bytes {e.disk_len}"))
        if e.offset + e.len > (e.ram if e.comp else e.disk_len):
            out.append(("extent-past-its-data", f"{w}: {e.offset}+{e.len} in {e.ram if e.comp else e.disk_len}"))
    return out, True


def acl_fault(b):
    if not b:
        return None
    if len(b) < 4 or le(b, 0, 4) != 2:
        return f"version {le(b, 0, 4)}"
    if (len(b) - 4) % 8:
        return f"{len(b)} bytes"
    tags = [le(b, i, 2) for i in range(4, len(b), 8)]
    return f"tags {tags}" if set(tags) - {1, 2, 4, 8, 16, 32} else None


def dir_faults(v, key, b):
    out, w, typ = [], f"item {key}", key[1]
    recs, early = dir_records(b)
    if typ == XATTR:
        if early:
            out.append(("attribute-value-past-the-item", f"{w}: a {early} crosses the item's end"))
        for r in recs:
            if r[6] > 255:
                out.append(("BTRFS-DMG-XATTR-012", f"{w}: a name of {r[6]} bytes"))
            if r[4] in ACLS and not early and (f := acl_fault(r[5])):
                out.append(("BTRFS-CHK-XATTR-013" if f.startswith("tags") else "BTRFS-CHK-XATTR-010", f"{w}: {r[4].decode()}: {f}"))
        return out
    if not recs and not early:
        return [("record-in-an-empty-item", f"{w}: empty")]
    if early:
        out.append(("name-past-the-item", f"{w}: a {early} crosses the item's end"))
    if typ == DIRINDEX:
        if len(recs) > 1:
            out.append(("index-item-of-two-records", f"{w}: {len(recs)} records"))
        if key[2] < 2:
            out.append(("index-below-2", f"{w}: index {key[2]}"))
        if key[2] == M64:
            out.append(("index-at-the-end", f"{w}: index 2^64-1"))
    for o, loc, _, t, name, _, nl, _ in recs:
        if nl > 255:
            out.append(("name-length-over-255", f"{w}: a name of {nl} bytes"))
        if nl == 0:
            out.append(("empty-name", f"{w}: an empty name"))
        if name in (b".", b"..") or b"/" in name or b"\0" in name and not early:
            out.append(("name-not-allowed", f"{w}: name {name!r}"))
        if not 1 <= t & 127 <= 7:
            out.append(("BTRFS-CHK-DIR-016", f"{w}: type {t}"))
        if typ == DIRITEM and not early and name_hash(name) != key[2]:
            out.append(("BTRFS-CHK-DIR-013", f"{w}: {name!r} hashes to {name_hash(name)}"))
        if not (loc[1] == INODE and 256 <= loc[0] <= RESERVED_LAST and loc[2] == 0 or loc[1] == ROOT and is_file_tree(loc[0]) or early):
            out.append(("entry-location", f"{w}: location {loc}" + (" of type 0" if loc[1] == 0 and 256 <= loc[0] <= RESERVED_LAST and loc[2] == 0 else "")))
    return out


def leaf_faults(v, k):
    """[(rule, text)] of the items of a leaf, by their own bytes and the items beside them."""
    out, own, seen_ino, last = [], is_file_tree(k.owner), None, None
    log = k.owner == br.TREELOG
    for i in range(k.n):
        key, b = k.key(i), k.data(i)
        typ, w = key[1], f"slot {i} {key}"
        if not i and typ != INODE:
            seen_ino = key[0]                                  # its inode item may end the leaf before
        if own and typ in (REF, EXTREF, XATTR, DIRITEM, DIRINDEX, EXTENT) and i and key[0] != seen_ino:
            out.append(("items-without-inode", f"{w}: no inode item before it"))
        if typ == INODE and is_file_tree(key[0] if key[0] != FREEINO else 5) or typ == INODE and own:
            seen_ino = key[0]
            if len(b) != 160:
                out.append(("inode-item-size", f"{w}: {len(b)} bytes"))
                continue
            n = Inode(b)
            if n.flags & 0xFFFFFFFF & ~0x80000FFF:
                out.append(("BTRFS-CHK-INODE-016", f"{w}: flags {n.flags:#x}"))
            if n.kind == "unknown" or n.mode & ~0o177777:
                out.append(("BTRFS-CHK-INODE-019", f"{w}: mode {n.mode:o}"))
        elif typ in (REF, EXTREF):
            recs, early = ref_records(b, typ == EXTREF)
            if early or any(not 1 <= r[4] <= 255 for r in recs):
                out.append(("extended-reference-name-length" if typ == EXTREF else "reference-name-length", f"{w}: name lengths {[r[4] for r in recs]}, {early or 'inside'}"))
        elif typ in (DIRITEM, DIRINDEX, XATTR):
            out += dir_faults(v, key, b)
        elif typ == EXTENT:
            f, use = extent_faults(v, key, b)
            out += f
            if use:
                e = Extent(key[2], b)
                end = e.off + ((e.ram + v.ss - 1) // v.ss * v.ss if e.type == 0 else e.len)
                if last and last[0] == key[0] and last[1] > key[2]:
                    out.append(("extent-end-overflows", f"{w}: the item before ends at {last[1]}"))
                last = (key[0], end)
        elif typ == CSUM and key[0] == CSUMOBJ:
            cw = br.CSUMS[v.csum_type][1]
            if len(b) % cw:
                out.append(("checksum-items-place", f"{w}: {len(b)} bytes"))
            if key[2] % v.ss:
                out.append(("checksum-key-unaligned", f"{w}: key offset"))
            if i and k.key(i - 1)[1] == CSUM and k.key(i - 1)[2] + len(k.data(i - 1)) // cw * v.ss > key[2]:
                out.append(("checksum-items-overlap", f"{w}: the item before runs into it"))
        elif typ == ROOT:
            if len(b) not in (439, 239):
                out.append(("root-item-size", f"{w}: {len(b)} bytes"))
            elif le(b, 208) & ~(1 | 1 << 48):
                out.append(("BTRFS-CHK-SUBVOL-024", f"{w}: flags {le(b, 208):#x}"))
            if key[0] == RELOC and not is_file_tree(key[2]):
                out.append(("relocation-tree", f"{w}: relocation tree of {key[2]}"))
        elif typ in (ROOTREF, BACKREF):
            n = le(b, 16, 2)
            if len(b) < 19 or not 1 <= n <= 255 or n != len(b) - 18:
                out.append(("root-reference-name-length", f"{w}: name_len {n}, item {len(b)}"))
        elif typ == DEV and k.owner == 3:
            if key[0] != 1 or len(b) != 98 or le(b, 0) != key[2]:
                out.append(("device-item-id", f"{w}: devid {le(b, 0)}, {len(b)} bytes"))
        elif typ == CHUNK and k.owner == 3:
            out += chunk_faults(v, key, b)
        elif typ in (UUIDSUB, UUIDRECV) and k.owner == 9 and len(b) % 8:
            out.append(("uuid-item-size", f"{w}: {len(b)} bytes"))
        elif typ == VDESC and key[2] == 0 and any(b[8:24]):
            out.append(("verity-descriptor-size", f"{w}: reserved words"))
    return out if not log else [x for x in out if x[0] not in ("entry-without-inode",)]


def block_groups(v):
    """[(start, length, used, flags)]"""
    t = v.tree(11) or v.tree(2)
    return [(it.key[0], it.key[2], le(it.data, 0), le(it.data, 16)) for it in t.items if it.key[1] == BLOCKGROUP] if t else []


def mount_faults(v):
    """[(rule, text)] of the devices, chunks and block groups against each other: what the mount compares."""
    out, by_devid = [], {}
    for start, c in v.chunks.items():
        j = getattr(c, "item", None)
        if j is not None and j.b != c.b:
            out.append(("array-not-the-item", f"chunk {start}: the array's entry is not the tree's item"))
        if len((j or c).stripes) < (j or c).num:
            out.append(("stripe-device-unknown", f"chunk {start}: a stripe behind the item's end"))
        for n, (devid, _, uuid) in enumerate((j or c).stripes):
            d = v.items_dev.get(devid)
            if d is None or d[0] != uuid:
                out.append(("stripe-device-unknown", f"chunk {start} stripe {n}: device {devid} {uuid.hex()}"))
    s = sorted(v.chunk_items, key=lambda it: it.key[2])
    for a, b in zip(s, s[1:]):
        if a.key[2] + le(a.data, 0) > b.key[2]:
            out.append(("chunks-overlap", f"chunk {a.key[2]} runs into {b.key[2]}"))
    for devid, (uuid, fsid, it) in v.items_dev.items():
        d = v.device(devid, uuid)
        by_devid[devid] = d
        if d is None:
            continue
        if le(it.data, 8) > d.size:
            out.append(("BTRFS-DMG-DEVICE-021", f"device {devid}: total_bytes {le(it.data, 8)}, the image has {d.size}"))
        if fsid != v.sb.meta_fsid and d.sb.generation != le(it.data, 44):
            out.append(("seed-generation", f"seed device {devid}: generation {d.sb.generation}, its item says {le(it.data, 44)}"))
    t = v.tree(4)
    if any(d.sb.devid == 0 for d in v.group):
        b = t.get(0, REPLACE, 0) if t else None
        if b is None or len(b) != 72 or le(b, 32) not in (1, 4):
            out.append(("replace-target-left", f"a device of devid 0, replace state {le(b, 32) if b else 'absent'}"))
    if t and not t.lost:
        have = {(it.key[0], it.key[2]): it for it in t.items if it.key[1] == DEVEXTENT}
        for it in v.chunk_items:
            c = v.chunks[it.key[2]] if v.strict and it.key[2] in v.chunks else br.Chunk(it.key[2], it.data)   # Linux holds the extents against the map, where the array's entry stays
            if c.num == 0:
                continue
            for n, (devid, off, _) in enumerate(c.stripes):
                e = have.pop((devid, off), None)
                if e is None or le(e.data, 24) != c.per_dev or le(e.data, 16) != c.start:
                    out.append(("device-extent-mismatch", f"chunk {c.start} stripe {n}: device extent {le(e.data, 24) if e else 'absent'}, {c.per_dev} per device"))
        out += [("device-extent-mismatch", f"device extent {k} belongs to no stripe") for k in have]
    groups = {(a, n): f for a, n, _, f in block_groups(v)}
    whole = not (v.tree(11) or v.tree(2)).lost if v.tree(11) or v.tree(2) else False
    for it in v.chunk_items if whole else ():
        c = br.Chunk(it.key[2], it.data)
        f = groups.pop((c.start, c.length), None)
        if f is None or (f ^ c.type) & (TYPES | br.PROFILE):
            out.append(("block-groups-and-chunks", f"chunk {c.start}: block group {'absent' if f is None else f'flags {f:#x}, chunk {c.type:#x}'}"))
    if whole:
        out += [("block-groups-and-chunks", f"block group {k} has no chunk") for k in groups]
    return out


# rules that chunk_faults or mount_faults finds and Linux reads past, at least while it only reads
READS_PAST = {"chunks-overlap", "BTRFS-VAL-RAID-022"}
# what only the driver looks at before it opens a volume: a reader that does not reads it right, so no case breaks them
DRIVER_ONLY = {"device-extent-mismatch", "no-devices", "block-groups-and-chunks", "relocation-tree"}


class Check:
    def __init__(self, imgs, vol=None):
        self.run(imgs, vol)
        for r in DRIVER_ONLY:
            self.broken.pop(r, None)

    def run(self, imgs, vol):
        self.v = v = vol or Vol(imgs, strict=False, replay=False)
        self.broken, self.usage = v.faults, {}
        self.extents = {}                                      # disk_bytenr -> [length, set of trees, summed by one, unsummed by one, compression]
        try:
            v.open()
        except Refused as e:
            self.ended = str(e)
            if e.rule and e.rule != "DEV-missing":
                v.fault(e.rule, str(e))
            return
        self.ended = None
        for r, t in mount_faults(v):
            v.fault(r, t)
        n = len(v.dev_items)
        for d in v.group:
            if d.sb.num_devices != n and d is v.main:
                v.fault("device-count", f"{d.name}: num_devices {d.sb.num_devices}, {n} device items")
        self.trees()
        self.subvolumes()
        self.data()
        self.space()
        if v.sb.log_root:
            self.log()

    def trees(self):
        v = self.v
        for tid in sorted({k[0] for k in v.roots}):
            if tid in (RELOC, br.TREELOG):
                continue
            t, r = v.tree(tid), v.root(tid)
            if t.blocks and t.blocks[0].n == 0 and t.blocks[0].level == 0 and not t.blocks[0].flags >> 1 & 1 and tid in (2, 4, 5, DATARELOC):
                v.fault("empty-leaf", f"tree {tid} is an empty leaf")
                t.lost = True
            if is_file_tree(tid) and (not r.refs or r.drop_progress != (0, 0, 0)):
                t.lost = True
        for t in list(v.trees.values()) + [type("", (), {"blocks": v.chunk_blocks + v.root_blocks})]:
            for k in t.blocks if t else ():
                c = v.chunk(k.lg)
                if c.profile & br.STRIPED and (k.lg - c.start) % br.K64 + v.ns > br.K64:
                    v.fault("block-across-stripe-units", f"block {k.lg} crosses a unit of chunk {c.start}")

    def files(self):
        """The file trees that are whole."""
        return [t for tid, t in sorted(self.v.trees.items()) if t and is_file_tree(tid)]

    def subvolumes(self):
        v = self.v
        fault = v.fault
        for t in self.files():
            if not t.lost:
                self.names(t)
            self.inodes(t)
        refs = {(it.key[0], it.key[2]): it.data for it in v.root_items if it.key[1] == ROOTREF}
        backs = {(it.key[2], it.key[0]): it.data for it in v.root_items if it.key[1] == BACKREF}
        same = lambda a, b: a is not None and b is not None and le(a, 0) == le(b, 0) and a[16:] == b[16:]  # noqa: E731
        for k in refs.keys() | backs.keys():
            if not same(refs.get(k), backs.get(k)):
                fault("reference-and-back-reference-differ", f"subvolume {k[1]} in {k[0]}: reference {refs.get(k)}, back reference {backs.get(k)}"[:200])
        for (parent, child), b in refs.items():
            if not v.root(child):
                fault("subvolume-without-root-item", f"subvolume {child}, named in {parent}, has no root item")
        up = collections.defaultdict(list)
        for p, c in backs:
            up[c].append(p)
        for s in sorted({k[0] for k in v.roots if 256 <= k[0] <= RESERVED_LAST and v.root(k[0]).refs}):
            at, seen = s, set()
            while at != 5:
                if at in seen or at not in up:
                    fault("back-reference-parent", f"from subvolume {s} the back references {'come round' if at in seen else f'end at {at}'}")
                    break
                seen.add(at)
                at = up[at][0]
        down = collections.defaultdict(set)
        for t in self.files():
            for it in t.items:
                if it.key[1] == DIRINDEX:
                    for r in dir_records(it.data)[0]:
                        b = refs.get((t.id, r[1][0]))
                        if r[1][1] == ROOT and b and le(b, 0) == it.key[0] and b[18:] == r[4]:
                            down[t.id].add(r[1][0])

        def deeper(at, path):
            for c in down[at]:
                if c in path:
                    fault("subvolume-in-itself", f"subvolume {c} lies in itself")
                elif len(path) < 200:
                    deeper(c, path | {c})
        deeper(5, {5})
        for it in v.root_items:
            if it.key[:2] == (6, DIRITEM):
                for r in dir_records(it.data)[0]:
                    x = v.root(r[1][0])
                    if r[4] == b"default" and (x is None or not x.refs):
                        fault("default-subvolume", f"the default subvolume {r[1][0]} {'has refs 0' if x else 'has no root item'}")
        for (_, child) in refs:
            r, t = v.root(child), v.tree(child)
            if r and t and not t.lost and not t.inode(r.dirid):
                fault("subvolume-without-top-inode", f"tree {child} has no inode {r.dirid}")

    def names(self, t):
        """Entries, references and link counts of one file tree."""
        fault, w = self.v.fault, f"tree {t.id}: "
        item, index, refs, targets = {}, {}, {}, collections.defaultdict(set)
        inodes = {it.key[0]: Inode(it.data) for it in t.items if it.key[1] == INODE and len(it.data) >= 160}
        size, n_refs, holders = collections.Counter(), collections.Counter(), set()
        for it in t.items:
            o, typ, x = it.key
            if typ in (DIRITEM, DIRINDEX):
                holders.add(o)
                for r in dir_records(it.data)[0]:
                    r = (*r[:4], r[4].ljust(r[6], b"\0"), *r[5:])   # a name that its item cuts is not the name without the rest
                    size[o] += len(r[4])
                    d = item if typ == DIRITEM else index
                    k = (o, r[4])
                    if k in d:
                        fault("BTRFS-DMG-DIR-017", f"{w}{r[4]!r} twice in {o}")
                    d.setdefault(k, []).append((r[1], r[3], x))
                    if r[1][1] == INODE:
                        targets[r[1][0]].add(k)
                        n = inodes.get(r[1][0])
                        if n is None and not t.at.get((r[1][0], INODE, 0)):
                            fault("entry-without-inode", f"{w}{r[4]!r} in {o} names inode {r[1][0]}")
                        elif n and 1 <= r[3] & 127 <= 9 and KINDS.get(r[3] & 127) != n.kind:
                            fault("entry-type-not-inode", f"{w}{r[4]!r} in {o}: type {r[3]}, mode {n.mode:o}")
            elif typ in (REF, EXTREF):
                for _, p, i, name, n in ref_records(it.data, typ == EXTREF)[0]:
                    name = name.ljust(n, b"\0")
                    p = x if typ == REF else p
                    n_refs[o] += 1
                    if (p, name) == (o, b".."):
                        continue
                    refs.setdefault((p, name, o), []).append(i)
        for d, e in ((item, index), (index, item)):
            for k, xs in d.items():
                if k not in e or {(a, b) for a, b, _ in xs} != {(a, b) for a, b, _ in e[k]}:
                    fault("entries-differ", f"{w}{k[1]!r} in {k[0]}: the two entries differ, or one is not there")
        for k, xs in item.items():
            for loc, _, _ in xs:
                if loc[1] == INODE and (*k, loc[0]) not in refs:
                    fault("reference-and-entry-differ", f"{w}{k[1]!r} in {k[0]}: no reference in inode {loc[0]}")
        for k, xs in index.items():
            for loc, _, i in xs:
                if loc[1] == INODE and i not in refs.get((*k, loc[0]), ()):
                    fault("reference-and-entry-differ", f"{w}{k[1]!r} in {k[0]} at index {i}: no such reference in inode {loc[0]}")
        for (p, name, o), xs in refs.items():
            if not any(x == i for i in xs for _, _, x in index.get((p, name), ())) or (p, name) not in item:
                fault("reference-and-entry-differ", f"{w}inode {o} says {name!r} in {p}: no entry")
            n = inodes.get(p)
            if not 256 <= p <= RESERVED_LAST or n is None or n.kind != "dir" and p not in holders:
                fault("parent-not-a-folder", f"{w}inode {o} names the parent {p}")
        for o, n in inodes.items():
            if n.kind == "dir":
                if size[o] != n.size:
                    fault("folder-size", f"{w}folder {o}: size {n.size}, names {size[o]}")
                if len(targets[o]) > 1 or n.nlink > 1:
                    fault("folder-in-itself", f"{w}folder {o}: {len(targets[o])} entries, {n.nlink} links")
            elif o in holders:
                fault("file-with-entries", f"{w}inode {o} of mode {n.mode:o} has entries")
            if o != FREEINO and n.nlink != n_refs[o]:
                fault("link-count", f"{w}inode {o}: {n.nlink} links, {n_refs[o]} names")

    def inodes(self, t):
        """Extents, targets and verity of one file tree; gathers the data extents."""
        v, w = self.v, f"tree {t.id}: "
        fault = v.fault
        for o, its in t.obj.items():
            n, ext = None, []
            for it in its:
                if it.key[1] == INODE and len(it.data) >= 160:
                    n = Inode(it.data)
                elif it.key[1] == EXTENT and extent_faults(v, it.key, it.data)[1]:
                    ext.append(Extent(it.key[2], it.data))
            if not t.lost and its[0].key[1] != INODE and any(it.key[1] in (REF, EXTREF, XATTR, DIRITEM, DIRINDEX, EXTENT) for it in its):
                fault("items-without-inode", f"{w}no inode item {o}")
            bare = n is not None and bool(n.flags & NODATASUM)
            for a, b in zip(ext, ext[1:]):
                if (a.end if a.type else a.off + (a.ram + v.ss - 1) // v.ss * v.ss) > b.off:
                    fault("extent-end-overflows", f"{w}inode {o}: the item at {a.off} runs into {b.off}")
            for e in ext:
                if e.type == 0:
                    if e.comp in (1, 2, 3):
                        try:
                            got = inflate(e.comp, e.inline, v.ss, v.ss, True) if e.comp == 2 else self.loose(e.comp, e.inline, v.ss)
                            if len(got) < min(e.ram, v.ss):
                                fault("short-inline-stream", f"{w}inode {o}: {len(got)} bytes for {e.ram}")
                        except Bad as x:
                            fault(x.rule, f"{w}inode {o}: {x}")
                elif e.disk and not any(y % v.ss for y in (e.disk, e.disk_len, e.offset, e.len)):
                    x = self.extents.setdefault((e.disk, e.disk_len, e.comp), {"trees": set(), "summed": set(), "bare": False, "type": e.type, "at": f"{w}inode {o} at {e.off}"})
                    x["trees"].add(t.id)
                    x["bare"] |= bare
                    if not bare and e.type == 1:
                        x["summed"].add((e.disk, e.disk_len) if e.comp else (e.disk + e.offset, e.len))
            if n and n.kind in ("char", "block", "fifo", "socket") and ext:
                fault("BTRFS-DMG-INODE-018", f"{w}inode {o}, a {n.kind}, has an extent item")
            if n and n.kind == "symlink" and not t.lost:
                if ext and ext[0].type:
                    fault("BTRFS-DMG-SYMLINK-007", f"{w}inode {o}: the target lies in a regular extent")
                elif not ext or ext[0].off or (ext[0].ram if ext[0].comp else len(ext[0].inline)) < n.size:
                    fault("inline-length-differs", f"{w}inode {o}: size {n.size}, {len(ext)} extent items")
            for it in its:
                if it.key[1:] == (VDESC, 0):
                    have = sum(len(x.data) for x in its if x.key[1] == VDESC and x.key[2] >= 1)
                    if le(it.data, 0) != have:
                        fault("verity-descriptor-size", f"{w}inode {o}: descriptor size {le(it.data, 0)}, {have} stored")

    @staticmethod
    def loose(kind, b, want):
        """The output of an inline zlib or zstd stream, also a short one."""
        if kind == 3:
            return inflate(3, b, want)
        try:
            return zlib.decompressobj().decompress(b, want)
        except zlib.error as e:
            raise Bad("broken-stream", f"zlib: {e}") from None

    def data(self):
        """Each data extent: its addresses, the checksums of every copy, the streams."""
        v, summed, bare = self.v, set(), []
        w = br.CSUMS[v.csum_type][1]
        csums = not (v.tree(7) and v.tree(7).lost)
        for (disk, n, comp), x in sorted(self.extents.items()):
            try:
                sick = any(c.sick for c, _, _ in v.split(disk, n)) if n < 1 << 36 else True
            except Bad as e:
                if disk + n > disk and not any(c.start <= disk < c.end for c in v.chunks.values()):
                    v.fault("address-in-no-chunk", f"{x['at']}: {e}")
                continue
            if sick:
                continue
            ok = True
            for a, m in sorted(x["summed"]):
                want = v.sums(a, m // v.ss) if csums else [None] * (m // v.ss)
                summed.update(range(a // v.ss, (a + m) // v.ss))
                if csums and None in want:
                    v.fault("sector-without-checksum", f"{x['at']}: sector {a + want.index(None) * v.ss} has no entry")
                at = a
                for c, off, k in v.split(a, m) if any(want) else ():
                    for p in range(0, k, 1 << 20):
                        q = min(1 << 20, k - p)
                        for way, b in v.ways(c, off + p, q):
                            if b is None or way.startswith("rebuilt"):
                                continue
                            for i in range(q // v.ss):
                                s = want[(at + p - a) // v.ss + i]
                                if s is not None and br.digest(v.csum_type, b[i * v.ss:(i + 1) * v.ss]) != s:
                                    for name in DATA_SUMS:
                                        v.fault(name, f"{x['at']}: sector {at + p + i * v.ss}, {way}")
                                    ok = False
                    at += k
            if x["bare"] and not x["summed"]:
                bare.append((disk, n, x))
            if comp and comp <= 3 and x["type"] == 1 and ok and "compressed-extent-length" not in v.faults:
                try:
                    inflate(comp, v.candidates(disk, n)[0][1], 131072, v.ss) if comp == 2 else self.whole(comp, v.candidates(disk, n)[0][1])
                except Bad as e:
                    v.fault(e.rule, f"{x['at']}: {e}")
                except IndexError:
                    v.notes.append(f"{x['at']}: no copy")
        for disk, n, x in bare:
            s = v.sums(disk, n // v.ss)
            if any(a is not None and (disk // v.ss + i) not in summed for i, a in enumerate(s)):
                v.fault("checksums-of-nodatasum-file", f"{x['at']}: a file without checksums has entries")

    @staticmethod
    def whole(comp, b):
        if comp == 3:
            return inflate(3, b, 131072)
        d = zlib.decompressobj()
        try:
            d.decompress(b, 1 << 20)
        except zlib.error as e:
            raise Bad("broken-stream", f"zlib: {e}") from None
        if not d.eof:
            raise Bad("broken-stream", "the zlib stream is cut short")

    def space(self):
        """The accounting structures: one rule each."""
        v = self.v
        t = v.tree(10)
        for it in t.items if t else ():
            if it.key[1] == FSINFO:
                start, _, n = it.key
                inside = [x for x in t.items if start <= x.key[0] < start + n]
                count = sum(x.key[1] == FSEXTENT for x in inside)
                if le(it.data, 4, 4) & 1:
                    last, count, end = 0, 0, None
                    for x in inside:
                        if x.key[1] == FSBITMAP:
                            last = last if end == x.key[0] else 0
                            for i in range(x.key[2] // v.ss):
                                bit = x.data[i // 8] >> (i % 8) & 1
                                count += bit and not last
                                last = bit
                            end = x.key[0] + x.key[2]
                if count != le(it.data, 0, 4) and not t.lost:
                    v.fault("free-extent-count", f"block group {start}: {le(it.data, 0, 4)} free extents recorded, {count} found")
        t = v.tree(8)
        state = next((le(it.data, 16) for it in t.items if it.key[1] == QSTATUS), None) if t else None
        if state is not None and not state & (2 | 4 | 8):      # rescan, inconsistent; simple mode counts by owner
            users = collections.defaultdict(set)
            for (disk, n, _), x in self.extents.items():
                users[(disk, n)] |= x["trees"]
            for f in self.files():
                for k in f.blocks:
                    users[(k.lg, v.ns)].add(f.id)
            rfer, excl = collections.Counter(), collections.Counter()
            for (_, n), who in users.items():
                for i in who:
                    rfer[i] += n
                    excl[i] += n if len(who) == 1 else 0
            for it in t.items:
                q = it.key[2]
                if it.key[1] == QINFO and is_file_tree(q) and q in v.trees and not v.trees[q].lost and (le(it.data, 8), le(it.data, 24)) != (rfer[q], excl[q]):
                    v.fault("qgroup-counts", f"qgroup {q}: rfer {le(it.data, 8)}, excl {le(it.data, 24)}; found {rfer[q]}, {excl[q]}")
        ex = v.tree(2)
        used = sorted((it.key[0], it.key[2]) for it in ex.items if it.key[1] == EXTITEM) if ex else []
        root = Items(v)
        for it in v.root_items:
            if it.key[:2] == (FREESPACE, 0) and v.sb.cache_generation == v.sb.generation:
                ino, start = le(it.data, 0), it.key[2]
                try:
                    free = cache(v, root, ino, le(it.data, 25), le(it.data, 33))
                except (Bad, IndexError, AttributeError) as e:
                    v.notes.append(f"cache of block group {start}: {e}")
                    continue
                for a, n in free:
                    if hit := next(((x, m) for x, m in used if x < a + n and a < x + m), None):
                        v.fault("space-cache-overlap", f"block group {start}: free {a}+{n} overlaps the extent {hit}")
                        break

    def log(self):
        v = self.v
        import btrfslog
        for r, t in btrfslog.faults(v):
            v.fault(r, t)


class Items(br.Tree):
    """The root tree as a tree with files: the caches' inodes."""
    def __init__(self, v):
        super().__init__(v, 1, None, list(v.root_items))


def cache(v, root, ino, entries, bitmaps):
    """[(start, length)] of the free ranges in a v1 cache."""
    n = root.inode(ino)
    b = bytearray(n.size)
    for o, x in root.read(ino):
        b[o:o + len(x)] = x
    pages, out, maps, at = n.size // 4096, [], [], 0
    at = 4 * pages + 8
    for _ in range(entries):
        if at % 4096 + 17 > 4096:
            at = (at // 4096 + 1) * 4096 + 0
        off, ln, typ = le(b, at), le(b, at + 8), b[at + 16]
        at += 17
        (out if typ == 1 else maps).append((off, ln))
    at = (at + 4095) // 4096 * 4096
    for off, _ in maps:
        run = None
        for i in range(4096 * 8):
            bit = b[at + i // 8] >> (i % 8) & 1
            if bit and run is None:
                run = i
            if not bit and run is not None:
                out.append((off + run * v.ss, (i - run) * v.ss))
                run = None
        if run is not None:
            out.append((off + run * v.ss, (4096 * 8 - run) * v.ss))
        at += 4096
    return out
