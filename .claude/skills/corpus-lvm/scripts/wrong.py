#!/usr/bin/env python3
"""Wrong readers, run on an image's raw disks: a design's `shows` line that means one of them is proven by its reading something else.

    wrong.py SLUG... [--all]    reads the stored images; prints a line per claim. Exit 1 and `SLUG: NOT CLEAN` when a claimed reader gets the
                                right bytes everywhere the case is. --all: every reader on every case, to find claims

A design's `"wrong"`: {case: reader or [readers]}. FORGETS, RULED and SAME name checks by lvmcheck.py's numbers. The right content is the view's (its sha256 of each LV), where there is one, else that of
lvmdisk.py. A claim holds when that reader differs on at least one LV of the case (the LVs named after it, else those its rule holds on), or,
for a reader of texts, on the case's group. Every reader is lvmcheck.py's Checked with one mistake, so with all its checks but at most one.

For a broken form (the break of a rule) the claim holds when the reader returns data of an LV where the driver returns none or other data, and when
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
import tally_lvm as tn  # noqa: E402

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
    "same-number": "takes the origin's block number for the cache block of a cached block, in a writecache of every block, whatever the entries say",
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
    "as-empty": "takes what it cannot start for something that was never written: the origin alone of a cache, writecache or snapshot, zeros for all else",
    "origin-bare": "does not check the rule that the form breaks, and reads the origin of an integrity volume as it is, without a journal",
    "inline-by-flag": "does not check the rule that the form breaks, and takes the superblock's flag for tags inside the sectors, with the data behind the superblock",
    "interleaved": "takes the origin of an integrity volume with a metadata device for one with the tags between the data",
    "provided-size": "takes the size of an integrity volume from its superblock",
    "replay-untagged": "replays an integrity journal without a look at the entries' tags, and does not check the data either",
    "replay-by-number": "replays the journal sections in the order of their commit numbers",
    "replay-torn": "replays a journal section whose sectors do not all have one commit sequence",
    "no-superblock": "reads a RAID set by the text alone, without its superblocks",
    "no-offset": "reads every RAID image from its start, whatever data offset the superblock or the text says",
    "old-geometry": "does not check the rule that the form breaks, and reads a set in a reshape in its old geometry throughout",
    "new-geometry": "takes the geometry of the fields for a reshape, whether one runs or not",
    "far-one-set": "rotates the far copies of a RAID10 over all images, whatever the sets of the layout",
    "legs-joined": "puts the legs of a mirror or RAID1 behind each other",
    "by-rimage-number": "takes the place of a RAID image from the number in its name",
    "stripes-sorted": "sorts the stripes by the names of their PVs",
    "extent-stripes": "maps one extent after the other to the stripes",
    "sector-32": "keeps the low 32 bits of a sector number on a PV",
    "size-32": "keeps the low 32 bits of the number of sectors of a volume",
    "by-name": "puts the segments behind each other in the order of their names as text",
    "pvmove-source": "reads every segment of a pvmove volume from its first area",
    "region-default": "reads the last leg where the mirror log has the region in sync, counted in regions of 2 MiB",
    "any-leg": "reads the first leg that is there, in sync or not",
    "pv-by-place": "takes a PV whose id is on no disk by its place in the text",
    "no-octal": "reads a number with a leading 0 as decimal",
    "plus-is-zero": "reads 0 for a number with a plus sign",
    "list-is-zero": "reads 0 where a list with one number stands for a number",
    "slot-1": "takes the text of the precommitted slot 1",
    "ring-start": "takes the text at the start of the metadata area's ring",
    "swap-pool": "swaps the data and the metadata volume of a thin pool",
    "first-tree": "takes the first mapping tree of a thin pool for every volume",
    "ext-past-end": "reads on past the end of an external origin",
    "ext-one-level": "follows an external origin one level only",
    "ext-ignored-below": "gives zeros where the external origin itself is not mapped",
    "shift-chunks": "takes the thin chunk size for the next lower power of 2",
    "whole-chunks": "takes the size of a volume as whole chunks and drops the rest",
    "text-chunk": "takes the chunk size of a thin pool or snapshot from the text",
    "no-merge": "shows an origin with a merge under way as it is, without the merge",
    "vdo-raw": "reads the data volume of a VDO pool as plain blocks",
    "bitset-only": "looks for the dirty bits of every cache version in the bitset, and reads what is not dirty from the origin",
    "invalid-ignored": "reads the exceptions of a snapshot whose header says that it is not valid",
    "origin-size": "takes the size of a snapshot from its origin",
    "first-cow": "takes the store of an origin's first snapshot for each of its snapshots",
    "no-vdo-offset": "maps a VDO volume from the start of the pool",
    "vdo-head": "takes 512 KiB for the header of every VDO pool",
    "replay-always": "replays the recovery journal of a VDO volume in any state",
    "partitions-by-place": "takes the partitions of a VDO volume by their place in the table",
    "same-block": "takes a VDO volume's logical block from the data block with the same number",
    "short-tree": "takes the last tree page of a VDO block map for the data",
    "raw-fragments": "gives a compressed VDO block as it is stored",
    "torn-sectors": "does not look at the check byte and recovery count of a journal sector",
    "journal-no-wrap": "ends the replay of a VDO journal at the last block of its area",
    "top-tree": "looks a virtual block up in the tree of the thin devices, without the device id",
    "size-by-map": "takes the size of a thin volume from its highest mapping",
    "vdo-size-sb": "takes the size of a VDO volume from the super block's logical_blocks",
    "vdo-size-pool": "takes the size of a VDO volume from its pool",
    "extent-4m": "takes 4 MiB for the extent size of every group",
    "extent-power-of-2": "rounds the extent size up to a power of 2",
    "by-lv-id": "knows a volume by its LV id alone, whatever the group",
}
__doc__ += "".join(f"\n    {n:18}{t}" for n, t in READERS.items())
FORGETS = {"int-wraps": ("TEXT-005", "wrap"), "by-id": ("LV-015",), "by-start": ("LV-003", "LV-004"), "section-order": ("LV-003", "LV-004"), "by-position": ("RAID-049",), "entry-floor": ("WCACHE-050",),
           "replay-untagged": ("INTEG-115", "INTEG-037"), "no-merge": ("THIN-041",), "provided-size": ("RAID-063",), "any-leg": ("RAID-050",), "text-chunk": ("SNAP-018", "THIN-072"), "far-one-set": ("RAID-117",), "slot-1": (), "ring-start": (),
           "dirty-by-version": ("CACHE-001",), "behind-journal": ("INTEG-010",)}      # the checks that a reader with this mistake cannot have
RULED = {"unchecked": (), "own-stride": (), "any-place": ("CACHE-008",), "own-room": (), "own-count": (), "not-inner-is-leaf": (), "no-counts": ("THIN-105", "THIN-024"), "no-tags": ("INTEG-037",), "by-dirty": (), "dirty-is-mapped": (), "any-entry": (), "by-number": ("order",), "label-size": ("MDA-020",), "text-offset": ("RAID-068",), "by-descent": (),
         "low-32": (), "origin-bare": ("INTEG-037",), "inline-by-flag": ("INTEG-037",), "old-geometry": (), "as-told": ("PV-024",), "missing-zeros": ("RAID-050",)}      # the readers that also lack the check of the rule, and what else they lack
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
        if self.how == "same-number":
            w = ld.Writecache(self.writecache_store(vg, s))
            bs = w.sb["block_size"]
            return ld.Mapped(size, bs, lambda i: (w.dev, w.data_start + i * bs) if i < w.sb["n_blocks"] else (origin, i * bs))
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


RAW = {"no-octal": (rb"(= )0+([1-9]\d*)", rb"\1\2"), "plus-is-zero": (rb"(= )\+\d+", rb"\g<1>0"), "list-is-zero": (rb"(pe_start ?= ?)\[ ?\d+ ?\]", rb"\g<1>0")}


def cut(dev, size):
    return ld.Slice(dev, 0, size)


class More(Wrong):
    """The readers that need no part of lvmcheck.py but the one that they get wrong."""

    def __init__(self, disks, how):
        super().__init__(disks, how)
        how = self.how
        if how in RAW:
            for name, vg in list(self.vgs.items()):
                raw = re.sub(*RAW[how], vg.source["raw"])
                t = ld.Text(raw, self.skip)
                e = {**vg.source, "raw": raw, "text": t, "vg": next(c for c in t.root.children if c.children is not None)}
                self.vgs[name] = ld.Vg(name, e["vg"], t, e)
        if how == "slot-1":
            for e in self.texts:
                if e["slot"] == 1 and e["vg"] is not None:
                    self.vgs[e["vg"].key] = ld.Vg(e["vg"].key, e["vg"], e["text"], e)
        if how == "ring-start":
            for name, vg in list(self.vgs.items()):
                m = vg.source["pv"].mdas[vg.source["mda"]]
                raw = m.disk.read(m.offset + 512, 1 << 16).split(b"\0")[0]
                t = ld.Text(raw, self.skip)
                node = next((c for c in t.root.children if c.children is not None), None)
                if node is not None:
                    self.vgs[name] = ld.Vg(name, node, t, {**vg.source, "raw": raw, "text": t, "vg": node})
        if how in ("extent-4m", "extent-power-of-2"):
            for vg in self.vgs.values():
                vg.extent = 4 << 20 if how == "extent-4m" else 1 << (vg.extent - 1).bit_length()
        if how == "by-name":
            for vg in self.vgs.values():
                for lv in vg.lvs.values():
                    lv.segments.sort(key=lambda s: s.key)
        if how == "no-offset":
            for c in (c for vg in self.vgs.values() for lv in vg.lvs.values() for s in lv.segments for c in s.children if c.key == "data_offset"):
                c.value = 0
        if how in ("replay-by-number", "replay-torn"):
            self.INTEGRITY = type("Integrity", (self.INTEGRITY,), {"pending": lambda x: replay(x, how)})

    def bad(self, rule, wrong, why, s=None):
        return super().bad(rule, wrong, why, None if self.how == "as-empty" else s)

    def pv_area(self, vg, name, extent, extents):
        if self.how == "pv-by-place" and vg.pvs[name].val("id") not in self.by_uuid:
            pv = self.pvs[list(vg.pvs).index(name)]
            return ld.Slice(pv.disk, vg.pvs[name].first("pe_start") * ld.SECTOR + extent * vg.extent, extents * vg.extent)
        d = super().pv_area(vg, name, extent, extents)
        if self.how == "sector-32" and isinstance(d, ld.Slice):
            return ld.Slice(d.dev, d.start % (ld.SECTOR << 32), d.size)
        return d

    def dev(self, vg, name):
        if self.how == "by-lv-id":
            for g in sorted(self.vgs):
                n = next((n for n, lv in self.vgs[g].lvs.items() if lv.node.val("id") == vg.lvs[name].node.val("id")), None)
                if n:
                    return super().dev(self.vgs[g], n)
        return super().dev(vg, name)

    def plain(self, vg, name):
        d = super().plain(vg, name)
        return cut(d, d.size % (ld.SECTOR << 32)) if self.how == "size-32" else d

    def segment(self, vg, s):
        t, a = ld.seg_type(s)[0], ld.areas(s)[0]
        n = s.val("extent_count") or 0
        if t == "striped" and len(a) > 1 and self.how in ("stripes-sorted", "extent-stripes"):
            a = sorted(a) if self.how == "stripes-sorted" else a
            return ld.stripe([self.area(vg, x, e, n // len(a)) for x, e in a], vg.extent if self.how == "extent-stripes" else s.val("stripe_size") * ld.SECTOR, n * vg.extent)
        if t == "mirror":
            legs = [self.area(vg, x, e, n) for x, e in a]
            if self.how == "pvmove-source":
                return legs[0]
            if self.how == "any-leg":
                return next((x for x in legs if not ld.broken(x)), legs[0])
            if self.how == "legs-joined":
                return ld.Concat(legs)
            if self.how == "region-default" and s.val("mirror_log"):
                bits = self.dev(vg, s.val("mirror_log")).read(1024, 4096)
                step = s.val("region_size") * ld.SECTOR
                return ld.Mapped(n * vg.extent, step, lambda i: (legs[-1] if bits[(k := i * step >> 21) // 8] >> k % 8 & 1 else legs[0], i * step))
        d = super().segment(vg, s)
        if self.how == "as-empty" and isinstance(d, ld.Broken):
            return cut(self.dev(vg, s.val("origin")), d.size) if t in ("cache", "writecache") else ld.Zero(n * vg.extent)
        if self.how == "whole-chunks" and isinstance(d, ld.Mapped) and t in ("thin", "cache"):
            return cut(d, d.size // d.bs * d.bs)
        return d

    def raid(self, vg, s, t, size):
        images, _ = ld.areas(s)
        if self.how == "legs-joined" and t == "raid1":
            return ld.Concat([self.dev(vg, x) for x, _ in images])
        if self.how == "by-rimage-number":
            return super().raid(vg, Reordered(s, {int(re.search(r"_(\d+)$", x)[1]): i for i, (x, _) in enumerate(images)}), t, size)
        change = {"no-superblock": lambda sb: None, "no-offset": lambda sb: {**sb, "data_offset": 0, "flags": sb["flags"] & ~1}, "far-one-set": lambda sb: {**sb, "layout": sb["layout"] & 0x1FFFF},
                  "old-geometry": lambda sb: {**sb, "flags": sb["flags"] & ~1, "incompat_features": 0},
                  "new-geometry": lambda sb: {**sb, "flags": sb["flags"] & ~1, "layout": sb["new_layout"], "stripe_sectors": sb["new_stripe_sectors"], "level": sb["new_level"]}}.get(self.how)
        if change:
            with lc.Patched(change):
                return super().raid(vg, s, t, size)
        return super().raid(vg, s, t, size)

    def integrity(self, vg, s, size, **more):
        origin = self.dev(vg, s.val("origin"))
        if self.how == "origin-bare":
            return cut(origin, size)
        if s.val("meta_dev"):
            meta = ld.Integrity(self.plain(vg, s.val("meta_dev")))
            if self.how == "inline-by-flag" and meta.sb["flags"] & 32:
                return ld.Slice(origin, 4096, size)
            if self.how == "interleaved":
                run = max(-(-(meta.sb["integrity_tag_size"] << 15) // 131072), 1) * 131072
                return ld.Mapped(size, ld.SECTOR << 15, lambda i: (origin, meta.tags_at + i * (ld.SECTOR << 15) + (i + 1) * run))
        d = super().integrity(vg, s, size, **more)
        if self.how == "provided-size":
            here = self.plain(vg, s.val("meta_dev")) if s.val("meta_dev") else origin
            return cut(d, ld.Integrity(here).sb["provided_data_sectors"] * ld.SECTOR)
        return d

    def thin_pool(self, vg, name):
        meta, data = super().thin_pool(vg, name)
        p = vg.lvs[name].segments[0]
        if self.how == "swap-pool":
            return meta, self.plain(vg, p.val("metadata"))
        if self.how == "vdo-raw":
            for x in vg.lvs[p.val("pool")].segments:
                if ld.seg_type(x)[0] == "vdo":
                    return meta, self.plain(vg, vg.lvs[x.val("vdo_pool")].segments[0].val("data"))
        return meta, data

    def thin(self, vg, s, size):
        d = super().thin(vg, s, size)
        if self.how == "size-by-map":
            meta = self.thin_pool(vg, s.val("thin_pool"))[0]
            bs = meta.sb["data_block_size"] * ld.SECTOR
            return super().thin(vg, s, (max(meta.mappings(s.val("device_id")), default=-1) + 1) * bs)
        if self.how not in ("top-tree", "first-tree", "ext-past-end", "ext-one-level", "ext-ignored-below", "shift-chunks", "text-chunk"):
            return d
        meta, data = self.thin_pool(vg, s.val("thin_pool"))
        bs, maps = meta.sb["data_block_size"] * ld.SECTOR, meta.mappings(s.val("device_id"))
        if self.how == "first-tree":
            maps = meta.mappings(min(meta.tops()))
        if self.how == "top-tree":
            maps = {k: (v >> 24, 0) for k, v in meta.tops().items()}
        step = bs
        if self.how == "shift-chunks":
            step = 1 << bs.bit_length() - 1
        if self.how == "text-chunk":
            step = vg.lvs[s.val("thin_pool")].segments[0].val("chunk_size") * ld.SECTOR
        name = s.val("external_origin")
        ext = self.dev(vg, name) if name else None
        if ext and self.how == "ext-past-end":
            x = vg.lvs[name].segments[-1]
            if ld.seg_type(x)[0] in ("striped", "linear") and len(ld.areas(x)[0]) == 1:
                (pv, first), = ld.areas(x)[0]
                here = self.pv_area(vg, pv, first + x.val("extent_count"), 0)
                ext = ld.Concat([ext, ld.Slice(here.dev, here.start, size)])
        if ext and self.how in ("ext-one-level", "ext-ignored-below"):
            x = vg.lvs[name].segments[0]
            if ld.seg_type(x)[0] == "thin":
                m2, d2 = self.thin_pool(vg, x.val("thin_pool"))
                b2, at = m2.sb["data_block_size"] * ld.SECTOR, m2.mappings(x.val("device_id"))
                ext = ld.Mapped(ext.size, b2, lambda i: (d2, at[i][0] * b2) if i in at else None)
        return ld.Mapped(size, step, lambda i: (data, maps[i][0] * step) if i in maps else (ld.Padded(ext), i * step) if ext and i * step < ext.size else None)

    def cache(self, vg, s, size):
        d = super().cache(vg, s, size)
        return self.mapped_cache(vg, s, size, self.dev(vg, s.val("origin")), lambda meta, c: meta.sb["version"] > 1 and c in meta.dirty) if self.how == "bitset-only" else d

    def STORE(self, cow, s):
        st = super().STORE(cow, s)
        if self.how == "invalid-ignored" and st.formatted:
            st.header["valid"] = 1
        return st

    def snapshot(self, vg, name, s):
        if self.how == "first-cow":
            name = min(x.val("cow_store") for lv in vg.lvs.values() for x in lv.segments if x.val("cow_store") and x.val("origin") == s.val("origin"))
        d = super().snapshot(vg, name, s)
        if self.how == "as-empty" and isinstance(d, ld.Broken):
            self.down.discard((vg.name, name))
            return cut(self.plain(vg, s.val("origin")), d.size)
        if self.how == "origin-size":
            o, cow, st = self.plain(vg, s.val("origin")), self.plain(vg, name), self.STORE(self.plain(vg, name), s)
            at, bs = dict(st.exceptions), st.header["chunk_size"] * ld.SECTOR
            return ld.Mapped(o.size, bs, lambda i: (cow, at[i] * bs) if i in at else (o, i * bs))
        return d

    def vdo_volume(self, vg, pool):
        new = (vg.name, pool, "vdo") not in self._devs
        v = super().vdo_volume(vg, pool)
        if not new or not v.formatted:
            return v
        sb = v.sb
        if self.how == "replay-always":
            sb["state"] = 0
        if self.how == "partitions-by-place":
            order = [v.raw_sb[145 + 25 * i] for i in range(4)]
            ids = dict(zip(range(4), (v.partitions[p] for p in order)))
            sb["root_origin"] += ids[0][0] - v.partitions[0][0]
            v.partitions = ids
        if self.how == "same-block":
            v.lookup = lambda i: (sb["first_block"] + i, 1)
        if self.how == "short-tree":
            pages, whole = {}, v.page

            def page(pbn, leaf=True):
                pages["last"] = pbn
                return whole(pbn, leaf)
            v.page, look = page, v.lookup
            v.lookup = lambda i: look(i) and (pages["last"], 1)
        if self.how == "raw-fragments":
            v.fragment = lambda pbn, slot: v.dev.read(pbn * 4096, 4096)
        if self.how in ("torn-sectors", "journal-no-wrap") and 2 in v.partitions:
            v.dev = Journal(v.dev, *v.partitions[2], sb, self.how)
        return v

    def vdo(self, vg, s, size):
        pool = vg.lvs[s.val("vdo_pool")].segments[0]
        if self.how == "no-vdo-offset":
            next(c for c in s.children if c.key == "vdo_offset").value = 0
        if self.how == "vdo-head":
            for c in pool.children:
                if c.key == "header_size":
                    c.value = 1024
        if self.how == "vdo-size-sb":
            size = self.vdo_volume(vg, s.val("vdo_pool")).sb["logical_blocks"] * 4096
        if self.how == "vdo-size-pool":
            size = pool.val("virtual_extents", pool.val("extent_count")) * vg.extent
        return super().vdo(vg, s, size)


def replay(x, how):
    """The blocks that a reader with a mistake about the order or the wholeness of the sections takes from an integrity journal."""
    out, js = {}, x.journal()
    order = sorted(range(len(js)), key=lambda i: js[i]["seq"] if js[i]["seq"] is not None else -1) if how == "replay-by-number" else range(len(js))
    for i in order:
        r = js[i]["raw"]
        for sector, n, at in js[i]["entries"]:
            out[sector] = b"".join(r[(8 + n * x.spb + k) * 512:][:504] + r[at + 8 + 8 * k:at + 16 + 8 * k] for k in range(x.spb))
    return out


class Journal(ld.Dev):
    """A VDO volume whose recovery journal looks as a careless reader takes it."""
    def __init__(self, dev, start, count, sb, how):
        self.dev, self.size, self.blocks = dev, dev.size, {}
        got = {i: dev.read((start + i) * 4096, 4096) for i in range(count)}
        head = {i: struct.unpack_from("<QQQQBHQQBB", b, 0) for i, b in got.items() if any(b[:53])}
        head_ok = [h[2] for i, h in head.items() if h[3] == sb["nonce"] and h[2] % count == i and h[2] < 1 << 40]
        last = max(head_ok, default=0)
        tail = last % count
        for i, b in got.items():
            if how == "journal-no-wrap" and i <= tail and last >= count and any(q % count > tail and q > last - count for q in head_ok):
                self.blocks[start + i] = bytes(4096)
            elif how == "torn-sectors" and i in head:
                b = bytearray(b)
                for j in range(1, 8):
                    if any(b[j * 512:j * 512 + 512]):
                        b[j * 512:j * 512 + 2] = bytes(head[i][8:10])
                self.blocks[start + i] = bytes(b)

    def read(self, off, n):
        if n == 4096 and not off % 4096 and off // 4096 in self.blocks:
            return self.blocks[off // 4096]
        return self.dev.read(off, n)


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
    except (ld.Unsupported, ld.Bad, struct.error, IndexError, KeyError, TypeError, ZeroDivisionError) as e:
        return f"the wrong reader stops: {type(e).__name__} {e}"
    want = ((line or {}).get("content") or {}).get("sha256")
    if got and want:
        return got != want
    try:
        if bad.size != right.size:
            return True
        ends = [(r["offset"], min(r["length"], 1 << 24)) for r in ((line or {}).get("content") or {}).get("ranges") or []] or [(0, min(right.size, WHOLE))]
        return any(bad.read(at + k, min(65536, n - k)) != right.read(at + k, min(65536, n - k)) for at, n in ends for k in range(0, n, 65536))
    except (ld.Unsupported, ld.Bad, struct.error, IndexError, KeyError, TypeError, ZeroDivisionError) as e:
        return f"no right content here: {type(e).__name__} {e}"


def lvs_of(case, stack, facts, design):
    """The (group, LV) a case is about: the shown ones named after it, else those the case's steps name, else those its rule
    holds on, else (a form of the whole set) all."""
    names = "|".join(map(re.escape, tn.disk_names(case)))
    lvs = [(g, n) for g, vg in stack.vgs.items() for n, lv in vg.lvs.items()]
    seen = [(g, n) for g, n in lvs if "VISIBLE" in (stack.vgs[g].lvs[n].node.val("status") or [])
            or any(role == "cow_store" for _, _, role in stack.vgs[g].parents.get(n, []))]      # a snapshot is hidden in the text and shown
    own = [x for x in seen if re.match(rf"(?:{names})(?![0-9])", x[1])] or [x for x in seen if re.match(rf"(?:{names})(?![0-9])", x[0])]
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


def judge_break(bad, right, view, lenient=None):
    """(LVs of which the wrong reader returns what the driver does not, why the right reader is not the driver's) of a rule's claim."""
    good, wrong = {p: summary(d) for p, d in shown(right).items()}, {p: summary(d) for p, d in shown(bad).items()}
    off = [] if view is None else [f"{p}: the right reader: {good.get(p) or 'nothing'}, the driver: {driver(view.get(p)) or 'nothing'}"
                                   for p in sorted(set(good) | set(wrong)) if good.get(p) != driver(view.get(p))]
    return [p for p, w in wrong.items() if w is not None and w != good.get(p) and (w[0] is None or w[0] != (lenient or {}).get(p))], off


def judge(disks, claims, design, facts=None, view=None, lenient=None):
    """[(case, reader, result)] of claims [(case, reader)]: result `proven: /VG/LV...`, `not proven`, or `cannot tell: why`. lenient: {case: {/VG/LV: the sha256 of
    its lenient answer}}: a reader that gives it is right."""
    opened = [ld.Disk(str(d)) for d in disks]
    try:
        right = lc.Checked(opened)
        stacks, out = {}, []
        for case, how in claims:
            word = how
            how = f"{how}:{tn.old_rule(case)}" if how in RULED else how
            if how not in stacks:
                stacks[how] = More(opened, how)
            bad, hits, unsure = stacks[how], [], []
            if tn.old_rule(case):      # a rule's break
                hits, off = judge_break(bad, right, view, (lenient or {}).get(case))
                out.append((case, word, f"not proven: {'; '.join(off)}" if off else f"proven: {' '.join(hits)}" if hits else "not proven"))
                continue
            targets = lvs_of(case, right, facts, design)
            if how in ("slot-1", "ring-start"):
                hits = [f"/{g}" for g in sorted(set(right.vgs) | set(bad.vgs)) if g not in right.vgs or g not in bad.vgs or bad.vgs[g].source["raw"].rstrip(b"\0") != right.vgs[g].source["raw"].rstrip(b"\0")]
            elif how in TEXT:
                names = "|".join(map(re.escape, tn.disk_names(case)))
                groups = [g for g in right.vgs if re.match(rf"(?:{names})(?![0-9])", g)] or sorted({g for g, _ in targets}) or list(right.vgs)
                hits = [f"/{g}" for g in groups if (not unwrapped(right, g) if how == "no-wrap" else bad.vgs[g].source["raw"] != right.vgs[g].source["raw"])]
            else:
                for g, n in targets:
                    try:
                        a = bad.dev(bad.vgs[g], n)
                    except FAILS as e:
                        unsure.append(f"/{g}/{n}: {type(e).__name__} {e}")
                        continue
                    try:
                        b = right.dev(right.vgs[g], n)
                    except (ld.Unsupported, ld.Bad, struct.error, IndexError, KeyError, TypeError, ZeroDivisionError) as e:
                        b = f"no right content here: {type(e).__name__} {e}"
                    if view is None and any(x.startswith(f"{n}_rimage_0_imeta") for x in right.vgs[g].lvs):
                        unsure.append(f"/{g}/{n}: lvmdisk.py checks no integrity tag, so the driver may read another leg")
                        continue
                    line = (view or {}).get(f"/{g}/{n}")
                    if line and not line.get("content") and (isinstance(b, (str, ld.Broken)) or b.size <= WHOLE and None in reads(b).values()):
                        d = driver(line) != (got := summary(a)) and got is not None      # an error is right: a reader that shows data there is wrong
                    elif how in ("journal-ignored", "replay-always") and (line or {}).get("content") and (isinstance(b, str) or summary(b) is None):
                        d = driver(line) != (got := summary(a)) and got is not None      # lvmdisk.py replays in two states only: the driver's answer is the right one
                    else:
                        d = differs(a, b, line)
                    good = ((lenient or {}).get(case) or {}).get(f"/{g}/{n}")
                    if d is True and good and a.size <= WHOLE and summary(a) == (good, None):
                        continue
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


def stored(slug, work, every=False, claims=None):
    """(claims judged, problems) of the stored images against their view, unpacked under `work`."""
    design = json.loads((REPO / "catalog" / "lvm" / "designs" / f"{slug}.json").read_text(encoding="utf-8"))
    claims = claims or claims_of(design)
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
    entries = json.loads((REPO / "images" / "lvm" / f"{slug}.manifest.json").read_text(encoding="utf-8")).get("expect", {}).get("cases") or []
    lenient = {e["id"]: {x["path"]: (x.get("value") or {}).get("sha256") for x in e["lenient"] if x.get("field") == "content"} for e in entries if e.get("lenient")}
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        disks = []
        for n in range(1 + len(design["configuration"].get("devices") or [])):
            disks.append(work / f"{n}.dd")
            fl.unpack_image(fl.image_dir("lvm") / f"{slug}-img{n}.vhdx", disks[-1])
        facts = tl.file_facts(tl.plugin("lvm"), disks[0], [(d, "pv") for d in disks[1:]])
        return judge(disks, claims, design, facts, view, lenient)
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
