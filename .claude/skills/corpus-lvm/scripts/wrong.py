#!/usr/bin/env python3
"""Wrong readers, run on an image's raw disks: a design's `shows` line that means one of them is proven by its reading something else.

    wrong.py SLUG... [--all]    reads the stored images; prints a line per claim. Exit 1 and `SLUG: NOT CLEAN` when a claimed reader gets the
                                right bytes everywhere the case is. --all: every reader on every case, to find claims

A design's `"wrong"`: {case: reader or [readers]}. The right content is the view's (its sha256 of each LV), where there is one, else that of
lvmdisk.py. A claim holds when that reader differs on at least one LV of the case (the LVs named after it, else those its rule holds on), or,
for a reader of texts, on the case's group. Every reader is lvmcheck.py's Checked with one mistake, so with all its checks but at most one.

For a broken form (LVM-INV-...) the claim holds when the reader returns data of an LV where the driver returns none or other data, and when
Checked itself, without the mistake, gives what the driver gives: the same bytes, the same volumes that don't start, the same reads that fail
(`lvm:readable`, 64 KiB at a time). Else the difference could come from anything, and the line says `the right reader`. The readers:"""
import argparse
import bisect
import hashlib
import json
import re
import shutil
import struct
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "tools" / "corpus").is_dir())
sys.path.insert(0, str(REPO / "tools" / "corpus" / "common"))
import fixturelib as fl  # noqa: E402
import lvmcheck as lc  # noqa: E402
import lvmdisk as ld  # noqa: E402
import tally as tl  # noqa: E402

READERS = {
    "origin-only": "reads the origin of a cache or writecache and never the cache",
    "first-dirty-word": "takes a cache block for newer than the origin only when its dirty bit is in the first 64 bits",
    "dirty-by-version": "takes every cache version below 2 for 1, whose dirty flags stand in the mapping, and reads the blocks that are not dirty from the origin",
    "first-array-block": "knows the mappings of the first array block (509 cache blocks) only",
    "passthrough-cached": "reads the cache's blocks in passthrough mode, too",
    "freed-entries": "uses the writecache entries that are free or not committed, too",
    "first-leg": "reads a mirror from its first leg, whatever the superblocks or the log say",
    "last-leg": "reads a mirror from its last leg, whatever the superblocks or the log say",
    "no-parity": "reads a RAID4/5/6 leg that is missing as zeros and one that has failed as it is, without the parity",
    "first-area": "takes the text of the first metadata area on the first PV of the group, ignored or old",
    "lowest-seqno": "takes the text with the lowest seqno",
    "ignored-areas": "takes the highest seqno, areas marked ignored included",
    "unmapped-raw": "reads an unmapped thin or VDO block from block 0 of the pool",
    "snapshot-ignored": "reads a snapshot as its origin",
    "same-number": "takes the origin's block number for the cache block of a cached block",
    "in-order": "takes a snapshot's saved chunks for lying in the order of its exceptions",
    "first-segment": "knows the first segment of each LV only, and reads on behind it on the same PVs",
    "wrong-layout": "reads a RAID4/5/6 with the neighbouring parity layout, a RAID10 as stripes without copies",
    "wrong-chunk": "reads stripes with twice the stripe size",
    "reshape-first": "takes the reshape space of each RAID image for lying before the data, whatever the superblock's data offset",
    "pe-1m": "takes the extents for starting at 1 MiB on every PV",
    "pe-header": "takes the extents for starting where the PV header's first data area does, not at the text's pe_start",
    "zero-stripes": "follows the stripes that a zero segment names",
    "no-external": "reads an unmapped block of a thin volume with an external origin as zeros",
    "origin-map": "gives a thin snapshot its origin's mapping",
    "held-root": "reads a thin pool from the root that is held for its reserved copy",
    "first-child": "knows the first child of each inner node of a thin device's mapping tree only",
    "no-wrap": "reads a text on past the end of its metadata area, where it goes on behind the area's header",
    "integrity-flat": "reads an integrity volume with inner metadata from the first sector of its origin",
    "integrity-pad": "pads the runs of tags between the data to 128 KiB, whatever the superblock's flag",
    "unchecked": "does not check the rule that the form breaks, and goes on",
    "int-wraps": "keeps the low 64 bits of a number that is too large",
    "entry-floor": "takes a writecache entry for the block that its sector lies in",
    "by-id": "looks a volume up by its ID, and of two with one ID finds the later",
    "by-start": "puts a segment at its start_extent, with zeros in the gap",
    "section-order": "puts the segments behind each other in the order in which they stand in the text",
    "no-recovery": "reads a RAID leg past the sector up to which it is recovered",
    "by-position": "orders the images of a RAID set by the positions in their superblocks, not by the text",
    "first-entry": "of two committed writecache entries or two snapshot exceptions for one block takes the first",
    "no-tags": "does not check the rule that the form breaks, nor the data of an integrity volume against its tags",
    "by-dirty": "does not check the rule that the form breaks, and reads a cache block only when its dirty bit is set, else the origin",
    "dirty-is-mapped": "does not check the rule that the form breaks, and takes a cache block for mapped when its dirty bit is set",
    "any-entry": "does not check the rule that the form breaks, and takes a cache mapping that is not 0 for valid, whatever its flag",
    "by-number": "does not check the rule that the form breaks, and works out the cache block from the number of its array block",
    "label-size": "does not check the rule that the form breaks, and takes the size of a metadata area from the label",
    "text-offset": "does not check the rule that the form breaks, and takes the data offset of a RAID set from the text",
    "by-descent": "does not check the rule that the form breaks, and looks a thin block up from the root down by the keys of each node",
    "low-32": "does not check the rule that the form breaks, and keeps the low 32 bits of an extent number",
    "as-told": "does not check the rule that the form breaks, and shows a volume with the size of the text, whatever the disk has",
    "own-stride": "does not check the rule that the form breaks, and steps from value to value by the size that the block itself gives",
    "any-place": "does not check the rule that the form breaks, and takes the block for the one that it asked for, also where two cache blocks then hold one origin block",
    "own-room": "does not check the rule that the form breaks, and numbers cache blocks by the room that each array block gives: block number times max_entries",
    "own-count": "does not check the rule that the form breaks, and numbers the entries of an array one after another by the count that each block gives",
    "not-inner-is-leaf": "does not check the rule that the form breaks, and takes a node without the mark of an internal one for a leaf",
    "meta-at-start": "takes the metadata of a cache volume from its start, whatever start the text gives",
    "vdo-by-data": "takes the VDO volume whose data the named volume holds, and decodes it",
    "no-counts": "does not check the rule that the form breaks, nor look at the counts of the thin pool's superblock, which no read needs",
    "behind-journal": "takes no notice of mode I and its rule, and puts the data of every integrity volume without a metadata device behind the journal and the first tags; it does not replay the journal",
    "missing-zeros": "does not check the rule that the form breaks, and reads zeros where a disk is missing",
    "journal-ignored": "reads past the integrity journal, or a VDO volume without its recovery",
    "zero-magic-store": "reads the exceptions of a snapshot store whose magic is 0, by the chunk size of the text",
    "merge-ignores-valid": "lays the exceptions of a merging snapshot over the origin, whatever the header's valid word says",
    "stored-dirty": "trusts the dirty bits of a cache that was not shut down, and reads the other blocks from the origin",
    "first-bitset-block": "knows the dirty bits of the first array block (32576 cache blocks) of the bitset only",
    "discard-holes": "reads a discarded block of a cached origin as zeros",
    "cleaner-is-clean": "takes a cache or writecache with the cleaner setting for flushed, and reads the origin alone",
    "last-entry": "of two committed writecache entries for one block takes the later in the table",
    "seq-before-commit": "takes a block's writecache entry with the highest sequence before it looks whether that one is committed",
    "size-count": "works out the number of writecache entries from the size of the cache volume",
    "chunk-once": "maps the start of a thin chunk through the data volume and reads the whole chunk from that one place on the PV",
    "leaf-only": "finds the next mapped block of a thin volume only in the leaf that the separators name, and takes the rest for unmapped",
}
__doc__ += "".join(f"\n    {n:18}{t}" for n, t in READERS.items())
FORGETS = {"int-wraps": ("TEXT-005", "wrap"), "by-id": ("LV-015",), "by-start": ("LV-003", "LV-004"), "section-order": ("LV-003", "LV-004"), "by-position": ("RAID-049",), "entry-floor": ("WCACHE-050",),
           "dirty-by-version": ("CACHE-001",), "behind-journal": ("INTEG-010",)}      # the checks that a reader with this mistake cannot have
RULED = {"unchecked": (), "own-stride": (), "any-place": ("CACHE-008",), "own-room": (), "own-count": (), "not-inner-is-leaf": (), "no-counts": ("THIN-105", "THIN-024"), "no-tags": ("INTEG-037",), "by-dirty": (), "dirty-is-mapped": (), "any-entry": (), "by-number": ("order",), "label-size": ("MDA-020",), "text-offset": ("RAID-068",), "by-descent": (),
         "low-32": (), "as-told": ("PV-024",), "missing-zeros": ("RAID-050",)}      # the readers that also lack the check of the rule, and what else they lack
SAME = {"VDO-016": ("VDO-012",), "VDO-007": ("VDO-005",), "INTEG-022": ("INTEG-011",), "CACHE-039": ("CACHE-009",), "CACHE-049": ("CACHE-044", "CACHE-045"), "CACHE-064": ("CACHE-009", "CACHE-045", "CACHE-081"), "CACHE-083": ("CACHE-045",),
        "MDA-009": ("MDA-003",), "THIN-011": ("THIN-027", "THIN-029"), "THIN-016": ("THIN-027",), "THIN-059": ("THIN-027",), "THIN-108": ("THIN-027",),
        "WCACHE-005": ("WCACHE-006",), "WCACHE-009": ("WCACHE-008",), "THIN-121": ("SEG-058",)}      # the checks that find the same fault from another side: who forgets one has none of them
TEXT = ("first-area", "lowest-seqno", "ignored-areas", "no-wrap")
WHOLE = 64 << 20      # an LV up to this size is compared whole, a larger one at the ranges the view names and at the first blocks between


class OwnStride:
    """A thin pool's trees, with the values where the node's own value_size puts them."""
    def node(self, n, tree):
        flags, keys, vals = super().node(n, tree)
        b, size = self.dev.read(n * 4096, 4096), lc.VALUE[tree]
        most, step = struct.unpack_from("<II", b, 20)
        out = [b[32 + most * 8 + i * step:][:size] for i in range(len(keys))]
        if any(len(v) < size for v in out):
            raise ld.Unsupported(f"node {n}: a value past the end")
        return flags, keys, out


class OwnArray:
    """A cache's mapping array, numbered or cut up by what each of its blocks says of itself."""
    def array(self, root, fmt, total=None):
        out, shape = super().array(root, fmt, total)
        if root != self.sb["mapping_root"]:
            return out, shape
        at = {}
        first = 0
        for k, v in self.walk(root, "array")[0]:
            b = self.block(struct.unpack("<Q", v)[0], "array")
            most, count, step = struct.unpack_from("<III", b, 4)
            step = step if self.how == "own-stride" else 8
            base = k * most if self.how == "own-room" else first if self.how == "own-count" else k * 509
            at.update({base + j: struct.unpack_from("<Q", b, 24 + j * step)[0] for j in range(count) if 24 + j * step + 8 <= 4096})
            first += count
        return [at.get(i, 0) for i in range(len(out))], shape


class Wrong(lc.Checked):
    def __init__(self, disks, how):
        how, _, rule = how.partition(":")
        self.how = how
        super().__init__(disks, FORGETS.get(how, ()) if how not in RULED else (rule, *SAME.get(rule, ()), *RULED[how]))
        if how == "own-stride":
            self.THIN = type("Thin", (OwnStride, self.THIN), {})
        if how in ("own-stride", "own-room", "own-count"):
            self.CACHE = type("Cache", (OwnArray, self.CACHE), {"how": how})
        if how == "low-32":
            for c in (c for vg in self.vgs.values() for lv in vg.lvs.values() for s in lv.segments for c in s.children if c.key == "stripes" and isinstance(c.value, list)):
                c.value = [x & 0xFFFFFFFF if isinstance(x, int) else x for x in c.value]
        self.by_id = {(vg.name, lv.node.val("id")): lv.name for vg in self.vgs.values() for lv in vg.lvs.values()} if how == "by-id" else {}
        if how == "section-order":
            for vg in self.vgs.values():
                for lv in vg.lvs.values():
                    lv.segments.sort(key=lambda s: s.kstart)
        if how in TEXT and how != "no-wrap":
            for name in list(self.vgs):
                texts = [e for e in self.texts if e["slot"] == 0 and e["crc_ok"] and e["vg"] is not None and e["vg"].key == name and not e["text"].bad
                         and (how != "lowest-seqno" or not e["ignored"])]
                if not texts:
                    continue
                if how == "first-area":
                    e = texts[0]
                else:
                    e = (min if how == "lowest-seqno" else max)(texts, key=lambda e: e["vg"].val("seqno") or 0)
                self.vgs[name] = ld.Vg(name, e["vg"], e["text"], e)

    def cache(self, vg, s, size):
        sound = super().cache(vg, s, size)      # with every check
        origin = self.dev(vg, s.val("origin"))
        if self.how == "stored-dirty":
            return self.mapped_cache(vg, s, size, origin, lambda meta, c: c in meta.dirty)
        if self.how == "first-bitset-block":
            return self.mapped_cache(vg, s, size, origin, lambda meta, c: c < 509 * 64 and c in meta.dirty)
        if self.how == "cleaner-is-clean" and s.val("cleaner"):
            return ld.Slice(origin, 0, size)
        if self.how == "discard-holes":
            meta = ld.CacheMeta(self.cache_parts(vg, s)[0])
            step = meta.sb["discard_block_size"] * ld.SECTOR
            words = meta.array(meta.sb["discard_root"], "Q")[0]
            return ld.Mapped(size, step, lambda i: None if i // 64 < len(words) and words[i // 64] >> (i % 64) & 1 else (sound, i * step))
        if self.how == "origin-only":
            return ld.Slice(origin, 0, size)
        if self.how == "same-number":
            mdev, data = self.cache_parts(vg, s)
            meta = ld.CacheMeta(mdev)
            bs, have = meta.sb["data_block_size"] * ld.SECTOR, {o for o, f in meta.mapping if f & 1}
            return ld.Mapped(size, bs, lambda i: (data, i * bs) if i in have and (i + 1) * bs <= data.size else (origin, i * bs))
        if self.how == "passthrough-cached" and self.passthrough(vg, s):
            return self.mapped_cache(vg, s, size, origin, lambda meta, c: True)
        if self.how == "dirty-by-version":
            return self.mapped_cache(vg, s, size, origin, lambda meta, c: meta.mapping[c][1] & 2 if meta.sb["version"] < 2 else c in meta.dirty)
        if self.how == "by-dirty":
            return self.mapped_cache(vg, s, size, origin, lambda meta, c: c in meta.dirty)
        if self.how in ("dirty-is-mapped", "any-entry"):
            mdev, data = self.cache_parts(vg, s)
            meta = ld.CacheMeta(mdev)
            bs = meta.sb["data_block_size"] * ld.SECTOR
            at = {o: c for c, (o, f) in enumerate(meta.mapping) if f & 1 or (c in meta.dirty if self.how == "dirty-is-mapped" else o or f)}
            return ld.Mapped(size, bs, lambda i: (data, at[i] * bs) if i in at else (origin, i * bs))
        if self.how == "by-number":
            mdev, data = self.cache_parts(vg, s)
            meta, at = ld.CacheMeta(mdev), {}
            bs = meta.sb["data_block_size"] * ld.SECTOR
            for k, v in meta.walk(meta.sb["mapping_root"], "array")[0]:
                b = meta.block(struct.unpack("<Q", v)[0], "array")
                most, count = struct.unpack_from("<II", b, 4)
                at.update({x >> 16: k * most + j for j, x in enumerate(struct.unpack_from(f"<{count}Q", b, 24)) if x & 1})
            return ld.Mapped(size, bs, lambda i: (data, at[i] * bs) if i in at else (origin, i * bs))
        if self.how not in ("first-dirty-word", "first-array-block"):
            return sound
        return self.mapped_cache(vg, s, size, origin, lambda meta, c: c < 509 if self.how == "first-array-block" else c < 64 and c in meta.dirty)

    def mapped_cache(self, vg, s, size, origin, use):
        mdev, data = self.cache_parts(vg, s)
        meta = ld.CacheMeta(mdev)
        bs = meta.sb["data_block_size"] * ld.SECTOR
        at = {o: c for c, (o, f) in enumerate(meta.mapping) if f & 1 and use(meta, c)}
        return ld.Mapped(size, bs, lambda i: (data, at[i] * bs) if i in at else (origin, i * bs))

    def writecache(self, vg, s, size):
        sound = super().writecache(vg, s, size)
        origin = self.dev(vg, s.val("origin"))
        if self.how == "origin-only" or self.how == "cleaner-is-clean" and s.val("cleaner"):
            return ld.Slice(origin, 0, size)
        if self.how in ("last-entry", "seq-before-commit", "size-count"):
            w = ld.Writecache(self.writecache_store(vg, s))
            bs, top = w.sb["block_size"], w.sb["seq_count"]
            entries, start = w.entries, w.data_start
            if self.how == "size-count":
                n = (w.dev.size - 64) // (bs + 16)
                while -(-(64 + 16 * n) // bs) * bs + n * bs > w.dev.size:
                    n -= 1
                v = struct.unpack(f"<{2 * n}Q", w.dev.read(64, 16 * n))
                entries, start = list(zip(v[0::2], v[1::2])), -(-(64 + 16 * n) // bs) * bs
            best = {}
            for i, (sector, seq) in enumerate(entries):
                if seq == ld.MAX64 or self.how != "seq-before-commit" and seq >= top:
                    continue
                if self.how == "last-entry" or sector not in best or seq >= best[sector][0]:
                    best[sector] = (seq, i)
            at = {sector: i for sector, (seq, i) in best.items() if seq < top}
            return ld.Mapped(size, bs, lambda i: (w.dev, start + at[i * bs // ld.SECTOR] * bs) if i * bs // ld.SECTOR in at else (origin, i * bs))
        if self.how not in ("freed-entries", "first-entry", "entry-floor"):
            return sound
        w = ld.Writecache(self.writecache_store(vg, s))
        live = {}
        for i, (x, q) in enumerate(w.entries):
            if self.how == "entry-floor" and q < w.sb["seq_count"]:
                live[x // (w.sb["block_size"] // 512) * (w.sb["block_size"] // 512)] = i
            if self.how == "freed-entries" and (q or x) or \
                    self.how == "first-entry" and q < w.sb["seq_count"] and (x not in live or q > w.entries[live[x]][1]):
                live[x] = i
        bs = w.sb["block_size"]
        return ld.Mapped(size, bs, lambda i: (w.dev, w.data_start + live[i * bs // 512] * bs) if i * bs // 512 in live else (origin, i * bs))

    def dev(self, vg, name):
        return super().dev(vg, self.by_id.get((vg.name, vg.lvs[name].node.val("id")), name))

    def plain(self, vg, name):
        parts = vg.lvs[name].segments
        if self.how == "by-start":
            out, at = [], 0
            for s in parts:
                out += [ld.Zero((s.val("start_extent") - at) * vg.extent)] if s.val("start_extent") > at else []
                out.append(self.segment(vg, s))
                at = s.val("start_extent") + s.val("extent_count")
            return ld.Concat(out)
        if self.how == "first-segment" and len(parts) > 1:
            first, extents = parts[0], sum(s.val("extent_count") for s in parts)
            a, _ = ld.areas(first)
            if ld.seg_type(first)[0] in ("striped", "linear") and a:
                legs = [self.area(vg, x, e, -(-extents // len(a))) for x, e in a]
                return ld.Slice(legs[0] if len(a) == 1 else ld.stripe(legs, first.val("stripe_size") * ld.SECTOR, legs[0].size * len(a)), 0, extents * vg.extent)
            return ld.Concat([self.segment(vg, first), *(ld.Zero(s.val("extent_count") * vg.extent) for s in parts[1:])])
        return super().plain(vg, name)

    def pv_area(self, vg, name, extent, extents):
        pv = self.by_uuid.get(vg.pvs[name].val("id"))
        if self.how == "pe-1m" and pv is not None:
            return ld.Slice(pv.disk, (1 << 20) + extent * vg.extent, extents * vg.extent)
        if self.how == "pe-header" and pv is not None and pv.data_areas:
            return ld.Slice(pv.disk, pv.data_areas[0][0] + extent * vg.extent, extents * vg.extent)
        return super().pv_area(vg, name, extent, extents)

    def area(self, vg, name, extent, extents):
        d = super().area(vg, name, extent, extents)
        return ld.Zero(d.size) if self.how == "missing-zeros" and isinstance(d, ld.Broken) else d

    def segment(self, vg, s):
        if self.how == "wrong-chunk" and ld.seg_type(s)[0] == "striped" and s.val("stripe_count", 1) > 1:
            a, _ = ld.areas(s)
            n = s.val("extent_count")
            return ld.stripe([self.area(vg, x, e, n // len(a)) for x, e in a], 2 * s.val("stripe_size") * ld.SECTOR, n * vg.extent)
        if "SEG-005" in self.skip and ld.seg_type(s)[0] == "striped" and len(ld.areas(s)[0]) != s.val("stripe_count", 1):
            a, _ = ld.areas(s)
            n = s.val("extent_count") // len(a)
            return ld.stripe([self.area(vg, x, e, n) for x, e in a], (s.val("stripe_size") or 1) * ld.SECTOR, len(a) * n * vg.extent)
        if self.how == "zero-stripes" and ld.seg_type(s)[0] == "zero" and ld.areas(s)[0]:
            a, _ = ld.areas(s)
            return self.area(vg, a[0][0], a[0][1], s.val("extent_count"))
        if ld.seg_type(s)[0] == "mirror" and self.how == "last-leg":
            a, _ = ld.areas(s)
            return self.area(vg, a[-1][0], a[-1][1], s.val("extent_count"))
        return super().segment(vg, s)

    def raid(self, vg, s, t, size):
        images, metas = ld.areas(s)
        level, layout = ld.RAID_TYPES[t]
        if self.how == "by-position":
            sbs = [ld.raid_super(self.plain(vg, m)) for m in metas]
            return super().raid(vg, Reordered(s, {sb["array_position"]: i for i, sb in enumerate(sbs)}) if all(sbs) else s, t, size)
        if self.how == "no-recovery":
            keep = ld.raid_super
            ld.raid_super = lambda dev: (lambda sb: sb and {**sb, "disk_recovery_offset": ld.MAX64})(keep(dev))
            try:
                return super().raid(vg, s, t, size)
            finally:
                ld.raid_super = keep
        if self.how == "text-offset":
            keep = ld.raid_super
            ld.raid_super = lambda dev: (lambda sb: sb and {**sb, "data_offset": s.val("data_offset", 0)})(keep(dev))
            try:
                return super().raid(vg, s, t, size)
            finally:
                ld.raid_super = keep
        if self.how == "reshape-first":
            keep = ld.raid_super
            ld.raid_super = lambda dev: (lambda sb: sb and {**sb, "data_offset": s.val("reshape_count", 0) * vg.extent // ld.SECTOR})(keep(dev))
            try:
                return super().raid(vg, s, t, size)
            finally:
                ld.raid_super = keep
        sound = super().raid(vg, s, t, size)      # with every check
        if level == 1 and self.how in ("first-leg", "last-leg"):
            return ld.Slice(self.dev(vg, images[0 if self.how == "first-leg" else -1][0]), 0, size)
        if level == 10 and self.how == "wrong-layout":      # stripes over every image, no copies
            return ld.stripe([self.dev(vg, x) for x, _ in images], s.val("stripe_size") * ld.SECTOR, size)
        if level in (5, 6) and self.how in ("no-parity", "wrong-layout", "wrong-chunk") or level == 0 and self.how == "wrong-chunk":
            parts = []
            for name, _ in images:
                d = self.dev(vg, name)
                parts.append(ld.Zero(d.size) if ld.broken(d) else d)
            chunk, n = s.val("stripe_size") * ld.SECTOR, len(parts)
            sb = next((x for x in (ld.raid_super(self.plain(vg, m)) for m in metas) if x), None)
            if sb:
                layout = 5 if sb["level"] == 4 else sb["layout"]
            if self.how == "wrong-layout":
                layout = {10: 8}.get(layout, layout ^ 1)
            if self.how == "wrong-chunk":
                chunk *= 2
            if level == 0:
                return ld.stripe(parts, chunk, size)
            data = n - (2 if level == 6 else 1)
            return ld.Mapped(size, chunk, lambda c: (parts[ld.raid_disk(level, layout, n, *divmod(c, data))], c // data * chunk))
        return sound

    def thin(self, vg, s, size):
        if self.how in ("chunk-once", "leaf-only"):
            sound = super().thin(vg, s, size)      # with every check
            if self.how == "chunk-once":
                def place(d, off):      # the PV and offset of one byte of a composed device
                    if isinstance(d, ld.Mapped):
                        i, o = divmod(off, d.bs)
                        at = d.block(i)
                        return place(at[0], at[1] + o)
                    if isinstance(d, ld.Concat):
                        start, part = next(x for x in d.parts if x[0] <= off < x[0] + x[1].size)
                        return place(part, off - start)
                    return place(d.dev, d.start + off) if isinstance(d, ld.Slice) else (d, off)
                return ld.Mapped(size, sound.bs, lambda i: (at := sound.block(i)) and place(*at))
            meta, data = self.thin_pool(vg, s.val("thin_pool"))
            bs = meta.sb["data_block_size"] * ld.SECTOR

            def found(n, key):
                """The first (block, value) at or after `key` in the one subtree that the keys name."""
                flags, keys, vals = meta.node(n, "mapping")
                if flags & 2:
                    return next(((k, struct.unpack("<Q", v)[0]) for k, v in zip(keys, vals) if k >= key), None)
                return found(struct.unpack("<Q", vals[max(bisect.bisect_right(keys, key) - 1, 0)])[0], key)
            maps, key = {}, 0
            while (hit := found(meta.tops()[s.val("device_id")], key)):
                maps[hit[0]] = hit[1] >> 24
                key = hit[0] + 1
            return ld.Mapped(size, bs, lambda i: (data, maps[i] * bs) if i in maps else None)
        dev = super().thin(vg, s, size)      # with every check
        if self.how in ("origin-map", "no-external", "held-root"):
            meta, data = self.thin_pool(vg, s.val("thin_pool"))
            ids = {n: x.val("device_id") for n, lv in vg.lvs.items() for x in lv.segments if ld.seg_type(x)[0] == "thin"}
            ident = ids.get(s.val("origin"), s.val("device_id")) if self.how == "origin-map" else s.val("device_id")
            if self.how == "held-root" and meta.sb["held_root"]:
                b = self.plain(vg, vg.lvs[s.val("thin_pool")].segments[0].val("metadata")).read(meta.sb["held_root"] * 4096, 4096)
                meta = HeldRoot(meta, b)
            maps, bs = meta.mappings(ident), meta.sb["data_block_size"] * ld.SECTOR
            return ld.Mapped(size, bs, lambda i: (data, maps[i][0] * bs) if i in maps else None)
        if self.how == "first-child":
            meta, data = self.thin_pool(vg, s.val("thin_pool"))
            maps, bs = FirstChild(meta.dev).mappings(s.val("device_id")), meta.sb["data_block_size"] * ld.SECTOR
            return ld.Mapped(size, bs, lambda i: (data, maps[i][0] * bs) if i in maps else None)
        if self.how == "by-descent":
            meta, data = self.thin_pool(vg, s.val("thin_pool"))
            root, bs = meta.tops()[s.val("device_id")], meta.sb["data_block_size"] * ld.SECTOR

            def find(i):
                n = root
                while True:
                    flags, keys, vals = meta.node(n, "mapping")
                    k = bisect.bisect_right(keys, i) - 1
                    if k < 0 or flags & 2 and keys[k] != i:
                        return None
                    n = struct.unpack("<Q", vals[k])[0]
                    if flags & 2:
                        return data, (n >> 24) * bs
            return ld.Mapped(size, bs, find)
        if self.how != "unmapped-raw":
            return dev
        _, data = self.thin_pool(vg, s.val("thin_pool"))
        block = dev.block
        return ld.Mapped(size, dev.bs, lambda i: block(i) or (data, 0))

    def cache_parts(self, vg, s):
        if self.how == "meta-at-start" and s.val("metadata_start"):
            next(c for c in s.children if c.key == "metadata_start").value = 0
        return super().cache_parts(vg, s)

    def vdo(self, vg, s, size):
        if self.how == "vdo-by-data":
            node = next(c for c in s.children if c.key == "vdo_pool")
            node.value = next((n for n, lv in vg.lvs.items() if lv.segments and ld.seg_type(lv.segments[0])[0] == "vdo-pool" and lv.segments[0].val("data") == node.value), node.value)
        if self.how == "journal-ignored":
            v = self.vdo_volume(vg, s.val("vdo_pool"))
            v.sb = {**v.sb, "state": 2}
        dev = super().vdo(vg, s, size)
        if self.how != "unmapped-raw" or not hasattr(dev, "block"):
            return dev
        v, block = self.vdo_volume(vg, s.val("vdo_pool")), dev.block
        return ld.Mapped(size, 4096, lambda i: block(i) or (v.dev, 0))

    def integrity(self, vg, s, size):
        if self.how == "integrity-flat":
            super().integrity(vg, s, size)      # with every check
            return ld.Slice(self.dev(vg, s.val("origin")), 0, size)
        return super().integrity(vg, s, size, journal=self.how not in ("journal-ignored", "behind-journal"), pad=131072 if self.how in ("integrity-pad", "behind-journal") else None)

    def snapshot(self, vg, name, s):
        sound = super().snapshot(vg, name, s)      # with every check
        if self.how == "snapshot-ignored":
            return self.plain(vg, s.val("origin"))
        if self.how in ("zero-magic-store", "merge-ignores-valid"):
            cow, origin = self.plain(vg, name), self.plain(vg, s.val("origin"))
            st = ld.SnapStore(cow)
            if self.how == "merge-ignores-valid":
                if s.val("merging_store") != name or st.header["valid"]:
                    return sound
                bs, pairs = st.header["chunk_size"] * ld.SECTOR, st.exceptions
            else:
                if st.header["magic"]:
                    return sound
                bs = s.val("chunk_size") * ld.SECTOR
                v = struct.unpack(f"<{bs // 8}Q", ld.safe_read(cow, bs, bs).ljust(bs, b"\0"))
                pairs = [(o, n) for o, n in zip(v[0::2], v[1::2]) if n]
            at = dict(pairs)
            return ld.Mapped(origin.size, bs, lambda i: (cow, at[i] * bs) if i in at else (origin, i * bs))
        if self.how == "first-entry":
            cow, origin = self.plain(vg, name), self.plain(vg, s.val("origin"))
            st = ld.SnapStore(cow)
            at, bs = dict(reversed(st.exceptions)), st.header["chunk_size"] * ld.SECTOR
            return ld.Mapped(origin.size, bs, lambda i: (cow, at[i] * bs) if i in at else (origin, i * bs))
        if self.how != "in-order":
            return sound
        cow, origin = self.plain(vg, name), self.plain(vg, s.val("origin"))
        st = ld.SnapStore(cow)
        bs = st.header["chunk_size"] * ld.SECTOR
        at = {o: 2 + k + k // st.per_area for k, (o, _) in enumerate(st.exceptions)}
        return ld.Mapped(origin.size, bs, lambda i: (cow, at[i] * bs) if i in at else (origin, i * bs))


class Reordered:
    """A raid segment whose images stand in another order: {position: index in the text}."""
    def __init__(self, seg, at):
        self.seg, self.at = seg, at

    def __getattr__(self, name):
        return getattr(self.seg, name)

    def val(self, key, default=None):
        v = self.seg.val(key, default)
        if key != "raids":
            return v
        pairs = [v[i:i + 2] for i in range(0, len(v), 2)]
        return [x for k in range(len(pairs)) for x in pairs[self.at.get(k, k)]]


class FirstChild(ld.ThinMeta):
    def walk(self, root, tree, depth=1):
        flags, keys, vals = self.node(root, tree)
        if flags & 2 or tree != "mapping":
            return super().walk(root, tree, depth)
        return self.walk(struct.unpack("<Q", vals[0])[0], tree, depth + 1)


def unwrapped(stack, name):
    """Whether a reader that doesn't wrap finds the group's current text: some area has it in one piece."""
    want = stack.vgs[name].val("seqno") if hasattr(stack.vgs[name], "val") else stack.vgs[name].source["vg"].val("seqno")
    for e in stack.texts:
        if e["slot"] == 0 and e["crc_ok"] and e["vg"] is not None and e["vg"].key == name and e["vg"].val("seqno") == want:
            m = e["pv"].mdas[e["mda"]]
            if m.disk.read(m.offset + m.slots[0]["offset"], m.slots[0]["size"]) == e["raw"]:
                return True
    return False


def HeldRoot(meta, raw):
    """The pool's metadata as its held superblock copy has it: another device root and mapping root."""
    other = ld.ThinMeta(meta.dev)
    other.sb = {**meta.sb, **{k: v for k, v in ld.fields(raw, ld.THIN_SB).items() if k.endswith("root")}}
    return other


def digest(dev):
    h = hashlib.sha256()
    for at in range(0, dev.size, 1 << 20):
        h.update(dev.read(at, min(1 << 20, dev.size - at)))
    return h.hexdigest()


def differs(bad, right, line):
    """True, False, or the reason why nobody can tell: does the wrong reader's LV hold something else than the right one's?"""
    if isinstance(right, str):     # without a right reader nothing says that it is the mistake that makes the difference
        return right
    try:
        if bad.size <= WHOLE:
            got = digest(bad)
        else:
            got = None
    except (ld.Unsupported, ld.Bad, struct.error, IndexError, KeyError, TypeError) as e:
        return f"the wrong reader stops: {type(e).__name__} {e}"
    want = ((line or {}).get("content") or {}).get("sha256")
    if got and want:
        return got != want
    try:
        if bad.size != right.size:
            return True
        ends = [(r["offset"], min(r["length"], 1 << 20)) for r in ((line or {}).get("content") or {}).get("ranges") or []] or [(0, min(right.size, WHOLE))]
        return any(bad.read(at + k, min(65536, n - k)) != right.read(at + k, min(65536, n - k)) for at, n in ends for k in range(0, n, 65536))
    except (ld.Unsupported, ld.Bad, struct.error, IndexError, KeyError, TypeError) as e:
        return f"no right content here: {type(e).__name__} {e}"


def lvs_of(case, stack, facts, design):
    """The (group, LV) a case is about: the shown ones named after it, else those the case's steps name, else those its rule
    holds on, else (a form of the whole set) all."""
    name = ld.disk_name(case)
    lvs = [(g, n) for g, vg in stack.vgs.items() for n, lv in vg.lvs.items()]
    seen = [(g, n) for g, n in lvs if "VISIBLE" in (stack.vgs[g].lvs[n].node.val("status") or [])
            or any(role == "cow_store" for _, _, role in stack.vgs[g].parents.get(n, []))]      # a snapshot is hidden in the text and shown
    own = [x for x in seen if re.match(re.escape(name) + r"(?![0-9])", x[1])] or [x for x in seen if re.match(re.escape(name) + r"(?![0-9])", x[0])]
    if own:
        return own
    rule = tl.load_rules("lvm").get(case, ("-", ""))[0]
    where = tl.evaluate_all(tl.parse(rule), facts, tl.plugin("lvm").VOLUME_PREFIXES) if rule != "-" and facts else None
    at = {tuple(p.split("#")[0].strip("/").split("/")[:2]) for p in where} if isinstance(where, list) else set()
    words = {w for s in design["steps"] if case in (s.get("case") or []) for a in s["argv"] for w in re.split(r"[/:,\s]", a)}
    return [x for x in seen if x[1] in words] or [x for x in lvs if x in at] or seen


FAILS = (ld.Unsupported, ld.Bad, struct.error, IndexError, KeyError, TypeError, ValueError, ZeroDivisionError)
STEP = 65536


def shown(stack, why=None):
    """{/VG/LV: its content, or None where it does not start} of the volumes that a user sees. why: a dict that gets the reasons."""
    out = {}
    for g, vg in stack.vgs.items():
        for n, lv in vg.lvs.items():
            if any(ld.seg_type(x)[0] in ("thin-pool", "cache-pool", "vdo-pool", "snapshot") for x in lv.segments) or \
                    "VISIBLE" not in (lv.node.val("status") or []) and not any(r == "cow_store" for _, _, r in vg.parents.get(n, [])):
                continue
            try:
                d = stack.dev(vg, n)
                out[f"/{g}/{n}"] = None if isinstance(d, ld.Broken) or isinstance(d, ld.Concat) and d.parts and all(isinstance(p, ld.Broken) for _, p in d.parts) else d
                if out[f"/{g}/{n}"] is None and why is not None:
                    why[f"/{g}/{n}"] = getattr(d, "why", None) or d.parts[0][1].why
            except FAILS as e:
                out[f"/{g}/{n}"] = None
                if why is not None:
                    why[f"/{g}/{n}"] = f"{type(e).__name__} {e}"
    return out


def reads(dev):
    """({start of a part of STEP bytes: its bytes, None where the read fails}) of a volume."""
    out = {}
    for at in range(0, dev.size, STEP):
        try:
            out[at] = dev.read(at, min(STEP, dev.size - at))
        except FAILS:
            out[at] = None
    return out


def summary(dev):
    """What the view says of a volume: (sha256, None), or (None, {"ranges", "sha256"} of the parts that can be read), or None: nothing."""
    if dev is None:
        return None
    if dev.size >= 1 << 40:      # no disk here is as large: that much is wrong already
        return None, {"ranges": [[0, dev.size]], "sha256": "not read"}
    parts = reads(dev)
    h, ranges = hashlib.sha256(), []
    for at, b in parts.items():
        if b is not None:
            h.update(b)
            if ranges and sum(ranges[-1]) == at:
                ranges[-1][1] += len(b)
            else:
                ranges.append([at, len(b)])
    if not ranges:
        return None
    return (h.hexdigest(), None) if len(ranges) == 1 and ranges[0] == [0, dev.size] else (None, {"ranges": ranges, "sha256": h.hexdigest()})


def driver(line):
    """summary() of a view's line."""
    sha = ((line or {}).get("content") or {}).get("sha256")
    some = (line or {}).get("lvm:readable") or {}
    return (sha, None) if sha else (None, some) if some.get("ranges") else None


def judge_break(bad, right, view):
    """(LVs of which the wrong reader returns what the driver does not, why the right reader is not the driver's) of a rule's claim."""
    good, wrong = {p: summary(d) for p, d in shown(right).items()}, {p: summary(d) for p, d in shown(bad).items()}
    off = [] if view is None else [f"{p}: the right reader: {good.get(p) or 'nothing'}, the driver: {driver(view.get(p)) or 'nothing'}"
                                   for p in sorted(set(good) | set(wrong)) if good.get(p) != driver(view.get(p))]
    return [p for p, w in wrong.items() if w is not None and w != good.get(p)], off


def judge(disks, claims, design, facts=None, view=None):
    """[(case, reader, result)] of claims [(case, reader)]: result `proven: /VG/LV...`, `not proven`, or `cannot tell: why`."""
    opened = [ld.Disk(str(d)) for d in disks]
    try:
        right = lc.Checked(opened)
        stacks, out = {}, []
        for case, how in claims:
            word = how
            how = f"{how}:{case[8:]}" if how in RULED else how
            if how not in stacks:
                stacks[how] = Wrong(opened, how)
            bad, hits, unsure = stacks[how], [], []
            if "-INV-" in case:
                hits, off = judge_break(bad, right, view)
                out.append((case, word, f"not proven: {'; '.join(off)}" if off else f"proven: {' '.join(hits)}" if hits else "not proven"))
                continue
            targets = lvs_of(case, right, facts, design)
            if how in TEXT:
                name = ld.disk_name(case)
                groups = [g for g in right.vgs if re.match(re.escape(name) + r"(?![0-9])", g)] or sorted({g for g, _ in targets}) or list(right.vgs)
                hits = [f"/{g}" for g in groups if (not unwrapped(right, g) if how == "no-wrap" else bad.vgs[g].source["raw"] != right.vgs[g].source["raw"])]
            else:
                for g, n in targets:
                    try:
                        a = bad.dev(bad.vgs[g], n)
                    except (ld.Unsupported, ld.Bad, struct.error, IndexError, KeyError, TypeError) as e:
                        unsure.append(f"/{g}/{n}: {type(e).__name__} {e}")
                        continue
                    try:
                        b = right.dev(right.vgs[g], n)
                    except (ld.Unsupported, ld.Bad, struct.error, IndexError, KeyError, TypeError) as e:
                        b = f"no right content here: {type(e).__name__} {e}"
                    if view is None and any(x.startswith(f"{n}_rimage_0_imeta") for x in right.vgs[g].lvs):
                        unsure.append(f"/{g}/{n}: lvmdisk.py checks no integrity tag, so the driver may read another leg")
                        continue
                    d = differs(a, b, (view or {}).get(f"/{g}/{n}"))
                    (hits if d is True else unsure if d else []).append(f"/{g}/{n}" + ("" if d is True else f": {d}"))
            out.append((case, how, f"proven: {' '.join(hits)}" if hits else f"cannot tell: {'; '.join(unsure)}" if unsure else "not proven"))
        return out
    finally:
        for d in opened:
            d.f.close()


def claims_of(design):
    return [(c, h) for c, v in (design.get("wrong") or {}).items() for h in ([v] if isinstance(v, str) else v)]


def problems(design, disks, facts=None, view=None):
    """The claims of a design that do not hold; without a view, one whose right content is unknown here waits for the final build."""
    return [f"wrong reader: {c}: {h}: {r}" for c, h, r in judge(disks, claims_of(design), design, facts, view)
            if not r.startswith("proven") and (view is not None or not r.startswith("cannot tell: ") or "wrong reader stops" in r)]


def stored(slug, work, every=False):
    """(claims judged, problems) of the stored images against their view, unpacked under `work`."""
    design = json.loads((REPO / "catalog" / "lvm" / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    claims = claims_of(design)
    if every:
        cases = sorted({c for s in design["steps"] for c in s.get("case") or []})
        claims = [(c, h) for c in cases for h in READERS]
    if not claims:
        return []
    view = {}
    for x in (REPO / "images" / "lvm" / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines():
        e = json.loads(x)
        if "path" in e:
            view[e["path"]] = e
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        disks = []
        for n in range(1 + len(design["configuration"].get("devices") or [])):
            disks.append(work / f"{n}.dd")
            fl.unpack_image(fl.image_dir("lvm") / f"{slug}-img{n}.vhdx", disks[-1])
        facts = tl.file_facts(tl.plugin("lvm"), disks[0], [(d, "pv") for d in disks[1:]])
        return judge(disks, claims, design, facts, view)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="+")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    good = True
    for s in a.slugs:
        try:
            found = stored(s, Path("/root") / f"wrong-{s}", a.all)
        except (OSError, ValueError, KeyError, tl.Fatal, fl.Fatal) as e:
            print(f"{s}: FAILED: {type(e).__name__}: {e}")
            good = False
            continue
        print(f"{s}: {sum(r.startswith('proven') for _, _, r in found)} of {len(found)} proven", flush=True)
        for c, h, r in found:
            if r != "not proven" if a.all else not r.startswith("proven"):
                print(f"{s}\t{c}\t{h}\t{r}", flush=True)
        if not a.all and any(not r.startswith("proven") for _, _, r in found):
            print(f"{s}: NOT CLEAN")
            good = False
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
