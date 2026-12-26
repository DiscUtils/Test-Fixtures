#!/usr/bin/env python3
"""lvmdisk.py with the refusals of the driver: what lvm2 and the kernel turn away, `Checked` turns away, too, and reads nothing there.

    Checked(disks, skip=())     as lvmdisk.Stack. A group that lvm2 refuses is not in `vgs` but in `refused` ({name: why}); a volume that does not
                                start, or a block whose read fails, raises lvmdisk.Unsupported

Every check carries the number of the rule it is for (`THIN-005` of LVM-INV-THIN-005). A reader that forgets one is Checked with that number in
`skip`, so what it reads otherwise than Checked comes from that one mistake (corpus-lvm's wrong.py). The checks here are those of the broken
forms in corpus-lvm's etc/breaks.txt; lvmdisk.py itself has those of the label, the metadata header and the text, which decide what is found at all.
Python 3.9+, standard library only."""
import struct

import lvmdisk as ld
import lvmtext
from lvmdisk import MAX64, SECTOR, Bad, Unsupported, areas, seg_type

U32 = 0xFFFFFFFF
VALUE = {"mapping": 8, "top": 8, "array": 8, "details": 24, "index": 16, "refcount": 4}      # the bytes of a value, by the tree
THIN_NODE = {"csum": "THIN-014", "blocknr": "THIN-015", "flags": "THIN-013", "count": "THIN-016", "max": "THIN-017", "size": "THIN-018", "order": "THIN-020", "key": "THIN-021",
             "cycle": "THIN-022", "range": "THIN-075", "empty": "THIN-108", "few": "THIN-059"}
CACHE_NODE = {**dict.fromkeys(("csum", "blocknr", "flags", "count", "max", "size"), "CACHE-039"), "order": "CACHE-041", "key": "CACHE-041", "cycle": "CACHE-083", "range": "CACHE-081",
              "empty": "CACHE-039", "few": "CACHE-039"}


class Tree:
    """The metadata blocks of a thin pool or a cache, each checked as it is read (linux:drivers/md/persistent-data/dm-btree-spine.c node_check)."""
    lost = None      # [(first, end)] of the blocks whose mapping can't be read
    checking = False      # as thin_check, which goes by the depth of the first leaf: a root of no kind is an internal node, a node of no kind among the leaves is a leaf
    skip, RULES, OTHER = (), {}, {}      # OTHER: {kind of block: the rule of its checksum}

    def fault(self, what, wrong, why):
        """Refuses unless this reader forgot the rule. what: a word of RULES, or a rule."""
        rule = self.RULES.get(what, what)
        if wrong and rule not in self.skip:
            raise Unsupported(f"{rule}: {why}")
        return wrong

    def block(self, n, kind=None):
        if n * 4096 >= self.dev.size and self.fault("range", True, f"block {n} is past the end of the metadata"):
            n &= U32      # a reader that keeps block numbers in 32 bits
        b = super().block(n, kind)
        if kind:
            self.fault(self.OTHER.get(kind, "csum"), not self.seen[n]["csum_ok"], f"{kind} block {n}: wrong checksum")
        if kind == "btree":
            own = struct.unpack_from("<Q", b, 8)[0]
            self.fault("blocknr", own != n, f"btree node {n} says it is block {own}")
        return b

    def node(self, n, tree):
        """As the parent's; what a reader without a check does then: a node that is no internal one is a leaf, and a value has the size it has in its tree."""
        b = self.block(n, "btree")
        n &= U32 if n * 4096 >= self.dev.size else MAX64
        _, flags, nr, count, most, vs, pad = struct.unpack_from("<IIQIIII", b, 0)
        size = VALUE[tree]
        self.fault("size", vs != size, f"btree node {n}: values of {vs} bytes")
        self.fault("max", most * (8 + size) > 4064 or most % 3 or most == 0, f"btree node {n}: {most} entries at most")
        self.fault("count", count > most, f"btree node {n}: {count} of {most} entries")
        self.fault("flags", flags & 3 not in (1, 2) and not self.checking, f"btree node {n}: flags {flags}")
        self.fault("empty", flags & 1 and not count, f"btree node {n}: an internal node without entries")
        e = self.seen[n]
        e.update({"flags": flags, "blocknr": nr, "entries": count, "max": most, "value_size": size, "padding": pad})
        e.setdefault("trees", []).append(tree)
        count = min(count, most, (4064 - 8 * most) // size, 508) 
        keys = struct.unpack_from(f"<{count}Q", b, 32)
        vals = [b[32 + most * 8 + i * size:32 + most * 8 + (i + 1) * size] for i in range(count)]
        # thin_check takes equal keys in a leaf of mappings, and the kernel finds the first (thin-provisioning-tools:src/thin/check.rs examine_leaf_)
        even = tree == "mapping" and flags & 2
        self.fault("order", any(x > y or x == y and not even for x, y in zip(keys, keys[1:])), f"btree node {n}: keys out of order")
        if even and "THIN-020" not in self.skip and len(set(keys)) < len(keys):
            first = {k: v for k, v in reversed(list(zip(keys, vals)))}
            vals = [first[k] for k in keys]
        return flags if flags & 1 else 2, keys, vals

    def walk(self, root, tree, depth=1, low=None, high=None, above=()):
        flags, keys, vals = self.node(root, tree)
        if self.checking and depth == 1 and self.seen[root & U32]["flags"] != 2:
            flags = 1      # thin-provisioning-tools:src/pdata/btree.rs NodeHeader::unpack, src/thin/check.rs read_internal_nodes
        self.fault("key", low is not None and bool(keys) and keys[0] < low or high is not None and bool(keys) and keys[-1] >= high, f"btree node {root}: a key outside its parent's")
        self.fault("few", bool(above) and len(keys) < self.seen[root & U32]["max"] // 3, f"btree node {root}: {len(keys)} entries only")
        if flags & 2:
            return list(zip(keys, vals)), depth
        out, most = [], depth
        for i, v in enumerate(vals):
            child = struct.unpack("<Q", v)[0]
            if self.lost is not None and tree == "mapping" and struct.unpack_from("<I", self.dev.read(child * 4096, 4096), 4)[0] == 0 and "THIN-013" not in self.skip:
                self.lost.append((keys[i], keys[i + 1] if i + 1 < len(keys) else MAX64))      # thin_check lets it pass, the kernel fails the reads that need it
                continue
            if self.fault("cycle", child in (*above, root), f"btree node {child} is below itself") or not child and tree != "array":
                continue
            sub, d = self.walk(child, tree, depth + 1, keys[i], keys[i + 1] if i + 1 < len(keys) else None, (*above, root))
            out += sub
            most = max(most, d)
        return out, most


class Thin(Tree, ld.ThinMeta):
    RULES, OTHER = THIN_NODE, {"index": "THIN-014", "bitmap": "THIN-014"}

    def __init__(self, dev):
        self.holes = {}
        super().__init__(dev)

    def tops(self):
        root, n = self.sb["data_mapping_root"], self.dev.size // 4096
        if self.formatted and self._trees is None and (not root or root >= n):
            self.fault("THIN-011", True, f"no mapping tree at block {root}")
            self.sb["data_mapping_root"] = root & U32
        return super().tops()

    def mappings(self, dev_id):
        self.lost = []
        rows = super().mappings(dev_id)
        self.holes[dev_id], self.lost = self.lost, None      # a reader that takes any data block keeps its number in 32 bits
        return {k: (n & U32, t) for k, (n, t) in rows.items()} if "THIN-024" in self.skip else rows

    def details(self):
        root = self.sb["device_details_root"]
        if self.fault("THIN-011", not root or root * 4096 >= self.dev.size, f"no details tree at block {root}"):
            return {}
        return super().details()

    def whole(self, metadata_blocks, data_blocks):
        """What thin_check walks before lvm2 starts a pool."""
        self.checking = True
        devs = {d: self.walk(root, "mapping")[0] for d, root in self.tops().items()}
        self.checking = False
        rows = self.details()
        self.fault("THIN-029", set(rows) != set(devs), "the trees name other devices")
        nr, nrm = struct.unpack_from("<Q", self.raw, 64)[0], struct.unpack_from("<Q", self.raw, 192)[0]
        self.fault("THIN-073", nrm > metadata_blocks, f"{nrm} metadata blocks of {metadata_blocks}")
        for d, r in rows.items():
            self.fault("THIN-105", r["mapped_blocks"] > nr, f"device {d}: {r['mapped_blocks']} mapped blocks")
            self.fault("THIN-027", d in devs and r["mapped_blocks"] != len(devs[d]) and r["mapped_blocks"] <= nr, f"device {d}: {r['mapped_blocks']} mapped blocks, and {len(devs.get(d, ()))} are")
        used = {struct.unpack("<Q", v)[0] >> 24 for m in devs.values() for _, v in m}
        self.fault("THIN-024", any(x >= nr for x in used), "a mapping past the end of the pool's data")
        held = self.sb["held_root"]
        self.fault("THIN-010", held >= metadata_blocks, f"a metadata snapshot at block {held}")
        if "THIN-073" not in self.skip:
            self.space_map(self.raw[192:320], True)
        data = self.space_map(self.raw[64:192], False)
        self.fault("THIN-025", any(x < nr and not self.count(data, x) for x in used), "a mapped data block that nobody counts")

    def count(self, sm, n):
        b = self.block(sm["index"][n // 16320][0], "bitmap")
        q = n % 16320
        return b[16 + q // 4] >> 2 * (q % 4) & 3


class Cache(Tree, ld.CacheMeta):
    RULES, OTHER = CACHE_NODE, {"index": "CACHE-015", "bitmap": "CACHE-015", "array": "CACHE-013"}

    def __init__(self, dev):
        self.dirty_bits = None
        super().__init__(dev)

    def array(self, root, fmt, total=None):
        """As the parent's, each block checked (linux:drivers/md/persistent-data/dm-array.c array_block_check)."""
        if self.fault("CACHE-064", not root or root * 4096 >= self.dev.size, f"no array at block {root}"):
            if not root:
                return [], {"blocks": 0, "depth": 0}
        leaves, depth = self.walk(root, "array")
        out, shape = [], {"blocks": len(leaves), "depth": depth}
        self.fault("order", [k for k, _ in leaves] != list(range(len(leaves))), "array blocks are missing")
        for i, (_, v) in enumerate(leaves):
            n = struct.unpack("<Q", v)[0]
            b = self.block(n, "array")
            _, most, count, vs, nr = struct.unpack_from("<IIIIQ", b, 0)
            self.fault("CACHE-013", nr != n or vs != 8, f"array block {n} says it is block {nr}, with values of {vs} bytes")
            self.fault("CACHE-011", most != 509, f"array block {n}: {most} entries at most")
            self.fault("CACHE-012", count > 509, f"array block {n}: {count} entries")
            self.seen[n].update({"max": most, "entries": count, "value_size": vs, "blocknr": nr})
            shape.update({"last": count, "max": most, "value_size": vs})
            out += struct.unpack_from(f"<{min(count, 509)}{fmt}", b, 24)
            if "CACHE-082" in self.skip and i < len(leaves) - 1:      # a reader that works out the block of an entry from its number
                out += [0] * (509 - count)
        return out, shape

    def whole(self, data_blocks, origin_blocks):
        """What cache_check and the target look at before the cache starts."""
        sb = self.sb
        self.fault("CACHE-010", sb["version"] == 2 and not sb["dirty_root"], "no dirty bitset")
        self.fault("CACHE-049", sb["cache_blocks"] > data_blocks, f"{sb['cache_blocks']} cache blocks, and room for {data_blocks}")
        self.fault("CACHE-045", len(self.mapping) < sb["cache_blocks"], f"{len(self.mapping)} mappings of {sb['cache_blocks']}")
        self.fault("CACHE-027", any(f & ~3 for _, f in self.mapping), "a mapping with an unknown flag")
        for o, f in self.mapping:
            self.fault("CACHE-030", (o >= origin_blocks) if f & 1 else o, f"a mapping of origin block {o}")
        self.fault("CACHE-009", sb["version"] == 1 and any(f & 2 and not f & 1 for _, f in self.mapping), "a dirty block that is not mapped")
        for root, bits, rule in (("dirty_root", sb["cache_blocks"], "CACHE-044"), ("discard_root", sb["discard_nr_blocks"], "CACHE-050")):
            if not sb[root] or root == "dirty_root" and sb["version"] == 1:
                continue
            words, shape = self.array(sb[root], "Q")
            self.fault(rule, 64 * len(words) < bits, f"{len(words)} words of {root[:-5]} bits for {bits} blocks")
            self.fault("CACHE-080", (shape["blocks"] - 1) * 509 * 64 >= bits > 0, f"a block of {root[:-5]} bits past the last")
            if root == "dirty_root":
                self.fault("CACHE-009", any(w >> k & 1 and (i * 64 + k >= len(self.mapping) or not self.mapping[i * 64 + k][1] & 1)
                                            for i, w in enumerate(words) if w for k in range(64) if i * 64 + k < sb["cache_blocks"]), "a dirty block that is not mapped")
        if "CACHE-014" not in self.skip:
            self.space_map(self.raw[64:192], True)


class Magic(ld.Dev):
    """A device with the magic of a VDO volume in its first bytes, for a reader that does not look at it."""
    def __init__(self, dev):
        self.dev, self.size = dev, dev.size

    def read(self, off, n):
        b = self.dev.read(off, n)
        return b"dmvdo001"[off:off + n] + b[max(0, 8 - off):] if off < 8 else b


class Vdo(ld.Vdo):
    skip = ()

    def __init__(self, dev):
        self.whole = dev.size
        super().__init__(dev)
        if not self.formatted and not self.zero and "VDO-002" in self.skip:
            super().__init__(Magic(dev))
            if self.sb:
                b = dev.read(0, 105)
                p = 64 if self.geometry["major"] >= 5 else 56
                self.geometry["crc_ok"] = struct.unpack_from("<I", b, p + 33)[0] == ld.vdo_crc(b[:p + 33])

    def page(self, pbn, leaf=True):
        """A leaf of another place stops the volume, a tree page of another place counts as one that nobody wrote (load_block_map_page's
        process_page_load, finish_block_map_page_load); one with another nonce is a page nobody wrote yet (linux:drivers/md/dm-vdo/block-map.c
        vdo_validate_block_map_page)."""
        if pbn not in self._pages:
            b = self.dev.read(pbn * 4096, 4096)
            major, minor, nonce, own = struct.unpack_from("<IIQQ", b, 0)
            fresh = (major, minor) != (4, 1) or nonce != self.sb["nonce"] or not b[32]
            if not fresh and own != pbn and "VDO-019" not in self.skip:
                if not leaf:
                    return None
                raise Unsupported(f"block map page {pbn} says it is page {own}")
            self._pages[pbn] = None if fresh else b
        return self._pages[pbn]

    CHECKS = ("VDO-001", "VDO-002", "VDO-003", "VDO-004", "VDO-005", "VDO-006", "VDO-007", "VDO-008", "VDO-010", "VDO-012", "VDO-013", "VDO-014",
              "VDO-016", "VDO-017", "VDO-018", "VDO-054", "VDO-063", "VDO-064")

    def faults(self):
        """[(rule, whether it is broken)] of the geometry and the super block (linux:drivers/md/dm-vdo/encodings.c vdo_parse_geometry_block,
        vdo_decode_component_states, vdo_validate_component_states, vdo_validate_config)."""
        g, s, d = self.geometry, self.sb, self.raw_sb
        ids = [d[145 + 25 * i] for i in range(4)]
        at = {d[145 + 25 * i]: struct.unpack_from("<QQQ", d, 146 + 25 * i) for i in range(4)}
        total = sum(x[2] for x in at.values()) + g["data_start"] + 1
        slab = s["slab_size"]
        return [("VDO-006", not s["crc_ok"]), ("VDO-003", g["id"] != 5 or (g["major"], g["minor"]) not in ((4, 0), (5, 0))),
                ("VDO-001", not g["crc_ok"]),
                ("VDO-004", g["region0"] != 0 or g["region1"] != 1),
                ("VDO-005", s["size"] != 418),
                ("VDO-007", s["id"] != 0 or (s["major"], s["minor"]) != (12, 0)),
                ("VDO-008", (s["volume_major"], s["volume_minor"]) != (67, 0) or (s["component_major"], s["component_minor"]) != (41, 0)),
                ("VDO-010", not slab or slab & slab - 1),
                ("VDO-014", not s["recovery_journal_size"] or s["recovery_journal_size"] & s["recovery_journal_size"] - 1),
                ("VDO-013", s["logical_blocks"] > 1 << 40),
                ("VDO-016", s["partition_count"] != 4 or sorted(ids) != [0, 1, 2, 3]),
                ("VDO-012", total != s["physical_blocks"] or (s["physical_blocks"] - g["bio_offset"]) * 4096 > self.whole),
                ("VDO-017", (s["l_id"], s["l_major"], s["l_minor"]) != (1, 3, 0)),
                ("VDO-063", struct.unpack_from("<IIIQ", d, 245) != (2, 7, 0, 24)),
                ("VDO-064", struct.unpack_from("<IIIQ", d, 289) != (3, 2, 0, 73)),
                ("VDO-018", struct.unpack_from("<IIIQ", d, 382) != (4, 2, 0, 32)),
                ("VDO-054", s["zone_count"] > 16)]

    def data_block(self, pbn):
        """Whether it is the zero block or a data block of a slab (linux:drivers/md/dm-vdo/slab-depot.c vdo_is_physical_data_block)."""
        s = self.sb
        return not pbn or s["first_block"] <= pbn < s["last_block"] and (pbn - s["first_block"]) % s["slab_size"] < s["data_blocks"]

    def replay(self):
        """{(page, slot): (block, state)}: what the recovery journal of a dirty volume holds and the block map may not hold yet
        (linux:drivers/md/dm-vdo/repair.c parse_journal_for_recovery). Nothing when the driver finds a fault and goes read-only."""
        sb, skip = self.sb, set(self.skip)
        if 2 not in self.partitions or not sb["recovery_journal_size"]:     # a reader that goes on without a journal
            return {}
        start, size = self.partitions[2][0], self.partitions[2][1] if "VDO-162" in skip else sb["recovery_journal_size"]
        loose, heads, blocks = "VDO-022" in skip, [0, 0], {}
        for i in range(size):
            b = self.dev.read((start + i) * 4096, 4096)
            h = struct.unpack_from("<QQQQBHQQBB", b, 0)
            if any(b[:53]):
                blocks[i] = (b, h)
        count = None if "VDO-158" in skip else sb["complete_recoveries"] & 255

        for i, (b, h) in list(blocks.items()):
            if h[2] >= (1 << 48) - 1 and h[2] % size == i and h[3] == sb["nonce"]:
                if "VDO-169" not in skip:      # the driver recovers what the blocks before it hold
                    del blocks[i]
                    continue
                blocks[i] = (b, (*h[:2], h[2] & (1 << 48) - 1, *h[3:]))      # a reader that keeps 48 bits

        def valid(h):
            return loose or h[3] == sb["nonce"] and count in (None, h[9]) and h[5] <= {3: 217, 1: 311}.get(h[4], -1)
        tail, found = 0 if "VDO-165" in skip else sb["journal_start"], False
        for i in sorted(blocks):
            h = blocks[i][1]
            if valid(h) and h[2] % size == i:
                if h[2] >= tail:
                    tail, found = h[2], True
                if found:
                    heads = [max(heads[0], h[0]), max(heads[1], h[1])]
        if not found:
            return {}
        out, first, last = [], min(heads), None
        kind = blocks[first % size][1][4] if first % size in blocks else None
        for n in range(first, tail + 1):
            b, h = blocks.get(n % size, (None, None))
            last = n
            if b is None or not (valid(h) and (h[2] == n or loose)):
                last = n - 1 if not out or out[-1][0] != n else n
                break
            if h[4] != kind and "VDO-069" not in skip:
                return {}
            left, used = min(h[5], 217), 0
            for j in range(1, 8):
                x = b[j * SECTOR:(j + 1) * SECTOR]
                if not loose and (x[0] != h[8] or x[1] != h[9] or x[2] > 31):
                    break
                k = min(x[2], left)
                out += [(n, x[3 + 16 * e:19 + 16 * e]) for e in range(k)]
                left, used = left - k, used + k
                if k < 31 or not left:
                    break
            if not used:
                last = n - 1
            if (h[5] != 217 or left) and "VDO-166" not in skip and not loose:
                break
        if out and kind == 1:
            raise Unsupported("the recovery journal of a dirty volume is in the old format")
        if max(heads) > last and "VDO-070" not in skip:
            return {}
        done = {}
        for _, e in out:
            op, slot, page = e[0] & 3, e[0] >> 2 | (e[1] & 15) << 6, (e[1] >> 4) << 32 | struct.unpack_from("<I", e, 2)[0]
            (m, ms), (u, us) = (((e[x] >> 4) << 32 | struct.unpack_from("<I", e, x + 1)[0], e[x] & 15) for x in (6, 11))
            if (page >= sb["physical_blocks"] or slot >= 812) and "VDO-071" not in skip or not (self.data_block(m) and self.data_block(u)) and "VDO-047" not in skip:
                return {}
            if op == 1 and (ms != 1 or not m or u or us) and "VDO-072" not in skip:
                return {}
            done[page, slot] = m, ms
        return done

    def lookup(self, lbn):
        if not hasattr(self, "_new"):
            self._new = self.replay() if self.sb["state"] == 0 or "VDO-009" in self.skip and self.sb["state"] > 7 else {}
        leaf, slot = divmod(lbn, 812)
        index, root = divmod(leaf, self.sb["root_count"])
        slots = [slot]
        for _ in range(4):
            index, s = divmod(index, 812)
            slots.append(s)
        pbn, state, height = self.sb["root_origin"] + root, 1, 5
        if not pbn and "VDO-114" not in self.skip:      # only the first root is at block 0; the others are pages that the driver finds empty
            raise Unsupported("a root of the block map is at block 0")
        for s in reversed(slots):
            page = self.page(pbn, height == 1)
            pbn, state = self._new.get((pbn, s)) or (self.entry(page, s) if page else (0, 0))
            height -= 1
            if not height and not state and pbn and "VDO-020" in self.skip:     # a reader that goes by the block's number alone
                state = 1
            # block-map.c is_invalid_tree_entry; for a leaf's entry the same, but the zero block and a compressed one can stand there (VDO-020)
            for rule, wrong in (("VDO-057", height and state and (state > 1 or not pbn)), ("VDO-055", height and state and not self.data_block(pbn)),
                                ("VDO-020", not height and (not state and pbn or state > 1 and not pbn or not self.data_block(pbn)))):
                if wrong and rule not in self.skip:
                    raise Unsupported(f"the block map maps block {pbn} in state {state} ({rule})")
            if state == 0:
                return None
        return (pbn, state) if pbn else None

    @staticmethod
    def entry(page, slot):
        return ld.Vdo.entry(page, slot)

    def fragment(self, pbn, slot):
        b = self.dev.read(pbn * 4096, 4096)
        sizes = struct.unpack_from("<14H", b, 8)
        if "VDO-021" not in self.skip and (struct.unpack_from("<II", b, 0) != (1, 0) or not sizes[slot] or sum(sizes[:slot + 1]) > 4060):
            raise Unsupported(f"compressed block {pbn}: slot {slot} does not fit")
        if not sizes[slot]:
            return bytes(4096)
        at = 36 + sum(sizes[:slot])
        if at + sizes[slot] > 4096:
            b += self.dev.read((pbn + 1) * 4096, 4096)      # a reader that skips the check reads on into the next block
        try:
            out = ld.lz4_block(b[at:at + sizes[slot]], 4096)
            if len(out) != 4096 and "VDO-119" not in self.skip:
                raise Bad(f"{len(out)} bytes come out")
            return out.ljust(4096, b"\0")
        except (Bad, IndexError) as e:
            raise Unsupported(f"compressed block {pbn}: {e}") from None


class Integrity(ld.Integrity):
    skip, force = (), {}

    def __init__(self, dev, start=0):
        super().__init__(dev, start)
        for rule, name in (("INTEG-027", "log2_sectors_per_block"), ("INTEG-028", "integrity_tag_size"), ("INTEG-048", "integrity_tag_size")):
            if rule in self.skip and name in self.force:      # a reader that goes by the text's number
                self.sb[name] = self.force[name]
        if "INTEG-001" in self.skip and not self.formatted and not self.zero or self.force:
            self.formatted, spb = True, 1 << self.sb["log2_sectors_per_block"]
            self.entry_size = -(-(8 + 8 * spb + self.sb["integrity_tag_size"]) // 8) * 8
            self.per_sector = max(504 // self.entry_size, 1)
            self.section_sectors = self.per_sector * 8 * spb + 8
            self.tags_at = start + 4096 + self.sb["journal_sections"] * self.section_sectors * SECTOR
        if "INTEG-015" in self.skip and self.sb["flags"] & 1 and hasattr(self, "entry_size"):      # the flag makes room for a MAC too
            self.sb["flags"] ^= 1
            spb = 1 << self.sb["log2_sectors_per_block"]
            self.per_sector = 504 // self.entry_size
            self.section_sectors = self.per_sector * 8 * spb + 8
            self.tags_at = start + 4096 + self.sb["journal_sections"] * self.section_sectors * SECTOR

    def journal_faults(self):
        """[(rule, whether it is broken, why)] of the journal: each fails every later read (linux:drivers/md/dm-integrity.c replay_journal, dm_integrity_io_error)."""
        js, ids, spb = self.journal(), set(ld.COMMIT_IDS), 1 << self.sb["log2_sectors_per_block"]
        own = [{struct.unpack_from("<Q", x["raw"], j * SECTOR + 504)[0] ^ ((s << 32) ^ j) for j in range(self.section_sectors)} for s, x in enumerate(js)]
        return [("INTEG-019", any(o - ids for o in own), "a journal sector with no commit sequence"),
                ("INTEG-020", set().union(*own) >= ids, "a journal with all four commit sequences"),
                ("INTEG-021", any(sector % spb for x in js for sector, *_ in x["entries"]), "a journal entry for a sector inside a block")]

    def replay_fails(self):
        """Whether an entry that the replay writes carries another tag than that of its data (linux:drivers/md/dm-integrity.c do_journal_write,
        "tag mismatch when replaying journal"). An entry for a sector past the end is not written."""
        live, size = self.pending(), self.sb["integrity_tag_size"]
        salt = self.sb["salt"] if self.sb["flags"] & 16 else b""
        for x in self.journal() if live else ():
            for sector, n, at in x["entries"]:
                d = (8 + n * self.spb) * SECTOR
                block = b"".join(x["raw"][d + k * SECTOR:d + k * SECTOR + 504] + x["raw"][at + 8 + 8 * k:at + 16 + 8 * k] for k in range(self.spb))
                tag = x["raw"][at + 8 + 8 * self.spb:at + 8 + 8 * self.spb + size]
                # an entry for a sector inside a block is INTEG-021's own fault: a reader without that check never looks for one
                if not sector % self.spb and sector < self.sb["provided_data_sectors"] and live.get(sector) == block and tag != block_tag(salt, sector, block, size):
                    return True
        return False

    def pending(self):
        """Nothing of a journal that the driver would not replay: a reader without the check drops it and says nothing."""
        return {} if any(wrong for rule, wrong, _ in self.journal_faults() if rule != "INTEG-021") else super().pending()


def block_tag(salt, sector, data, size):
    """The crc32c tag of the block at a 512-byte sector."""
    return struct.pack("<I", ld.crc32c(salt + struct.pack("<Q", sector) + data) ^ MAX64 & 0xFFFFFFFF)[:size]


def mode_has_journal(s):
    return s.val("mode") == "J"


class Tagged(ld.Dev):
    """The data of an integrity volume, each block checked against its tag (linux:drivers/md/dm-integrity.c integrity_metadata)."""
    def __init__(self, dev, meta, data_size, discards=False):
        self.dev, self.meta, self.size, self.discards = dev, meta, data_size, discards
        self.bs, self.tag = SECTOR << meta.sb["log2_sectors_per_block"], meta.sb["integrity_tag_size"]
        # what a recalculation has not reached yet has no tag to go by; one from a dirty bitmap starts over
        flags = meta.sb["flags"]
        self.upto = 0 if flags & 4 else meta.sb["recalc_sector"] * SECTOR if flags & 2 else MAX64
        self.salt = meta.sb["salt"] if flags & 16 else b""
        self.good = {}

    def read(self, off, n):
        n = min(n, self.size - off)
        first, last = off // self.bs, -(-(off + n) // self.bs)
        raw = self.dev.read(first * self.bs, (last - first) * self.bs)
        tags = self.meta.dev.read(self.meta.tags_at + first * self.tag, (last - first) * self.tag)
        for i in range(first, last):
            if (i + 1) * self.bs > self.upto or i in self.good:
                continue
            b, tag = raw[(i - first) * self.bs:(i - first + 1) * self.bs], tags[(i - first) * self.tag:(i - first + 1) * self.tag]
            if tag != block_tag(self.salt, i * self.bs // SECTOR, b, self.tag) and not (self.discards and tag == bytes([0xF6]) * self.tag):      # DISCARD_FILLER, good only with allow_discards (dm_integrity_rw_tag)
                raise Unsupported(f"the tag of sector {i * self.bs // SECTOR} is not that of its data")
            self.good[i] = True
        return raw[off - first * self.bs:off - first * self.bs + n]


def gf_mul(a, b):
    """a times b in GF(2^8) with the polynomial 0x11d (linux:lib/raid6/mktables.c gfmul)."""
    out = 0
    while b:
        out ^= a if b & 1 else 0
        a, b = (a << 1) ^ (0x11d if a & 128 else 0), b >> 1
    return out


def times(c, b):
    return b.translate(bytes(gf_mul(c, x) for x in range(256)))


def xor(*parts):
    n = 0
    for b in parts:
        n ^= int.from_bytes(b, "little")
    return n.to_bytes(len(parts[0]), "little")


class Rebuilt(ld.Dev):
    """One data image of a raid4, 5 or 6 in a stripe where it is missing, from the other images. data: {image: its exponent in Q}, of those with
    data; p, q: the images with the parities, None when missing. another: the second missing data image (linux:lib/raid6/recov.c)."""
    def __init__(self, parts, disk, data, p, q, another):
        self.parts, self.disk, self.data, self.p, self.q, self.another, self.size = parts, disk, data, p, q, another, parts[disk].size

    def read(self, off, n):
        good = {i: self.parts[i].read(off, n) for i in self.data if i not in (self.disk, self.another)}
        power = lambda e: 1 if not e else gf_mul(2, power(e - 1))  # noqa: E731
        inverse = lambda x: next(y for y in range(1, 256) if gf_mul(x, y) == 1)  # noqa: E731
        some = next(iter(good.values()), None)
        if some is None:
            some = self.parts[self.p if self.p is not None else self.q].read(off, n)
        zero = bytes(len(some))
        if self.p is not None and self.another is None:
            return xor(self.parts[self.p].read(off, n), zero, *good.values())
        dq = xor(self.parts[self.q].read(off, n), zero, *(times(power(self.data[i]), b) for i, b in good.items()))
        gx = power(self.data[self.disk])
        if self.another is None:
            return times(inverse(gx), dq)
        gy = power(self.data[self.another])
        dp = xor(self.parts[self.p].read(off, n), zero, *good.values())
        return times(inverse(gx ^ gy), xor(times(gy, dp), dq))      # P: x + y, Q: gx x + gy y


def bad_near_far(word, disks):
    """A raid10 layout word that md refuses (linux:drivers/md/raid10.c setup_geo and setup_conf)."""
    near, far = word & 255, word >> 8 & 255
    return not near or not far or not 2 <= near * far <= disks or word >> 19 != 0 or word >> 17 & 3 == 3


class Checked(ld.Stack):
    STRICT = True

    def __init__(self, disks, skip=()):
        super().__init__(disks, skip)
        self.THIN, self.CACHE, self.VDO, self.INTEGRITY = (type(c.__name__, (c,), {"skip": self.skip}) for c in (Thin, Cache, Vdo, Integrity))
        self.why = {}      # of what is down
        self.refused, self.no_device, self.down = {g: why for g, why in self.faults.items() if g not in self.vgs}, {}, set()
        for vg in self.vgs.values():
            self.mend(vg)
        self.of = {id(s): (g, n) for g, vg in self.vgs.items() for n, lv in vg.lvs.items() for s in lv.segments}
        for name, vg in list(self.vgs.items()):
            try:
                self.check_group(vg)
            except Bad as e:
                self.refused[name] = str(e)
                del self.vgs[name]

    def bad(self, rule, wrong, why, s=None):
        """s: the segment whose table the kernel or lvm2 refuses. Its LV then does not start, nor does any LV above it."""
        if wrong and rule not in self.skip:
            if s is not None:
                self.down.add(self.of[id(s)])
                self.why[self.of[id(s)]] = f"{rule}: {why}"
            raise Bad(f"{rule}: {why}")

    def mend(self, vg):
        """What a reader puts in the place of a value that is not there, when it goes on without."""
        if "PVHDR-031" in self.skip:        # a reader that takes the start of the data from the label
            for p in vg.pvs.values():
                here = self.by_uuid.get(p.val("id"))
                for c in p.children or []:
                    if c.key == "pe_start" and here and here.data_areas:
                        c.value = here.data_areas[0][0] // SECTOR
        vg.extent = vg.extent or 8192 * SECTOR
        for rule, keys in (("SEG-073", ("start_extent", "extent_count")), ("SEG-074", ("stripe_count", "stripe_size"))):      # lvm2 keeps 32 bits of these
            for c in (c for lv in vg.lvs.values() for s in lv.segments for c in s.children if c.key in keys and rule not in self.skip):
                if isinstance(c.value, int):
                    c.value &= 0xFFFFFFFF
        if "LV-004" in self.skip:
            for name in {a for lv in vg.lvs.values() for s in lv.segments for a, _ in areas(s)[0] if a not in vg.lvs}:
                vg.pvs.setdefault(name, ld.Node(name, 0))
        for p in vg.pvs.values():
            have = {c.key: c for c in p.children or []}
            here = self.by_uuid.get(p.val("id")) if p.children else None
            for key, value in (("pe_start", 2048), ("id", (here or vg.source["pv"]).uuid)):
                if key not in have or have[key].value is None or key == "id" and here is None and self.skip and {"PV-004", "LV-004"} & set(self.skip):
                    c = ld.Node(key, 0)
                    c.value, c.kind = value, "str" if key == "id" else "int"
                    p.children = [x for x in p.children or [] if x.key != key] + [c]

    # ---- what lvm2 finds in a text (lib/format_text/import_vsn1.c, lib/metadata) -------------------------------------------------------

    def check_group(self, vg):
        self.bad("MDA-015", vg.source["ignored"], "every metadata area is marked ignored")
        for rule, why in lvmtext.faults(vg.source["vg"], vg.source["text"].root):
            self.bad(rule.rstrip("+"), rule in lvmtext.GROUP, why)
            if rule == "SNAP-038" and rule not in self.skip:      # the origin and its other snapshots run by then
                self.no_device[(vg.name, why.split(":")[0])] = f"{rule}: {why}"
            elif rule in lvmtext.LATE and rule.rstrip("+") not in self.skip:
                self.down.add((vg.name, why.split(":")[0]))
        for p in vg.pvs.values():
            u = p.val("id")
            self.bad("PVHDR-003", sum(getattr(x, "uuid", None) == u for x in self.pvs if x.label) > 1, f"two disks hold the PV {u}")
            other = next((o.name for o in self.vgs.values() if o is not vg and u in [x.val("id") for x in o.pvs.values()]), None)
            of = {e["vg"].key for e in self.texts if e["vg"] is not None and e["pv"] is self.by_uuid.get(u) and e["slot"] == 0}
            self.bad("PV-012", other in of and vg.name not in of, f"the disk {u} is one of {other}")
        ids = {}
        for lv in vg.lvs.values():
            other = ids.setdefault(lv.node.val("id"), lv.name)
            if other != lv.name and "LV-015" not in self.skip:      # the second takes over the device of the first
                self.no_device[(vg.name, other)] = f"LV-015: {lv.name} has the same id and gets the device"

    # ---- what a target says when it starts ---------------------------------------------------------------------------------------------

    inside = False      # whether dev() is at work on a volume

    def dev(self, vg, name):
        key = (vg.name, name)
        if "THIN-041" not in self.skip and any(ld.seg_type(s)[0] == "thin" and s.val("merge") is not None for s in vg.lvs[name].segments):
            return ld.Broken(0, "a snapshot that merges is not shown")
        if key in self.no_device:
            return ld.Broken(vg.lvs[name].device_extents * vg.extent, self.no_device[key])
        if (*key, "whole") not in self._devs:
            if self.inside:      # a part of the volume that is being put together: what it stands on is looked at with the whole, not while a part is half made
                return super().dev(vg, name)
            self.inside = True
            try:
                d, need = super().dev(vg, name), sorted(self.below(vg, name, set()))
                for n in need:      # what a volume stands on is looked at in full: one leg that does not start keeps a whole mirror down
                    super().dev(vg, n)
            finally:
                self.inside = False
            out = sorted(n for n in need if (vg.name, n) in self.down)
            self._devs[(*key, "whole")] = ld.Broken(d.size if d else 0, f"{out[0]} does not start: {self.why.get((vg.name, out[0]), '')}") if out else d
        return self._devs[(*key, "whole")]

    def below(self, vg, name, seen):
        """The LVs that start with an LV: itself, its parts and pools, and the snapshots of an origin."""
        if name in seen or name not in vg.lvs:
            return seen
        seen.add(name)
        for s in vg.lvs[name].segments:
            images, metas = areas(s)
            for n in [*(a for a, _ in images), *metas, *(s.val(k) for k in ld.REF_KEYS if k != "merge" and isinstance(s.val(k), str))]:
                self.below(vg, n, seen)
        for _, s, role in vg.parents.get(name, []):
            if seg_type(s)[0] == "snapshot" and role in ("origin", "cow_store"):
                self.below(vg, s.val("cow_store") or s.val("merging_store"), seen)
                self.below(vg, s.val("origin"), seen)
        return seen

    def segment(self, vg, s):
        try:
            return super().segment(vg, s)
        except Unsupported as e:
            return ld.Broken((s.val("extent_count") or 0) * vg.extent, str(e))

    def thin_pool(self, vg, name):
        key = (vg.name, name, "pool")
        if key not in self._devs:
            s = vg.lvs[name].segments[0]
            meta, data = super().thin_pool(vg, name)
            del self._devs[key]
            self.bad("THIN-004", not meta.formatted and not meta.zero, "the thin superblock has another magic", s)
            meta.formatted = meta.formatted or not meta.zero
            self.bad("THIN-005", not meta.csum_ok, "wrong checksum of the thin superblock", s)
            self.bad("THIN-006", meta.sb["blocknr"], f"the thin superblock says it is block {meta.sb['blocknr']}", s)
            self.bad("THIN-002", meta.sb["incompat_flags"], "an unknown incompatible feature", s)
            self.bad("THIN-003", meta.sb["compat_ro_flags"], "an unknown feature that forbids writing", s)
            bs = meta.sb["data_block_size"]
            self.bad("THIN-008", not 128 <= bs <= 2097152, f"a block size of {bs} sectors", s)
            self.bad("THIN-072", bs != s.val("chunk_size") and 128 <= bs <= 2097152, f"a block size of {bs} sectors, and the text says {s.val('chunk_size')}", s)
            said, has = s.val("transaction_id"), meta.sb["trans_id"]
            self.bad("THIN-001", said and has not in (said, said - 1), f"the pool is at transaction {has}, the text at {said}", s)
            try:
                meta.whole(meta.dev.size // 4096, data.size // (bs * SECTOR or 1))
            except Unsupported as e:
                self.bad("", True, f"thin_check: {e}", s)
            self._devs[key] = meta, data
        return self._devs[key]

    def thin(self, vg, s, size):
        dev, meta = super().thin(vg, s, size), self.thin_pool(vg, s.val("thin_pool"))[0]
        holes, bs = meta.holes.get(s.val("device_id")), meta.sb["data_block_size"] * SECTOR
        if not holes:
            return dev

        def block(i):
            if any(a <= i < b for a, b in holes):
                raise Unsupported(f"THIN-013: the mapping of block {i} is in a node of no kind")
            return dev, i * bs
        return ld.Mapped(size, bs, block)

    def cache_parts(self, vg, s):
        if s.val("metadata_start") is None or "CACHE-072" not in self.skip:
            return super().cache_parts(vg, s)
        d = self.plain(vg, s.val("cache_pool"))      # a reader that counts bytes in 32 bits, and takes no length for all there is
        parts = [(s.val(k + "_start") * SECTOR & U32, (s.val(k + "_len") or 0) * SECTOR) for k in ("metadata", "data")]
        return tuple(ld.Slice(d, at, n or d.size - at) for at, n in parts)

    def cache(self, vg, s, size):
        mdev, data = self.cache_parts(vg, s)
        sb = ld.fields(mdev.read(0, 4096), ld.CACHE_SB)
        origin = self.dev(vg, s.val("origin"))
        self.bad("CACHE-002", sb["magic"] != ld.CACHE_MAGIC and any(mdev.read(0, 4096)), "the cache superblock has another magic", s)
        if sb["magic"] == ld.CACHE_MAGIC:
            self.bad("CACHE-003", ld.block_csum(mdev.read(0, 4096), "cache_super") != sb["csum"], "wrong checksum of the cache superblock", s)
            self.bad("CACHE-001", sb["version"] not in (1, 2), f"cache metadata version {sb['version']}", s)
            self.bad("CACHE-007", sb["incompat_flags"], "an unknown incompatible feature", s)
            self.bad("CACHE-042", sb["compat_ro_flags"], "an unknown feature that forbids writing", s)
            pool = vg.lvs[s.val("cache_pool")].segments[0]
            size_said = s.val("chunk_size") or pool.val("chunk_size")
            self.bad("CACHE-006", size_said and sb["data_block_size"] != size_said, f"a block size of {sb['data_block_size']} sectors, and the text says {size_said}", s)
            seen = set()
            try:
                meta, bs = self.CACHE(mdev), sb["data_block_size"] * SECTOR or 1
                meta.whole(data.size // bs, -(-origin.size // bs))
            except Unsupported as e:
                self.bad("", True, f"cache_check: {e}", s)
            self.bad("CACHE-048", self.passthrough(vg, s) and any(c in meta.dirty for c, (_, f) in enumerate(meta.mapping) if f & 1), "passthrough over dirty blocks", s)
            for o, f in meta.mapping:
                if f & 1:
                    self.bad("CACHE-008", o in seen, f"two cache blocks for origin block {o}", s)
                    seen.add(o)
            if "SEG-052" in self.skip and s.val("metadata_start") is not None and s.val("metadata_format") is None:      # a reader that takes format 1, whose dirty flags stand in the mapping
                at = {o: c for c, (o, f) in enumerate(meta.mapping) if f & 3 == 3}
                return ld.Mapped(size, bs, lambda i: (data, at[i] * bs) if i in at else (origin, i * bs))
        return super().cache(vg, s, size)

    def writecache(self, vg, s, size):
        store = self.writecache_store(vg, s)
        if ld.broken(store):
            return super().writecache(vg, s, size)      # refuses
        w = ld.Writecache(store)
        sb, said = w.sb, s.val("writecache_block_size")
        self.bad("WCACHE-004", sb["magic"] not in (0, 0x23489321), "the writecache superblock has another magic", s)
        self.bad("WCACHE-005", not sb["magic"] != (not sb["version"]), "half a writecache superblock", s)
        if not w.formatted:
            return super().writecache(vg, s, size)
        self.bad("WCACHE-007", said and sb["block_size"] != said, f"blocks of {sb['block_size']} bytes, and the text says {said}", s)
        self.bad("WCACHE-009", sb["n_blocks"] * sb["block_size"] > MAX64 or sb["n_blocks"] * 16 > MAX64, f"{sb['n_blocks']} blocks", s)
        self.bad("WCACHE-051", not sb["n_blocks"], "no blocks", s)
        self.bad("WCACHE-008", w.data_start + sb["n_blocks"] * sb["block_size"] > w.dev.size, f"{sb['n_blocks']} blocks do not fit", s)
        self.bad("WCACHE-006", w.sb["version"] != 1, f"writecache version {w.sb['version']}", s)
        dev = super().writecache(vg, s, size)
        n = w.sb["block_size"] // SECTOR
        odd = set() if "WCACHE-050" in self.skip else {x // n for x, q in w.entries if q < w.sb["seq_count"] and x % n}
        if not odd:
            return dev

        def block(i):
            if i in odd:
                raise Unsupported(f"the cache holds a block that begins inside block {i}")
            return dev, i * n * SECTOR
        return ld.Mapped(size, n * SECTOR, block)

    def integrity(self, vg, s, size, journal=True, pad=None):
        meta = ld.Integrity(self.plain(vg, s.val("meta_dev"))) if s.val("meta_dev") else None
        if meta and not meta.formatted:
            self.bad("INTEG-001", not meta.zero, "the integrity superblock has another magic", s)
            if meta.dev.read(0, 8) != bytes(8):      # an empty one: a reader takes it for no metadata
                meta = self.INTEGRITY(meta.dev)
        if meta and not meta.formatted:
            return ld.Slice(self.dev(vg, s.val("origin")), 0, size)
        if not meta:
            own = ld.Integrity(self.dev(vg, s.val("origin")))
            self.bad("INTEG-010", s.val("mode") == "I" and own.formatted and own.sb["journal_sections"], "a journal beside tags inside the sectors", s)
            return super().integrity(vg, s, size, journal, pad)
        self.bad("INTEG-003", not 1 <= meta.sb["version"] <= 7, f"integrity metadata version {meta.sb['version']}", s)
        odd = self.integrity_faults(meta, s, self.dev(vg, s.val("origin")).size // SECTOR)
        for rule, wrong, why in odd:
            self.bad(rule, wrong, why, s)
        block, tag = s.val("block_size") or 512, s.val("tag_size")
        force = {"log2_sectors_per_block": (block // SECTOR).bit_length() - 1} if "INTEG-027" in self.skip and block > 4096 else {"integrity_tag_size": tag or 0} if {"INTEG-028", "INTEG-048"} & set(self.skip) and tag != meta.sb["integrity_tag_size"] else {}
        if force:
            before, self.INTEGRITY = self.INTEGRITY, type("Integrity", (self.INTEGRITY,), {"force": force})
            try:
                return self.tagged(vg, s, size, journal, pad, self.INTEGRITY(meta.dev))
            finally:
                self.INTEGRITY = before
        return self.tagged(vg, s, size, journal, pad, meta)

    def tagged(self, vg, s, size, journal, pad, meta):
        for rule, wrong, why in self.INTEGRITY(meta.dev).journal_faults() if journal and mode_has_journal(s) else ():
            self.bad(rule, wrong, why, s)
        if not hasattr(meta, "tags_at"):      # a reader that takes a version it does not know for the last one it does
            return self.dev(vg, s.val("origin"))
        if "INTEG-115" not in self.skip and journal and meta.sb["integrity_tag_size"] and s.val("internal_hash") == "crc32c" and self.INTEGRITY(meta.dev).replay_fails():
            return ld.Broken(size, "a tag mismatch when the journal is replayed")
        dev = super().integrity(vg, s, size, journal, pad)
        if "INTEG-037" in self.skip or not meta.sb["integrity_tag_size"] or s.val("internal_hash") != "crc32c" or isinstance(dev, ld.Mapped):
            return dev
        return Tagged(dev, meta, size, bool(s.val("allow_discards")))

    def integrity_faults(self, meta, s, room_for_data):
        """[(rule, whether it is broken, why)] of an integrity superblock against the text's table (linux:drivers/md/dm-integrity.c integrity_ctr)."""
        sb, block, tag, mode = meta.sb, s.val("block_size") or 512, s.val("tag_size"), s.val("mode")
        section, room = getattr(meta, "section_sectors", 0), meta.dev.size // SECTOR
        bits = sb["log2_sectors_per_block"] % 64      # the driver works out the sectors anew, and not from the superblock's number (get_provided_data_sectors)
        provided = room_for_data >> bits << bits
        tags = -(-(provided >> bits) * sb["integrity_tag_size"] // SECTOR)
        journal = sb["journal_sections"] * section
        return [("INTEG-027", block not in (512, 1024, 2048, 4096), f"block size {block}"),
                ("INTEG-028", isinstance(tag, int) and tag > 255, f"tag size {tag}"), ("INTEG-048", not tag, "no tag size"),
                ("INTEG-047", mode not in ("J", "B", "D", "R", "I"), f"mode {mode}"), ("INTEG-045", not s.val("data_sectors"), "no data_sectors"),
                ("INTEG-007", sb["log2_interleave_sectors"], "interleaved data beside a metadata device"),
                ("INTEG-008", sb["integrity_tag_size"] != tag and isinstance(tag, int) and 0 < tag < 256, f"tags of {sb['integrity_tag_size']} bytes, and the text says {tag}"),
                ("INTEG-009", not sb["journal_sections"] and mode != "I", "no journal"),
                ("INTEG-014", bool(sb["flags"] & 32) != (mode == "I"), "tags inside the sectors"),
                ("INTEG-015", sb["flags"] & 1, "a journal with a MAC"),
                ("INTEG-018", SECTOR << sb["log2_sectors_per_block"] % 64 != block and block in (512, 1024, 2048, 4096), f"another block size than the text's {block}"),
                ("INTEG-011", 8 + journal + 8 >= room or journal > U32, "the journal does not fit"),
                ("INTEG-022", 8 + journal + tags > room and 8 + journal + 8 < room, "the tags do not fit behind the journal"),
                ("INTEG-061", 0 < (s.val("data_sectors") or 0) < provided, "the text has fewer sectors than the image"),
                ("INTEG-039", (s.val("data_sectors") or 0) > provided, "the text has more sectors than the data device")]

    RESHAPES = ("RAID-037", "RAID-039", "RAID-040", "RAID-052", "RAID-089", "RAID-090", "RAID-113", "RAID-115")

    def raid_faults(self, vg, s, level, images, metas, sbs, size):
        """[(rule, whether it is broken, why)] of a set's superblocks (linux:drivers/md/dm-raid.c super_validate, lib raid_ctr)."""
        have = [sb for sb in sbs if sb]
        rebuild = ["REBUILD" in (vg.lvs[n].node.val("status") or []) for n, _ in images if n in vg.lvs]
        there = [d for d in (self.plain(vg, m) for m in metas if m in vg.lvs) if not ld.broken(d)]
        new = sum(ld.raid_super(d) is None for d in there)
        maps = [ld.safe_read(d, 4096, 256) for d in there][:1]      # the first leg's bitmap counts
        chunk = next((sb["stripe_sectors"] for sb in have if sb["level"] in (4, 5, 6)), None)
        need = {1: size, 5: size // max(len(images) - 1, 1), 6: size // max(len(images) - 2, 1)}.get(level, 0)
        offset = s.val("data_offset") if isinstance(s.val("data_offset"), int) else 0      # another kind of value is read as 0
        return [("RAID-021", any(sb["compat_features"] & ~1 for sb in have), "an unknown compatible feature"),
                ("RAID-050", have and level and new and new != sum(rebuild) and not any("RESHAPE_DELTA_DISKS_PLUS" in (vg.lvs[n].node.val("status") or []) or any("RESHAPE_DELTA_DISKS_PLUS" in ld.seg_type(x)[1] for x in vg.lvs[n].segments) for n, _ in images if n in vg.lvs), "an image without a superblock"),
                ("RAID-012", have and level and any(b[:4] != b"bitm" and any(b) for b in maps), "a bitmap with another magic"),
                ("RAID-029", level != 1 and 0 < (s.val("stripe_size") or 0) < 8, f"stripes of {s.val('stripe_size')} sectors in the text"),
                ("RAID-116", level in (4, 5, 6) and chunk is not None and (chunk < 8 or chunk & chunk - 1), f"stripes of {chunk} sectors"),
                ("RAID-027", offset % 8 or 0 < offset < 32, f"a data_offset of {s.val('data_offset')} sectors in the text"),
                ("RAID-117", level == 10 and any(not sb["flags"] & 1 and bad_near_far(sb["layout"], len(images)) for sb in have), "a raid10 layout that md does not take"),
                ("RAID-068", any(0 < sb["data_offset"] < 9 for sb in have), "data where the bitmap is"),
                ("RAID-063", any(sb["compat_features"] & 1 and not sb["sectors"] for sb in have) or any(s.val("extent_count") and self.plain(vg, n).size < need for n, _ in images if n in vg.lvs), "an image that is too short")]

    def raid(self, vg, s, t, size):
        level, _ = ld.RAID_TYPES[t]
        images, metas = areas(s)
        for rule, wrong, why in self.raid_faults(vg, s, level, images, metas, [ld.raid_super(self.plain(vg, m)) for m in metas if m in vg.lvs], size):
            self.bad(rule, wrong, why, s)
        sbs = [ld.raid_super(self.plain(vg, m)) for m in metas if m in vg.lvs]
        if len(sbs) == len(images) and all(sbs):
            for i, sb in enumerate(sbs):
                self.bad("RAID-048", sb["incompat_features"], f"image {i} asks for features {sb['incompat_features']:#x}", s)
                # an image that a finished removal freed stays listed: its superblock is behind num_devices and has no position
                freed = sb["array_position"] == 0xffffffff and i >= max(x["num_devices"] for x in sbs)
                self.bad("RAID-049", level not in (1, 10) and sb["array_position"] != i and not freed, f"image {i} says it is image {sb['array_position']}", s)
            newest = max(sbs, key=lambda sb: sb["events"])
            failed = bin(sum(w << 64 * k for k, w in enumerate([newest["failed_devices"], *newest["extended_failed"]])) & (1 << len(images)) - 1).count("1")
            if level in (1, 5, 6):
                self.bad("RAID-091", failed > {1: len(images) - 1, 5: 1, 6: 2}[level], f"{failed} of {len(images)} images have failed", s)
        gone = sum(n in vg.lvs and ld.broken(self.plain(vg, n)) for n, _ in images)
        self.bad("RAID-062", level in (4, 5, 6) and gone > (2 if level == 6 else 1), f"{gone} of {len(images)} images are missing", s)
        off = {}
        if "RAID-091" in self.skip:
            off = {"failed_devices": 0, "extended_failed": [0, 0, 0]}
        if set(self.RESHAPES) & set(self.skip):      # a reader that goes on in the old order of the images
            off = {"flags": 0, "layout": ld.RAID_TYPES[t][1]} if level == 5 else {"flags": 0}
        if {"RAID-009", "RAID-029"} & set(self.skip) and level == 5:      # a reader that goes by the text and not by the superblock
            off = {"stripe_sectors": s.val("stripe_size"), "layout": ld.RAID_TYPES[t][1]}
        if "RAID-063" in self.skip and level == 1:      # one that does not see where a short image ends
            for n, _ in images:
                for x in vg.lvs[n].segments if n in vg.lvs else ():
                    if (x.val("extent_count") or 0) < s.val("extent_count"):
                        next(c for c in x.children if c.key == "extent_count").value = s.val("extent_count")
        if "RAID-093" in self.skip and any(sbs):
            size = next(x for x in sbs if x)["array_sectors"] * SECTOR or size
        if "RAID-095" in self.skip and level == 1 and any(sbs):
            size = next(x for x in sbs if x)["sectors"] * SECTOR or size
        if off:
            with Patched(lambda sb: {**sb, **off}):
                return super().raid(vg, s, t, size)
        return super().raid(vg, s, t, size)

    def rebuilt(self, level, layout, parts, late, row, disk, why):
        """As the driver does it: which image has P and which Q, and the order in Q, is that of linux:drivers/md/raid5.c raid5_compute_sector, raid6_d0
        and raid6_idx_to_slot."""
        n = len(parts)
        gone = {i for i, p in enumerate(parts) if isinstance(p, ld.Broken)} | set(late)
        data = [ld.raid_disk(level, layout, n, row, d) for d in range(n - (2 if level == 6 else 1))]
        rest = [i for i in range(n) if i not in data]
        p, q = rest[0], None
        if level == 6 and layout >= 16:
            p, q = rest
        elif level == 6:
            p, q = rest if ((rest[0] + 1) % n == rest[1]) != (layout == 10) else rest[::-1]
        if len(gone) > len(rest):
            return super().rebuilt(level, layout, parts, late, row, disk, why)
        order = list(range(n)) if level == 5 or 8 <= layout <= 10 else [i for i in ((q + 1 + k) % n for k in range(n)) if i in data]
        another = next((i for i in data if i in gone and i != disk), None)
        return Rebuilt(parts, disk, {i: order.index(i) for i in data}, None if p in gone else p, None if q in gone else q, another)

    def snapshot(self, vg, name, s):
        cow = self.plain(vg, name)
        st = self.STORE(cow, s)
        size, n = (s.val("extent_count") or 0) * vg.extent, st.header["chunk_size"]
        try:
            self.bad("SNAP-012", not st.formatted and st.header["magic"], "the store has another magic", s)
            if not st.formatted or not st.header["valid"]:
                return super().snapshot(vg, name, s)
            self.bad("SNAP-013", st.header["version"] != 1, f"store version {st.header['version']}", s)
            self.bad("SNAP-010", n > 0x7FFFFFFF >> 9, f"a chunk size of {n} sectors", s)
            self.bad("SNAP-009", not n or n & n - 1, f"a chunk size of {n} sectors", s)
            self.bad("SNAP-016", n <= 0x7FFFFFFF >> 9 and len(st.exceptions) == st.areas * (n * 32) and (1 + (n * 32 + 1) * st.areas + 1) * n * SECTOR > cow.size, "a full area, and no room for the next", s)
            if not n:      # a reader that counts in chunks of 0 finds none
                return ld.Slice(self.plain(vg, s.val("origin")), 0, size)
        except Bad as e:
            self.down.add((vg.name, name))
            self.why[vg.name, name] = str(e)
            return ld.Broken(size, str(e))
        bs = n * SECTOR
        dev = super().snapshot(vg, name, s)
        out = {o + k for o, x in st.exceptions for k in range((x >> 56) + 1) if ((x & (1 << 56) - 1) + k + 1) * bs > cow.size}
        if not out:
            return dev
        if "SNAP-014" in self.skip:
            return self.behind(vg, name, s, st, size)

        def block(i):
            if i in out:
                raise Unsupported(f"the chunk for origin chunk {i} lies past the end of the store")
            return dev, i * bs
        return ld.Mapped(size, bs, block)

    def STORE(self, cow, s):
        said = s.val("chunk_size") if "SNAP-018" in self.skip else None
        st = ld.SnapStore(cow, said, "SNAP-015" in self.skip)
        st.header["chunk_size"] = said or st.header["chunk_size"]
        return st

    def leg_at(self, vg, name, p, at):
        if "RAID-094" not in self.skip or at < p.size:
            return super().leg_at(vg, name, p, at)
        x = vg.lvs[name].segments[-1]      # a reader that goes on behind the image on the PV
        pv, extent = areas(x)[0][0]
        end = self.pv_area(vg, pv, extent + x.val("extent_count"), 0)
        return ld.Slice(end.dev, end.start + at - p.size, p.size)

    def behind(self, vg, name, s, st, size):
        """A snapshot whose chunk past the end of its store is read from the same place behind it on the PV."""
        seg = vg.lvs[name].segments[-1]
        pv, extent = areas(seg)[0][0]
        cow = Behind(st.dev, self.pv_area(vg, pv, extent + seg.val("extent_count"), 0))
        at, bs, origin = dict(st.exceptions), st.header["chunk_size"] * SECTOR, self.plain(vg, s.val("origin"))
        return ld.Mapped(size, bs, lambda i: (cow, at[i] * bs) if i in at else (origin, i * bs))

    def vdo(self, vg, s, size):
        """As in lvmdisk, and of a dirty volume what its recovery journal holds."""
        pool = s.val("vdo_pool")
        if pool in vg.lvs and ld.seg_type(vg.lvs[pool].segments[0])[0] != "vdo-pool":
            # lvm2 puts the volume straight on the volume that the text names, whatever it is (lvm2:lib/vdo/vdo.c _vdo_add_target_line)
            return ld.Slice(self.plain(vg, pool), s.val("vdo_offset") * vg.extent, size)
        v = self.vdo_volume(vg, pool)
        state = v.sb["state"] if v.formatted else 1
        if state in range(1, 8):
            return super().vdo(vg, s, size)
        v.lookup(0)      # reads the journal
        v.sb["state"] = 2
        try:
            dev = super().vdo(vg, s, size)
        finally:
            v.sb["state"] = state
        return dev

    def vdo_volume(self, vg, pool):
        v = super().vdo_volume(vg, pool)
        self.bad("VDO-002", not v.formatted and not v.zero, "the geometry block has another magic", vg.lvs[pool].segments[0])
        if v.formatted:
            for rule, wrong in v.faults():
                self.bad(rule, wrong, "the driver refuses the VDO volume's metadata", vg.lvs[pool].segments[0])
            self.bad("VDO-015", v.sb["nonce"] != v.geometry["nonce"], "the super block belongs to another volume", vg.lvs[pool].segments[0])
        return v


class Behind(ld.Dev):
    """A device, and behind its end what follows there on the disk."""
    def __init__(self, dev, end):
        self.dev, self.end, self.size = dev, end, MAX64

    def read(self, off, n):
        if off + n <= self.dev.size:
            return self.dev.read(off, n)
        if off < self.dev.size:
            raise Unsupported("a chunk across the end of the store")
        return self.end.dev.read(self.end.start + off - self.dev.size, n)


class Patched:
    """raid_super() with another answer, while a set is put together."""
    def __init__(self, change):
        self.change = change

    def __enter__(self):
        keep = self.keep = ld.raid_super
        ld.raid_super = lambda dev: (lambda sb: sb and self.change(sb))(keep(dev))

    def __exit__(self, *_):
        ld.raid_super = self.keep
