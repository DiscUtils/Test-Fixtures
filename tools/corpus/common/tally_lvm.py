#!/usr/bin/env python3
"""The LVM2 part of tally.py: the facts of a set of PV images, read from the raw disks by lvmdisk.py (no lvm2 tool, no
device-mapper), so nothing here comes from what a build meant to write.

facts(disk, others) returns {"volume": {...}, "objects": [{"path": ..., name: value, ...}], "errors": [...]}. A path is a view path
(corpus-lvm's phase2.py): /<vg>/<lv>, /<vg>, /@pv<N>; a second object of the same thing has `#<n>` behind it (no lvm2 name holds a `#`):
/<vg>/<lv>#2 is the LV's second segment, /<vg>#pv1 a PV section with no disk, /@pv0#2 the section of a second group that lists the PV
(view_path takes it off). An LV has one object per segment, each with all the LV's own facts and the facts of the metadata that
describes it: the dm-raid superblock of a raid LV, the thin metadata of a pool, the cache superblock of a
cached LV. A metadata LV has its own copy of the facts of what it holds (each rmeta its superblock). VOCABULARY lists the names;
catalog/lvm/facts.md is generated from it (tally.py facts-md). Python 3.9+, standard library. Not run by itself.
"""
import hashlib
import re
import struct
from pathlib import Path

import casebook
import lvmdisk as ld

SIBLING_FACTS = True
TALLY_ROLES = ("image",)
VOLUME_PREFIXES = ("lvm:set.",)
SAMPLE = 1 << 16
HASH_LIMIT = 1 << 30       # an LV up to this size gets `lvm:lv.sha256`, its content worked out from the disks

VOCABULARY = [
    ("lvm:object", "object", "computed", "what the object is: pv, vg, lv, or missing_pv (a PV section with no disk, on the group's path)"),
    ("lvm:set.disks", "volume", "computed", "how many disks the fixture has"),
    ("lvm:set.pvs", "volume", "computed", "disks with a valid label"),
    ("lvm:set.vgs", "volume", "computed", "volume groups with a readable committed text"),
    ("lvm:set.duplicate_pv", "volume", "computed", "two disks carry the same PV UUID"),
    ("lvm:set.vg_id_twice", "volume", "computed", "two groups have one id"),
    ("lvm:set.lv_id_twice", "volume", "computed", "volumes of two groups have one id"),
    ("lvm:set.lv_id_other_vg", "volume", "computed", "volumes of two groups with different ids have one id"),
    ("lvm:set.mda_counts", "volume", "computed", "the different numbers of metadata areas per PV, joined by `-` (0-1-2)"),
    ("lvm:set.seg.", "volume", "computed", "what the segments of the fixture hold, for a case that needs several forms side by side: "
     "set.seg.<type> (there is a segment of the type), set.seg.<type>.<key> (one has the key), set.seg.<type>.<key>.<value>, and "
     "set.seg.<type>.<key>.none (one is without it), for the keys of SET_SEG"),
    ("lvm:set.has.", "volume", "computed", "what the objects of the fixture hold, as set.seg.: set.has.<fact> (one has it, a number above 0) and "
     "set.has.<fact>.<value>, for the facts of SET_HAS"),
    # label and PV header
    ("lvm:label.", "object", "read", "the label the reader takes: sector, sector_xl, offset_xl, type; count (sectors with a valid label), "
     "bad_before (LABELONE sectors skipped before it: a wrong checksum or sector_xl), tail_zero (the sector is zero after the lists), "
     "mda_in_window (a metadata area starts inside the four scanned sectors)"),
    ("lvm:pvh.", "object", "read", "the PV header: uuid, device_size, da_count, da_offset (sectors), da_size, mda_count, list_end_size (the larger "
     "size in the terminators of the data and the metadata list), ext_version, ext_flags, ext_used, ext_unknown_flags, ba_count, ba_offset, ba_size, ba_open (the "
     "bootloader list has no terminator); computed: disk_size, size_is (the header's size against the disk: equal, smaller, larger, "
     "zero), size_unaligned (not whole sectors), not_in_text (the group text on the PV does not list it), left (that text lists it, the "
     "newest of the group does not), text_vg (of either: the group of that text), da_past_end, mda_in_data (a metadata area lies in the extents)"),
    ("lvm:sig.", "object", "read", "a foreign signature on the disk beside or instead of the label: md, ddf, imsm, luks, swap, mbr, gpt; mbr_empty (55 aa and no used entry), mbr_bad_flag (an entry's boot flag is neither 0 nor 0x80), pmbr (the used entries are all of type 0xEE)"),
    # metadata areas
    ("lvm:mda1.", "object", "read", "the first metadata area of the PV (the second is lvm:mda2.): offset, size, start, version, checksum_ok, "
     "magic_ok, slots (raw_locns before the terminator), tail_zero; slot0_offset, slot0_size, slot0_flags, slot0_ignored, slot1_*; "
     "computed: start_ok (start and size equal the PV header's entry), empty (slot 0 names no text), wrapped (bytes of the slot 0 text "
     "after the wrap), ends_at_end, text_crc_ok, text_nul, seqno, vg (of the slot 0 text), slot1_seqno, slot1_same_offset, aligned (the "
     "text starts on a 512-byte boundary), aligned_4096, old_texts (older copies of a text in the ring), old_wrapped, junk (an unused "
     "area that is not zero)"),
    ("lvm:mda2.", "object", "read", "the second metadata area, as lvm:mda1."),
    # the text
    ("lvm:text.", "object", "computed", "the group's text: size, header_last (the contents, version, ... keys stand after the VG section), "
     "header_first, comments, tabs, crlf, single_quoted, bare, octal, hex, negative, plus (an integer with a leading +), trailing_comma (a comma before the closing bracket of an array), array_comment (a # comment inside an array), no_space (= with no space on either side), missing_comma (two array values with no comma between), backslash (a backslash in a quoted string), scalar_list (status or flags written as one string), uuid_dashes (an id whose dashes are not 6-4-4-4-4-4-6), format_caps (format with capitals), discards_caps (discards with capitals), segment_type_unknown (a segment type outside the known list), vdo_bool_other (a VDO boolean key other than 0 or 1), raids_no_rmeta (a raids entry with no _rmeta_ before it), no_description (the root has no description key), float, duplicates (a key twice in one section), "
     "max_depth, quoted_keys, nul_end, unknown_keys, unknown_sections; and the root keys as text.root_<key>"),
    ("lvm:vg.status.", "object", "read", "a word of the VG section's status list"),
    ("lvm:vg.flag.", "object", "read", "a word of the VG section's flags list"),
    ("lvm:vg.", "object", "read", "a key of the VG section: a number or a text; a list as its length (tags); computed: name, name_len, "
     "name_chars (the characters of the name that are no letter or digit), extent_pow2, pvs, lvs (sections), no_lvs, no_lv_section, "
     "no_flags (no flags list), historical (removed LVs kept), historical_origin, historical_dead_origin (an origin written with `-`), "
     "historical_descendants, historical_untimed (a time absent or 0), mdas, mdas_ignored, mdas_empty, copies_agree, seqno_differs, same_seqno_differs (two copies of one seqno "
     "with different text), precommitted (a slot 1 text one seqno ahead), pvs_with_mda, pvs_exported (PV sections with that status), missing_pvs, order (pv sections named pv0.. in "
     "order), max_pv_exceeded, max_lv_exceeded (visible LVs), sections_over_max_lv (LV sections)"),
    ("lvm:pv.status.", "object", "read", "a word of the PV section's status list"),
    ("lvm:pv.flag.", "object", "read", "a word of the PV section's flags list"),
    ("lvm:pv.", "object", "read", "a key of the PV's section in the group's text; a list as its length; computed: name (the section's), vg, "
     "past_end (the extents end after dev_size), dev_size_is (dev_size against the disk), pe_start_is (pe_start against the PV header's "
     "data area), ba_is (the bootloader area against the header's), free_extents, free_runs, last_extent_used, no_flags"),
    # LVs
    ("lvm:lv.status.", "object", "read", "a word of the LV's status list"),
    ("lvm:lv.flag.", "object", "read", "a word of the LV's flags list"),
    ("lvm:lv.under.", "object", "computed", "a segment type of an LV the LV is part of, at any depth"),
    ("lvm:lv.used_as.", "object", "computed", "the LV is part of another: area, rmeta, or the key that names it (metadata, pool, data, "
     "mirror_log, cow_store, origin, external_origin, ...)"),
    ("lvm:lv.", "object", "read", "a key of the LV's section; a list as its length (tags); computed: name, tail (the reserved end of a sub-LV's name, numbers as N: _rimage_N_extracted), name_len (LV and VG name), size "
     "(bytes), segments, extents, hidden (no VISIBLE), user_type (segment type of the LV it is part of), user_segments, pvs (the "
     "different PVs under its segments), no_flags, tag_chars, sha256 (the content, worked out from the disks, up to 1 GiB), "
     "samples (above 1 GiB: [offset, SHA-256] of 64 KiB at nine places), sha256_none (why there is neither), sha256_unmerged (of an origin that a thin snapshot waits to merge into: its own content; sha256 is then the snapshot's, as activation gives it), pseudo (the section of an old snapshot segment), text_order (segment sections in extent order)"),
    ("lvm:seg.suffix.", "object", "read", "a +FLAG at the end of the segment's type"),
    ("lvm:seg.area_type.", "object", "computed", "the segment type of an LV that is an area of the segment"),
    ("lvm:seg.part.", "object", "computed", "the segment type of an LV the segment names by a key: lvm:seg.part.<key>.<type>"),
    ("lvm:seg.", "object", "read", "a key of the segment; a list as its length, a key of a section inside as <section>.<key>; computed: type "
     "(without suffixes), known (an lvm2 segment type), pool_use (a cache pool: alone, attached), threads and sizes (a VDO pool's keys: default or other), virtual_is (a VDO volume against its pool's virtual_extents), watermark_past_default (one watermark alone crosses the kernel's default of the other), chunk_odd (chunk_size is no power of two), index, areas, area_kind (pv, lv, mixed), area_pvs (different PVs), same_pv (two "
     "areas on one PV), first_pe, area_pes_differ, reversed (the areas' PV sections in falling order), prev (how it follows the segment "
     "before: contiguous, gap, other_pv, lower), prev_type, unknown_keys, ends_pv (an area ends on its PV's last extent), missing (an "
     "area on a missing PV), size, past_2_32 (an area starts at sector 2^32 of its PV or later)"),
    # targets
    ("lvm:rsb.", "object", "read", "the dm-raid superblock (of a raid LV: of its first rmeta): its fields by name, uint64 maxima as `max`; flags: "
     "reshape_active, reshape_backwards; computed: present, tail_zero, zero (the rmeta starts with zeros)"),
    ("lvm:raid.", "object", "computed", "over all superblocks of a raid LV: superblocks, events_min, events_max, events_differ, recovering (a slot "
     "with a disk_recovery_offset), positions_ok, failed (bits set in failed_devices), bitmaps, bitmap_missing (some have none), bitmap_events_lag, level (md), unordered (the images are not listed by "
     "their numbers), images_differ (raid1), parity_differs (a P parity is not the XOR of its data), level_taken_over (superblocks of a raid1 under a raid5 segment)"),
    ("lvm:rbm.", "object", "read", "the write-intent bitmap superblock: its fields; computed: present, bits, set (dirty bits), state_stale, "
     "state_first_use, state_clean, state_unknown, pad_zero, more_pages (the bits pass the first 4 KiB), events_is (against the raid "
     "superblock's: equal, behind, ahead)"),
    ("lvm:tsb.", "object", "read", "the thin pool superblock: its fields; computed: formatted, zero, csum_ok (a wrong one: no other "
     "field is given, nor what the superblock leads to), old_roots (without the magic: the device trees left in the blocks), needs_check, unknown_flags, "
     "uuid_zero, tail_zero, trans_is (against the segment's transaction_id: equal, ahead, behind), dev_blocks (the metadata LV in 4 KiB "
     "blocks), nr_is (metadata_nr_blocks against it)"),
    ("lvm:tbt.", "object", "computed", "the pool's btrees: devices, max_dev, min_dev, gaps (device ids are not consecutive), top_depth, map_depth "
     "(the deepest), nodes, internal, full (nodes with max_entries), min_nonroot (fewest entries of a node that is no root), csum_bad, "
     "padding (the largest header padding), shared_roots (devices with the same tree), shared_nodes, shared_blocks (data blocks two "
     "devices map), max_time, details_ahead (a device's transaction_id above the superblock's)"),
    ("lvm:tdev.", "object", "read", "a thin LV's device: mapped_blocks, transaction_id, creation_time, snapshotted_time; computed: runs (of "
     "mapped blocks), hole_start, hole_middle, hole_end, full (every block mapped), size_cut (the LV ends inside a pool chunk), depth, shared (blocks another device maps too), "
     "snapshotted (snapshotted_time above creation_time), seg_trans_is (the segment's transaction_id against the pool's), ext_shorter "
     "(the external origin is smaller than the LV), ext_cut (it ends inside a pool chunk)"),
    ("lvm:dsm.", "object", "read", "the thin data space map: nr_blocks, nr_allocated, bitmap_root, ref_count_root; computed: bitmaps, index_short (fewer than nr_blocks needs), ones, twos, "
     "threes (bitmap entries), overflow (entries of the count btree), partial_last, tail_used, not_used, full_bitmaps, full, "
     "root_tail_zero, root_tail_word (le32 at byte 32 of the root), nr_free_cut"),
    ("lvm:msm.", "object", "read", "the metadata space map of a thin pool or a cache, as lvm:dsm., with index_used, index_padding, index_junk"),
    ("lvm:csb.", "object", "read", "the dm-cache superblock: its fields; policy_version as a.b.c; computed: formatted, zero, csum_ok, "
     "clean_shutdown, needs_check, unknown_flags, name_full (no NUL in the policy name), last_block_cut (the cached LV ends inside a cache block), stats (a hit or miss counter is not zero), "
     "uuid_zero"),
    ("lvm:cmap.", "object", "computed", "the cache mapping: blocks, valid, dirty, dirty_live (dirty and mapped), flags_seen, blocks_of_array, "
     "last_entries, hints_zero (a hint array of zeroes only), array (partial or full: the last block), fill (empty, some, half, all), depth, dirty_words, csum_bad, origin_zero (origin block 0 is mapped), hints, dirty_dev (the dirty blocks differ from "
     "the origin's copy)"),
    ("lvm:wc.", "object", "read", "the dm-writecache superblock: magic, version, block_size, n_blocks, seq_count; computed: formatted, zero, "
     "reserved_zero, free, committed, uncommitted, twice (sectors with a second committed entry), blocks_fit (the most the LV holds), layout_ok"),
    ("lvm:isb.", "object", "read", "the dm-integrity superblock: its fields; flags as flag_<name>; computed: formatted, zero, tail_zero, salt_zero, "
     "flags_unknown, size_is (provided_data_sectors against the origin), recalc_is (recalc_sector: zero, middle, end), interleave_sectors"),
    ("lvm:ij.", "object", "computed", "the integrity journal: sections, used, progress, sequences (different commit sequences), torn, entry_size, "
     "high_sector, dev_mode"),
    ("lvm:mlog.", "object", "read", "the mirror log: magic_ok, magic_zero, version, nr_regions; computed: regions (what the segment needs), "
     "nr_is (equal, fewer, more, unset), set, clear (region bits), log_extents"),
    ("lvm:mirror.", "object", "computed", "the images of a mirror: images_equal, differs_in_clear (they differ only in regions whose bit is clear)"),
    ("lvm:snap.", "object", "read", "the snapshot store on the LV: magic_ok, valid, version, chunk_size; computed: section_untimed (its snapshotN section has no creation_time), seg_extents_is (the segment against the origin), zero (no header), exceptions, "
     "areas, last_area_full, monotonic, run (consecutive in both), holes_in_new, max_new, seg_chunk_is (against the segment), "
     "store_chunks, origin_cut (the origin ends inside a chunk), origin, siblings (snapshots of its origin)"),
    ("lvm:geo.", "object", "read", "the VDO geometry block: its fields; computed: formatted, zero, crc_ok, old_v2 (version 2.0 of vdo 6.1, without a magic), old_release (the release number in the super block behind it)"),
    ("lvm:vsb.", "object", "read", "the VDO super block: its fields; computed: crc_ok, slabs, state_name, physical_is (physical_blocks against the data LV)"),
    ("lvm:vmap.", "object", "computed", "the VDO block map: roots, interior, leaves, entries, uncompressed, compressed, zero_block, shared (two "
     "logical blocks on one physical), max_refs, max_slot, fragments_one (a compressed block with one fragment), high_pbn, unused_bytes"),
    ("lvm:vslab.", "object", "computed", "the VDO slabs: count, ref_single, ref_shared, ref_max254, ref_provisional, journal_blocks, "
     "journal_plain, journal_increments (with block map increments), journal_wrapped, dirty, clean_entries, summary_loaded"),
    ("lvm:vjrn.", "object", "computed", "the VDO recovery journal: blocks (valid ones), max_sequence, wrapped, type_old, full_blocks, "
     "empty_blocks, live (blocks at or after journal_start), hole (one of zeros below the highest), partial_sector, recovery_counts, map_entries"),
    ("lvm:uds.", "object", "read", "the UDS index region: layout_magic, layout_version, config_version, saves, unsaved (save slots never saved), open_chapter (of the newest save: "
     "records, or zero), advice (where its first record points: state-0, pbn-0, no-data, data), page_big_endian (the header of the first "
     "index page of the first chapter)"),
]

# the keys and facts whose values the volume's `lvm:set.seg.` and `lvm:set.has.` facts collect
SET_SEG = ("use_compression", "use_deduplication", "use_metadata_hints", "use_sparse_index", "use_kernel_format", "threads", "sizes", "cache_mode",
           "metadata_format", "metadata_len", "pool_use", "mode", "block_size", "stripe_size", "chunk_size", "chunk_odd", "zero_new_blocks",
           "writecache_block_size", "device_id", "fua", "nofua", "cleaner", "max_age", "raids", "raid0_lvs", "stripe_count", "device_count",
           "part.origin.raid1", "part.origin.stripes", "policy", "vdo_offset")
SET_HAS = ("vg.status.EXPORTED", "pv.status.EXPORTED", "seg.cache_mode", "cmap.blocks", "cmap.array", "cmap.fill", "csb.hints", "csb.data_block_size", "csb.cache_blocks", "geo.sparse", "vsb.slabs_are",
           "wc.block_size", "tsb.data_block_size", "tsb.metadata_nr_blocks", "tdev.times_equal", "tdev.snapshotted", "tdev.trans_is",
           "tdev.seg_trans_is", "tbt.empty_root", "tbt.full", "dsm.fill", "dsm.none_free_middle", "dsm.full_bitmaps", "dsm.counts",
           "rsb.level", "mlog.regions", "lv.flag.CACHE_VOL", "lv.flag.ACTIVATION_SKIP", "lv.flag.NOAUTOACTIVATE", "lv.flag.ERROR_WHEN_FULL",
           "seg.suffix.METADATA_FORMAT", "seg.suffix.CROP_METADATA", "vg.allocation_policy", "lv.allocation_policy", "vjrn.full_blocks",
           "vjrn.empty_blocks", "vjrn.one_entry", "vjrn.partial", "vslab.dirty", "vslab.clean")
VDO_THREADS = {"ack_threads": 1, "bio_threads": 4, "bio_rotation": 64, "cpu_threads": 2, "hash_zone_threads": 1, "logical_threads": 1,
               "physical_threads": 1}   # lvm2 lib/config/defaults.h DEFAULT_VDO_*
VDO_SIZES = {"block_map_cache_size_mb": 128, "block_map_era_length": 16380, "index_memory_size_mb": 256, "minimum_io_size": 4096,
             "slab_size_mb": 2048, "max_discard": 1}

SEG_TYPES = {"striped", "linear", "zero", "error", "free", "snapshot", "mirror", "thin", "thin-pool", "cache", "cache-pool", "writecache",
             "integrity", "vdo", "vdo-pool"} | set(ld.RAID_TYPES)
KNOWN = {
    "root": {"contents", "version", "description", "creation_host", "creation_time", "creation_host_system_id"},
    "vg": {"id", "seqno", "format", "status", "flags", "system_id", "lock_type", "lock_args", "extent_size", "max_lv", "max_pv",
           "allocation_policy", "profile", "metadata_copies", "tags", "physical_volumes", "logical_volumes", "historical_logical_volumes", "pr"},
}
ISB_FLAGS = ("journal_mac", "recalculating", "dirty_bitmap", "fixed_padding", "fixed_hmac", "inline", "discard_keyed")
VDO_STATES = ("dirty", "new", "clean", "read_only", "force_rebuild", "recovering", "replaying", "rebuild_for_upgrade")


def cmp(a, b, less="smaller", more="larger"):
    return "equal" if a == b else less if a < b else more


def put(o, prefix, d, skip=()):
    for k, v in d.items():
        if k in skip or v is None or isinstance(v, (dict, bytes)):
            continue
        if v is False:
            continue
        o[prefix + k] = "max" if v == ld.MAX64 and not isinstance(v, bool) else len(v) if isinstance(v, (list, set, tuple)) else v


def name_of(raw):
    return raw.split(b"\0")[0].decode("latin-1")


def words(o, prefix, node, key, what):
    n = node.get(key)
    if n is None:
        if key == "flags":
            o[prefix + "no_flags"] = True
        return
    for w in n.value if isinstance(n.value, list) else [n.value]:
        if isinstance(w, str) and re.fullmatch(r"[A-Za-z0-9_+-]+", w):
            o[f"{prefix}{what}.{w}"] = True


def keys(o, prefix, node, skip=()):
    for c in node.children or []:
        if c.key in skip or not re.fullmatch(r"[A-Za-z0-9_.-]+", c.key) or prefix + c.key in o:
            continue
        if c.children is None:
            o[prefix + c.key] = len(c.value) if isinstance(c.value, list) else c.value


# ---- physical volumes ------------------------------------------------------------------------------------------------------------

def signatures(o, d):
    head = d.read(0, 4096 + 64)
    size = d.size
    md = struct.pack("<I", 0xA92B4EFC)
    ends = [0, 4096, ((size // 512 & ~127) - 128) * 512, (size // 512 - 16 & ~7) * 512]
    if any(d.read(at, 4) == md for at in ends if at >= 0):
        o["lvm:sig.md"] = True
    if any(d.read(size - k, 4) in (b"\xde\x11\xde\x11", b"\x11\xde\x11\xde") for k in (512, 131072 + 512) if size > k):
        o["lvm:sig.ddf"] = True
    if any(d.read(size - k, 24) == b"Intel Raid ISM Cfg Sig. " for k in (1024, 8192) if size > k):
        o["lvm:sig.imsm"] = True
    if head[:6] == b"LUKS\xba\xbe":
        o["lvm:sig.luks"] = True
    if any(d.read(p - 10, 10) in (b"SWAP-SPACE", b"SWAPSPACE2") or d.read(p - 10, 9) in (b"S1SUSPEND", b"S2SUSPEND", b"ULSUSPEND")
           for p in (4096, 8192, 16384, 65536)):
        o["lvm:sig.swap"] = True
    if head[510:512] == b"\x55\xaa" and any(struct.unpack_from("<I", head, 0x1BE + 16 * i + 12)[0] for i in range(4)):
        o["lvm:sig.mbr"] = True
    elif head[510:512] == b"\x55\xaa":
        o["lvm:sig.mbr_empty"] = True
    if head[510:512] == b"\x55\xaa":
        if any(head[0x1BE + 16 * i] not in (0, 0x80) for i in range(4)):
            o["lvm:sig.mbr_bad_flag"] = True
        used = [head[0x1BE + 16 * i + 4] for i in range(4) if struct.unpack_from("<I", head, 0x1BE + 16 * i + 12)[0]]
        if used and all(t == 0xEE for t in used):
            o["lvm:sig.pmbr"] = True
    if head[512:520] == b"EFI PART":
        o["lvm:sig.gpt"] = True


def membership(p, stack):
    """How the PV stands to the group its own committed text names."""
    own = next((e["vg"] for e in stack.texts if e["pv"] is p and e["slot"] == 0 and e["crc_ok"] and e["vg"] is not None), None)
    if own is None:
        return {}

    def lists(node):
        pvs = next((c for c in node.children or () if c.key == "physical_volumes"), None)
        return any(c.val("id") == p.uuid for c in (pvs.children if pvs is not None else ()) if c.children is not None)
    now = stack.vgs.get(own.key)
    out = {"not_in_text": not lists(own), "left": lists(own) and now is not None and not lists(now.node)}
    return {**out, "text_vg": own.key} if True in out.values() else out


def pv_facts(p, stack):
    o = {"path": f"/@pv{p.number}", "lvm:object": "pv"}
    signatures(o, p.disk)
    good = [x for x in p.labels if x["crc_ok"] and x["sector_xl"] == x["at"]]
    o["lvm:label.count"] = len(good)
    o["lvm:label.wrong_sector_xl"] = sum(1 for x in p.labels if x["sector_xl"] != x["at"])
    o["lvm:label.bad_crc"] = sum(1 for x in p.labels if not x["crc_ok"])
    if not p.label:
        return o
    b = p.label
    o.update({"lvm:label.sector": b["at"], "lvm:label.sector_xl": b["sector_xl"], "lvm:label.offset_xl": b["offset_xl"],
              "lvm:label.type": b["type"], "lvm:label.bad_before": len([x for x in p.labels if x["at"] < b["at"]])})
    if not hasattr(p, "uuid"):
        return o
    if p.tail_zero:
        o["lvm:label.tail_zero"] = True
    if any(at < 2048 for at, _ in p.mda_locns):
        o["lvm:label.mda_in_window"] = True
    size, disk = p.device_size, p.disk.size
    f = {"uuid": p.uuid, "device_size": size, "disk_size": disk, "size_is": "zero" if size == 0 else cmp(size, disk),
         "size_unaligned": bool(size % 512), **membership(p, stack), "da_count": len(p.data_areas), "mda_count": len(p.mda_locns),
         "list_end_size": max(getattr(p, "mda_locns_end_size", 0), getattr(p, "data_areas_end_size", 0)), "ext_version": p.ext_version, "ext_flags": p.ext_flags,
         "ext_used": bool(p.ext_flags & 1), "ext_unknown_flags": p.ext_flags & ~1, "ba_count": len(p.bootloader),
         "ba_open": getattr(p, "bootloader_open", False)}
    if p.data_areas:
        f.update({"da_offset": p.data_areas[0][0] // 512, "da_size": p.data_areas[0][1], "da_past_end": p.data_areas[0][0] >= disk,
                  "da_off_1m": p.data_areas[0][0] % (1 << 20) != 0})
        f["mda_in_data"] = any(at > p.data_areas[0][0] and (at + n) < disk - (1 << 22) for at, n in p.mda_locns)
    if p.bootloader:
        f.update({"ba_offset": p.bootloader[0][0], "ba_size": p.bootloader[0][1]})
    put(o, "lvm:pvh.", f)
    for i, m in enumerate(p.mdas[:2]):
        mda_facts(o, f"lvm:mda{i + 1}.", p, i, m, stack)
    return o


def mda_facts(o, pre, p, i, m, stack):
    s0, s1 = m.slots[0], m.slots[1]
    f = {"offset": m.offset, "size": m.locn_size, "start": m.start, "version": m.version, "checksum_ok": m.checksum_ok, "magic_ok": m.magic_ok,
         "slots": m.count, "tail_zero": m.tail_zero, "start_ok": m.start == m.offset and m.size == m.locn_size, "header_size": m.size,
         "slot0_offset": s0["offset"], "slot0_size": s0["size"], "slot0_flags": s0["flags"], "slot0_ignored": ld.ignored(s0["flags"]),
         "slot1_offset": s1["offset"], "slot1_size": s1["size"], "slot1_flags": s1["flags"], "empty": s0["offset"] == 0,
         "wrapped": m.wrapped(0), "ends_at_end": bool(s0["offset"]) and s0["offset"] + s0["size"] == m.size,
         "aligned": bool(s0["offset"]) and s0["offset"] % 512 == 0, "aligned_4096": bool(s0["offset"]) and s0["offset"] % 4096 == 0,
         "starts_last": bool(s0["offset"]) and s0["offset"] == m.size - 1, "text_fills": bool(s0["offset"]) and s0["size"] == m.size - 512,
         "max_text": bool(s0["offset"]) and 0 <= (m.size - 512) // 2 - 512 - s0["size"] < 512,
         "slot1_same_offset": bool(s1["offset"]) and s1["offset"] == s0["offset"]}
    for e in stack.texts:
        if e["pv"] is p and e["mda"] == i:
            seq = e["vg"].val("seqno") if e["vg"] is not None and e["crc_ok"] else None
            if e["slot"] == 0:
                f.update({"text_crc_ok": e["crc_ok"], "text_nul": e["raw"][-1:] == b"\0", "seqno": seq, "vg": e["vg"].key if e["vg"] is not None else None})
            else:
                f.update({"slot1_seqno": seq, "slot1_crc_ok": e["crc_ok"]})
    f["slot1_ahead"] = f.get("slot1_seqno") is not None and f.get("seqno") is not None and f["slot1_seqno"] == f["seqno"] + 1
    if m.magic_ok and 512 < m.size <= 64 << 20:
        ring = m.disk.read(m.offset + 512, m.size - 512)
        live = m.text(0)
        found = [x.start() for x in re.finditer(rb"\n?[A-Za-z0-9_.+][A-Za-z0-9_.+-]* \{\nid = \"[^\"]{38}\"\nseqno = \d+", ring)]
        f["old_texts"] = max(0, len(found) - (1 if live else 0))
        # an older text left wrapped: the ring starts inside a text while the current one does not wrap
        f["old_wrapped"] = bool(not m.wrapped(0) and ring[:1] not in (b"\0", b"") and s0["offset"] != 512 and found
                                and found[0] > 0 and b"\n}\n" in ring[:found[0] + 1])
        places = [512 + x + (ring[x] == 10) for x in found]
        if live:   # the seqno of every text start in the ring against the committed one's
            seqs = [int(x[1]) for x in re.finditer(rb"\nid = \"[^\"]{38}\"\nseqno = (\d+)", ring)]
            f["unnamed_newer"] = bool(seqs) and max(seqs) > (f.get("seqno") or 0) and not s1["offset"]
            f["old_4096"] = len(places) > 1 and all(x % 4096 == 0 for x in places)
            ends = [x.end() for x in re.finditer(rb"\n\0", ring)]
            f["old_near_end"] = bool(ends) and len(ring) - max(ends) < 512
        f["junk"] = s0["offset"] == 0 and any(ring) and not found
    put(o, pre, f)


# ---- groups ------------------------------------------------------------------------------------------------------------------------

def vg_facts(stack, vg):
    o = {"path": f"/{vg.name}", "lvm:object": "vg"}
    node, text = vg.node, vg.text
    words(o, "lvm:vg.", node, "status", "status")
    words(o, "lvm:vg.", node, "flags", "flag")
    order = [c.key for c in text.root.children]
    at = order.index(vg.name)
    top = [c for c in text.root.children if c.children is None]
    depth = text.max_depth
    f = {"size": len(vg.source["raw"]), "header_last": "contents" in order[at:], "header_first": "contents" in order[:at],
         "duplicates": text.duplicates, "max_depth": depth, "nul_end": vg.source["raw"][-1:] == b"\0", **text.count}
    quoted, unknown, sections = 0, 0, 0
    stackn = [(text.root, "root")]
    while stackn:
        n, kind = stackn.pop()
        for c in n.children or []:
            quoted += c.quoted
            if kind in KNOWN and c.key not in KNOWN[kind] and not (kind == "root" and c.children is not None):
                unknown += c.children is None
                sections += c.children is not None
            if c.children is not None:
                stackn.append((c, "vg" if kind == "root" else c.key if kind != "x" else "x"))
    f.update({"quoted_keys": quoted, "unknown_keys": unknown, "unknown_sections": sections, "no_description": int(not any(c.key == "description" for c in top))})
    put(o, "lvm:text.", f)
    for c in top:
        if isinstance(c.value, (int, str)):
            o[f"lvm:text.root_{c.key}"] = c.value if c.value != "" else "(empty)"
            if c.key == "description" and isinstance(c.value, str):
                o["lvm:text.description_quotes"] = '"' in c.value
                o["lvm:text.description_non_ascii"] = any(ord(x) > 127 for x in c.value)
    pvs, lvs, hist = node.get("physical_volumes"), node.get("logical_volumes"), node.get("historical_logical_volumes")
    h = hist.sections() if hist else []
    names = [c.key for c in pvs.sections()] if pvs else []
    mine = [e for e in stack.texts if e["vg"] is not None and e["vg"].key == vg.name]
    now = [e for e in mine if e["slot"] == 0]
    next_up = [e for e in stack.texts if e["slot"] == 1 and e["vg"] is not None and e["vg"].val("id") == node.val("id")]      # a vgrename's has another name
    seqs = {e["vg"].val("seqno") for e in now}
    members = [stack.by_uuid.get(c.val("id")) for c in vg.pvs.values()]
    mdas = [m for p in members if p for m in p.mdas]
    live = [lv for lv in vg.lvs.values() if not lv.name.startswith("snapshot") or not lv.segments or ld.seg_type(lv.segments[0])[0] != "snapshot"]
    e = node.val("extent_size") or 0
    put(o, "lvm:vg.", {
        "name": vg.name, "name_len": len(vg.name), "name_chars": "".join(sorted(set(re.sub(r"[A-Za-z0-9]", "", vg.name)))) or None,
        "extent_pow2": bool(e) and e & (e - 1) == 0, "pvs": len(names), "lvs": len(live), "no_lvs": not live, "no_lv_section": lvs is None,
        "historical": len(h), "historical_origin": sum(1 for c in h if c.val("origin")),
        "historical_dead_origin": sum(1 for c in h if str(c.val("origin") or "").startswith("-")),
        "historical_live_origin": sum(1 for c in h if c.val("origin") and not str(c.val("origin")).startswith("-")),
        "historical_untimed": sum(1 for c in h if not c.val("creation_time") or not c.val("removal_time")),
        "historical_descendants": sum(1 for c in h if c.val("descendants")), "mdas": len(mdas),
        "mdas_ignored": sum(1 for m in mdas if ld.ignored(m.slots[0]["flags"])), "mdas_empty": sum(1 for m in mdas if m.count == 0),
        "mdas_live": len(now), "copies_agree": len(now) > 1 and len({x["raw"] for x in now}) == 1, "seqno_differs": len(seqs) > 1,
        "same_seqno_differs": any(len({x["raw"] for x in now if x["vg"].val("seqno") == s}) > 1 for s in seqs),
        "precommitted": any((x["vg"].val("seqno") or 0) == (vg.seqno or 0) + 1 for x in next_up),
        "pvs_with_mda": sum(1 for p in members if p and p.mdas), "pvs_exported": sum(1 for c in vg.pvs.values() if "EXPORTED" in (c.val("status") or [])), "missing_pvs": sum(1 for p in members if p is None),
        "order": names == [f"pv{i}" for i in range(len(names))], "copies_differ_per_pv": len({len(p.mdas) for p in members if p}) > 1,
        "status_order": ",".join(node.val("status")) if isinstance(node.val("status"), list) else None,
        "system_id_hex32": bool(re.fullmatch(r"[0-9a-f]{32}", str(node.val("system_id") or ""))),
        "max_pv_exceeded": bool(node.val("max_pv")) and len(names) > node.val("max_pv"),
        "max_lv_exceeded": bool(node.val("max_lv")) and len([x for x in live if "VISIBLE" in x.status]) > node.val("max_lv"),
        "sections_over_max_lv": bool(node.val("max_lv")) and len(vg.lvs) > node.val("max_lv")})
    keys(o, "lvm:vg.", node, skip=("status", "flags"))
    t = node.get("tags")
    if t and isinstance(t.value, list):
        o["lvm:vg.tags"] = len(t.value)
    return o


def pv_section_facts(o, stack, vg, node, used):
    """The PV section's facts on the disk's object (or, for a missing PV, on one of the group's path)."""
    p = stack.by_uuid.get(node.val("id"))
    words(o, "lvm:pv.", node, "status", "status")
    words(o, "lvm:pv.", node, "flags", "flag")
    start, count, dev = node.first("pe_start") or 0, node.val("pe_count") or 0, node.val("dev_size")
    f = {"name": node.key, "vg": vg.name, "past_end": dev is not None and start + count * (vg.extent // 512) > dev}
    if p:
        f["id_ok"] = True   # by_uuid found the disk by the section's id
        f["dev_size_header"] = dev is not None and dev * 512 == p.device_size
        f["dev_size_is"] = None if dev is None else cmp(dev * 512, p.disk.size)
        if p.data_areas:
            f["pe_start_is"] = cmp(start * 512, p.data_areas[0][0])
            if p.data_areas[0][1]:
                f["da_smaller"] = count * vg.extent > p.data_areas[0][1]
        ba = (node.val("ba_start") or 0, node.val("ba_size") or 0)
        f["ba_is"] = "equal" if ba == ((p.bootloader[0][0] // 512, p.bootloader[0][1] // 512) if p.bootloader else (0, 0)) else "differs"
    runs = sorted(used.get(node.key, []))
    pos = free = nfree = 0
    before = between = False
    for a, n in runs:
        if a > pos:
            nfree += 1
            free += a - pos
            before |= pos == 0
            between |= pos > 0
        pos = max(pos, a + n)
    if pos < count:
        nfree += 1
        free += count - pos
    f.update({"free_extents": free, "free_runs": nfree, "free_before": before, "free_between": between, "free_after": pos < count,
              "last_extent_used": count > 0 and pos == count, "full": count > 0 and free == 0, "last_segment_end": pos, "used_extents": count - free})
    put(o, "lvm:pv.", f)
    keys(o, "lvm:pv.", node, skip=("status", "flags"))


# ---- LVs -------------------------------------------------------------------------------------------------------------------------

def pvs_under(vg, name, seen=()):
    if name in seen or name not in vg.lvs:
        return set()
    out = set()
    for s in vg.lvs[name].segments:
        a, metas = ld.areas(s)
        for x in [x for x, _ in a] + list(metas) + [s.val(k) for k in ld.OWNED + ("cache_pool", "thin_pool", "origin", "vdo_pool")]:
            if x in vg.pvs:
                out.add(x)
            elif isinstance(x, str):
                out |= pvs_under(vg, x, (*seen, name))
    return out


def missing_under(stack, vg, name, seen=()):
    """Whether any area under the LV lies on a PV with no disk, or in an error segment."""
    return any(stack.by_uuid.get(vg.pvs[p].val("id")) is None for p in pvs_under(vg, name))


def above(vg, name, seen=()):
    """The segment types of every LV the LV is a part of, at any depth."""
    out = set()
    for user, s, _ in vg.parents.get(name, []):
        if user.name not in seen:
            out |= {ld.seg_type(s)[0]} | above(vg, user.name, (*seen, name))
    return out


def name_tail(name):
    """The reserved end of a sub-LV's name, its numbers as N: _rimage_N, _rmeta_N_extracted, _mimagetmp_N, _iorig, ..."""
    m = re.search(r"_(rimage|rmeta|mimage|mimagetmp|mlog|tdata|tmeta|cdata|cmeta|cvol|cpool|vdata|wcorig|corig|iorig|imeta|vorigin|pmspare)(_.*)?$", name)
    return re.sub(r"\d+", "N", m[0]) if m else None


def lv_facts(stack, vg, lv, errors):
    """One object per segment of the LV (one without a segment: the LV alone)."""
    path = f"/{vg.name}/{lv.name}"
    base = {"path": path, "lvm:object": "lv"}
    node = lv.node
    words(base, "lvm:lv.", node, "status", "status")
    words(base, "lvm:lv.", node, "flags", "flag")
    pseudo = bool(lv.segments) and ld.seg_type(lv.segments[0])[0] == "snapshot"
    users = vg.parents.get(lv.name, [])
    for user, s, role in users:
        base[f"lvm:lv.used_as.{role}"] = True
    owner = next(((u, s) for u, s, r in users if r in ld.OWNED + ("area", "rmeta", "cache_pool")), None)
    tags = node.val("tags")
    order = [c.val("start_extent") for c in node.sections() if c.key.startswith("segment")]
    snap = next(((u, s, r) for u, s, r in users if r in ("cow_store", "merging_store")), None)
    size = lv.device_extents * vg.extent
    if snap and snap[1].val("origin") in vg.lvs:
        size = (snap[1].val("extent_count") or 0) * vg.extent   # what the snapshot's own device shows, also after its origin grew
        base["lvm:lv.store_size"] = lv.extents * vg.extent
    put(base, "lvm:lv.", {
        "name": lv.name, "tail": name_tail(lv.name), "name_len": len(lv.name) + len(vg.name), "size": size, "extents": lv.extents, "segments": len(lv.segments),
        "hidden": "VISIBLE" not in lv.status, "user_type": ld.seg_type(owner[1])[0] if owner else None,
        "user_segments": len(owner[0].segments) if owner else None, "pvs": len(pvs_under(vg, lv.name)), "pseudo": pseudo,
        "tag_chars": "".join(sorted(set(re.sub(r"[A-Za-z0-9]", "", "".join(map(str, tags)))))) or None if isinstance(tags, list) else None,
        "text_order": order == sorted(x for x in order if isinstance(x, int)) if all(isinstance(x, int) for x in order) else None,
        "out_of_order": order != sorted(order) if all(isinstance(x, int) for x in order) else None})
    keys(base, "lvm:lv.", node, skip=("status", "flags"))
    if missing_under(stack, vg, lv.name):
        base["lvm:lv.partial"] = True
    if lv.name.endswith("_pmspare"):
        base["lvm:lv.pmspare"] = True
    for x in above(vg, lv.name):
        base[f"lvm:lv.under.{x}"] = True
    if not pseudo and (snap or not base.get("lvm:lv.hidden")):   # a snapshot's text has no VISIBLE
        types = {ld.seg_type(s)[0] for s in lv.segments}
        if not types & {"thin-pool", "cache-pool", "vdo-pool"}:
            try:
                h, d = hashlib.sha256(), stack.dev(vg, lv.name)
                if d.size != size:
                    raise ld.Unsupported(f"the content has {d.size} bytes")
                if size > HASH_LIMIT:   # the places the view samples
                    base["lvm:lv.samples"] = [[at, hashlib.sha256(d.read(at, SAMPLE)).hexdigest()] for at in
                                              (min(size - SAMPLE, size * i // 8 // SAMPLE * SAMPLE) for i in range(9))]
                else:
                    for at in range(0, size, 1 << 20):
                        h.update(d.read(at, min(1 << 20, size - at)))
                    base["lvm:lv.sha256"] = h.hexdigest()
                    if any(role == "merge" and ld.seg_type(s)[0] == "thin" for _, s, role in vg.parents.get(lv.name, [])):
                        h, d = hashlib.sha256(), stack.plain(vg, lv.name)
                        for at in range(0, size, 1 << 20):
                            h.update(d.read(at, min(1 << 20, size - at)))
                        base["lvm:lv.sha256_unmerged"] = h.hexdigest()
            except (ld.Unsupported, ld.Bad, struct.error, KeyError, TypeError, IndexError, RecursionError, ZeroDivisionError) as e:
                base["lvm:lv.sha256_none"] = f"{type(e).__name__}: {e}"[:160]
    out, prev = [], None
    for i, s in enumerate(lv.segments):
        o = dict(base, path=path + (f"#{i + 1}" if i else ""))
        seg_facts(o, stack, vg, lv, s, i, prev)
        target_facts(o, stack, vg, lv, s, errors)
        prev = s
        out.append(o)
    if snap:
        for o in out:
            snapshot_facts(o, stack, vg, lv, snap[1], snap[2])
    if owner:   # what a metadata LV holds, on its own object
        for o in out:
            role = next(r for u, _, r in users if u is owner[0])
            try:
                if role == "rmeta":
                    raid_member(o, stack.plain(vg, lv.name), lv.name)
                elif role == "mirror_log":
                    log_facts(o, stack, vg, owner[1])
            except (ld.Unsupported, ld.Bad, struct.error) as e:
                errors.append(f"{path}: {e}")
    return out or [base]


def seg_facts(o, stack, vg, lv, s, i, prev):
    t, suffixes = ld.seg_type(s)
    a, metas = ld.areas(s)
    in_pv = [x for x in a if x[0] in vg.pvs]
    in_lv = [x for x in a if x[0] in vg.lvs]
    n = s.val("extent_count") or 0
    count = len(a) or 1
    per = n if t in ("mirror", "raid1") else n // count if count else n
    f = {"type": t, "known": t in SEG_TYPES, "no_type": t is None, "index": i + 1, "areas": len(a), "size": n * vg.extent,
         "area_kind": "mixed" if in_pv and in_lv else "pv" if in_pv else "lv" if in_lv else None,
         "area_pvs": len({x[0] for x in in_pv}), "same_pv": len({x[0] for x in in_pv}) < len(in_pv), "metas": len(metas),
         "first_pe": in_pv[0][1] if in_pv else None, "area_pes_differ": len({x[1] for x in in_pv}) > 1}
    names = [x[0] for x in in_pv]
    f["past_2_32"] = any((e or 0) * vg.extent // 512 >= 1 << 32 for _, e in in_pv) or None
    f["reversed"] = len(names) > 1 and names == sorted(names, reverse=True) and len(set(names)) == len(names)
    for x, e in in_pv:
        pc = vg.pvs[x].val("pe_count") or 0
        f["ends_pv"] = f.get("ends_pv") or e + per == pc
        f["past_pv"] = f.get("past_pv") or e + per > pc
        f["missing"] = f.get("missing") or stack.by_uuid.get(vg.pvs[x].val("id")) is None
    if prev is not None:
        pt, _ = ld.seg_type(prev)
        pa, _ = ld.areas(prev)
        f["prev_type"] = pt
        f["prev_known_no"] = pt not in SEG_TYPES
        f["prev_same_shape"] = pt == t and prev.val("stripe_count") == s.val("stripe_count") and prev.val("stripe_size") == s.val("stripe_size")
        f["prev_tags_differ"] = prev.val("tags") != s.val("tags")
        if pa and a:
            pend = pa[0][1] + (prev.val("extent_count") or 0) // max(1, len(pa))
            f["prev"] = "other_pv" if pa[0][0] != a[0][0] else "contiguous" if pend == a[0][1] else "gap" if a[0][1] > pend else "lower"
    f["type_case"] = t not in SEG_TYPES and isinstance(t, str) and t.lower() in SEG_TYPES
    order = list(vg.lvs)
    f["forward_reference"] = any(order.index(x) > order.index(lv.name) for x, _ in in_lv)
    hw, lw = s.val("high_watermark"), s.val("low_watermark")
    f["watermarks_crossed"] = isinstance(hw, int) and isinstance(lw, int) and lw > hw
    if (hw is None) != (lw is None):      # against the kernel's default for the other key (linux:drivers/md/dm-writecache.c HIGH_WATERMARK, LOW_WATERMARK)
        f["watermark_past_default"] = (45 if lw is None else lw) > (50 if hw is None else hw)
    if isinstance(s.val("mode"), str):
        f["mode_len"] = len(s.val("mode"))
    if isinstance(s.val("data_sectors"), int):
        f["data_sectors_is"] = cmp(s.val("data_sectors") * 512, n * vg.extent)
    pol = s.get("write_policy")
    f["write_policy_bare"] = pol is not None and vg.source["raw"][pol.start:pol.start + 1] not in (b'"', b"'")
    if t == "cache-pool":
        f["pool_use"] = "attached" if any(r == "cache_pool" for _, _, r in vg.parents.get(lv.name, [])) else "alone"
    if t == "vdo-pool":
        f["threads"] = "default" if all(s.val(k) == v for k, v in VDO_THREADS.items()) else "other"
        f["sizes"] = "default" if all(s.val(k) == v for k, v in VDO_SIZES.items()) else "other"
    c = s.val("chunk_size")
    f["chunk_odd"] = isinstance(c, int) and c & (c - 1) != 0
    put(o, "lvm:seg.", f)
    for x in suffixes:
        o[f"lvm:seg.suffix.{x}"] = True
    for x, _ in in_lv:
        for y in vg.lvs[x].segments:
            o[f"lvm:seg.area_type.{ld.seg_type(y)[0]}"] = True
        o["lvm:seg.area_segments"] = max(o.get("lvm:seg.area_segments", 0), len(vg.lvs[x].segments))
        o["lvm:seg.area_stripes"] = max(o.get("lvm:seg.area_stripes", 0), max((y.val("stripe_count") or 0 for y in vg.lvs[x].segments), default=0))
        if "WRITEMOSTLY" in vg.lvs[x].status:
            o["lvm:seg.area_writemostly"] = True
        for w in vg.lvs[x].status + vg.lvs[x].flags:
            if re.fullmatch(r"\w+", w):
                o[f"lvm:seg.area_status.{w}"] = True
        for y in vg.lvs[x].segments:
            for w in ld.seg_type(y)[1]:
                o[f"lvm:seg.area_suffix.{w}"] = True
    for k in ld.REF_KEYS:
        v = s.val(k)
        if isinstance(v, str) and v in vg.lvs:
            for y in vg.lvs[v].segments:
                o[f"lvm:seg.part.{k}.{ld.seg_type(y)[0]}"] = True
                if (y.val("stripe_count") or 0) > 1:
                    o[f"lvm:seg.part.{k}.stripes"] = y.val("stripe_count")
            o[f"lvm:seg.part.{k}.segments"] = len(vg.lvs[v].segments)
            o[f"lvm:seg.part.{k}.size"] = vg.lvs[v].extents * vg.extent
    for c in s.sections():
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", c.key):
            continue
        o[f"lvm:seg.{re.sub('[0-9]+$', '', c.key)}"] = o.get(f"lvm:seg.{re.sub('[0-9]+$', '', c.key)}", 0) + 1
        for k in c.children:
            if k.children is None and re.fullmatch(r"[A-Za-z0-9_.-]+", k.key) and isinstance(k.value, (int, str)):
                o[f"lvm:seg.{re.sub('[0-9]+$', '', c.key)}.{k.key}"] = k.value
    keys(o, "lvm:seg.", s, skip=("type",))


# ---- the targets' metadata -------------------------------------------------------------------------------------------------------

def target_facts(o, stack, vg, lv, s, errors):
    t = ld.seg_type(s)[0]
    try:
        if t in ld.RAID_TYPES:
            raid_facts(o, stack, vg, s)
        elif t == "mirror":
            if s.val("mirror_log") in vg.lvs:
                log_facts(o, stack, vg, s)
            mirror_facts(o, stack, vg, s)
        elif t == "thin-pool":
            pool_facts(o, stack, vg, lv, s)
        elif t == "thin" and s.val("thin_pool") in vg.lvs:
            thin_facts(o, stack, vg, s)
            ext = s.val("external_origin")
            if ext in vg.lvs:
                chunk = (vg.lvs[s.val("thin_pool")].segments[0].val("chunk_size") or 0) * 512
                o["lvm:tdev.ext_shorter"] = vg.lvs[ext].extents < lv.extents
                o["lvm:tdev.ext_cut"] = bool(chunk) and vg.lvs[ext].extents * vg.extent % chunk != 0
        elif t == "cache" and s.val("cache_pool") in vg.lvs:
            mdev, data = stack.cache_parts(vg, s)
            cache_facts(o, mdev, data, stack.dev(vg, s.val("origin")) if s.val("origin") in vg.lvs else None)
            if o.get("lvm:csb.data_block_size"):
                o["lvm:csb.last_block_cut"] = o["lvm:lv.size"] % (o["lvm:csb.data_block_size"] * 512) != 0
            pool = vg.lvs[s.val("cache_pool")]
            if ld.seg_type(pool.segments[0])[0] == "cache-pool":
                sub = {}
                keys(sub, "lvm:seg.pool.", pool.segments[0], skip=("type", "start_extent", "extent_count"))
                o.update(sub)
                for k in ("data", "metadata"):
                    for y in vg.lvs[pool.segments[0].val(k)].segments:
                        o[f"lvm:seg.part.{k}.{ld.seg_type(y)[0]}"] = True
        elif t == "cache-pool" and s.val("metadata") in vg.lvs:
            cache_facts(o, stack.plain(vg, s.val("metadata")), None, None)
        elif t == "writecache" and s.val("writecache") in vg.lvs:
            writecache_facts(o, stack.writecache_store(vg, s))
        elif t == "integrity" and s.val("meta_dev") in vg.lvs:
            integrity_facts(o, stack.plain(vg, s.val("meta_dev")), stack.dev(vg, s.val("origin")).size)
        elif t == "integrity" and s.val("origin") in vg.lvs:      # its metadata lies in the origin, before and between the data
            integrity_facts(o, stack.dev(vg, s.val("origin")), (s.val("data_sectors") or 0) * 512)
        elif t == "vdo" and s.val("vdo_pool") in vg.lvs:
            o["lvm:seg.virtual_is"] = cmp((s.val("vdo_offset") or 0) + (s.val("extent_count") or 0), vg.lvs[s.val("vdo_pool")].segments[0].val("virtual_extents") or 0)
        elif t == "vdo-pool" and s.val("data") in vg.lvs:
            vdo_facts(o, stack.vdo_volume(vg, lv.name))
            ve, hs = s.val("virtual_extents"), s.val("header_size")
            if o.get("lvm:vsb.logical_blocks") and isinstance(ve, int):   # the table asks for the virtual size without the two headers
                o["lvm:vsb.logical_is"] = cmp(o["lvm:vsb.logical_blocks"] * 8, ve * (vg.extent // 512) - 2 * (hs or 0))
    except (ld.Unsupported, ld.Bad, struct.error, KeyError, TypeError, IndexError, ValueError, RecursionError, ZeroDivisionError, AttributeError) as e:
        errors.append(f"{o['path']} segment {t}: {type(e).__name__} {e}"[:300])


def raid_member(o, dev, name=None):
    sb, bm = ld.raid_super(dev), ld.raid_bitmap(dev)
    if sb is None:
        if not any(ld.safe_read(dev, 0, 4096)):
            o["lvm:rsb.zero"] = True
    else:
        put(o, "lvm:rsb.", {**sb, "present": True, "reshape_active": bool(sb["flags"] & 1), "reshape_backwards": bool(sb["flags"] & 2),
                            "supports_v190": bool(sb["compat_features"] & 1)}, skip=("extended_failed",))
        if name and re.search(r"_rmeta_(\d+)$", name):
            o["lvm:rsb.position_ok"] = int(name.rsplit("_", 1)[1]) == sb["array_position"]
    if bm is not None:
        known = 0x801E | 0x60
        put(o, "lvm:rbm.", {**bm, "present": True, "state_stale": bool(bm["state"] & 2), "state_first_use": bool(bm["state"] & 8),
                            "state_clean": bool(bm["state"] & 16), "state_unknown": bm["state"] & ~known, "cluster": any(bm["cluster_name"]) or bm["nodes"] != 0,
                            "partly_set": 0 < bm.get("set", 0) < bm.get("bits", 0),
                            "sync_size_is": cmp(bm["sync_size"], sb["array_sectors" if sb["level"] == 10 else "sectors"]) if sb else None,   # raid10.c:4080
                            "more_pages": bm.get("bits", 0) > (4096 - 256) * 8,
                            "events_is": cmp(bm["events"], sb["events"], "behind", "ahead") if sb else None})
    return sb, bm


def raid_facts(o, stack, vg, s):
    images, metas = ld.areas(s)
    o["lvm:raid.level"] = ld.RAID_TYPES[ld.seg_type(s)[0]][0]
    if not metas:
        return
    found = []
    for i, m in enumerate(metas):
        if m not in vg.lvs:
            continue
        d = {}
        try:
            sb, bm = raid_member(d, stack.plain(vg, m), m)
        except ld.Unsupported:
            continue
        found.append((i, sb, bm))
        if len(found) == 1:
            o.update(d)
    sbs = [(i, sb) for i, sb, _ in found if sb]
    ev = [sb["events"] for _, sb in sbs]
    put(o, "lvm:raid.", {
        "superblocks": len(sbs), "events_min": min(ev, default=None), "events_max": max(ev, default=None), "events_differ": len(set(ev)) > 1,
        "recovering": sum(1 for _, sb in sbs if sb["disk_recovery_offset"] != ld.MAX64),
        "recovering_partial": sum(1 for _, sb in sbs if sb["disk_recovery_offset"] not in (0, ld.MAX64)),
        "positions_ok": all(i == sb["array_position"] for i, sb in sbs), "failed": max((bin(sb["failed_devices"]).count("1") for _, sb in sbs), default=0),
        "bitmaps": sum(1 for _, _, b in found if b), "bitmap_missing": 0 < sum(1 for _, _, b in found if b) < len(sbs), "bitmap_events_lag": any(b and sb and b["events"] < sb["events"] for _, sb, b in found),
        "num_devices_differ": any(sb["num_devices"] != len(metas) for _, sb in sbs),
        "level_taken_over": any(sb["level"] == 1 for _, sb in sbs) and o["lvm:raid.level"] == 5,
        "stripe_odd": any(sb["stripe_sectors"] & (sb["stripe_sectors"] - 1) for _, sb in sbs),
        "layout_differs": any(sb["level"] != o["lvm:raid.level"] or sb["layout"] != ld.RAID_TYPES[ld.seg_type(s)[0]][1] for _, sb in sbs),
        "new_layout_idle": any(sb["new_layout"] != sb["layout"] and not sb["flags"] & 1 for _, sb in sbs),
        "new_stripe_idle": any(sb["new_stripe_sectors"] != sb["stripe_sectors"] and not sb["flags"] & 1 for _, sb in sbs),
        "stripe_differs": any(sb["stripe_sectors"] != (s.val("stripe_size") or 0) for _, sb in sbs),
        "images_differ": raid1_differs(stack, vg, s, images), "parity_differs": parity_differs(stack, vg, s, images),
        "unordered": [name_number(x) for x, _ in images] != sorted(name_number(x) for x, _ in images),
        "missing_images": sum(1 for x, _ in images if x not in vg.lvs or broken(stack, vg, x)),
        "sectors_is": cmp(sbs[0][1]["sectors"] * 512, vg.lvs[images[0][0]].extents * vg.extent) if sbs and images[0][0] in vg.lvs else None})


def raid1_differs(stack, vg, s, images):
    """Whether the images of a raid1 LV hold different bytes (up to 256 MiB)."""
    if ld.seg_type(s)[0] != "raid1" or (s.val("extent_count") or 0) * vg.extent > 1 << 28:
        return False
    try:
        devs = [stack.dev(vg, x) for x, _ in images]
        size = min(d.size for d in devs)
        return any(len({d.read(at, min(1 << 20, size - at)) for d in devs}) > 1 for at in range(0, size, 1 << 20))
    except (ld.Unsupported, ld.Bad):
        return False


def name_number(name):
    m = re.search(r"_(\d+)$", name)
    return int(m[1]) if m else -1


def parity_differs(stack, vg, s, images):
    """Whether a stripe of a raid4, 5 or 6 LV with all images has a P parity that is not the XOR of its data (up to 64 MiB an image)."""
    level, layout = ld.RAID_TYPES[ld.seg_type(s)[0]]
    if level not in (4, 5, 6):
        return False
    try:
        devs = [stack.dev(vg, x) for x, _ in images]
        size = min(d.size for d in devs)
        if size > 1 << 26 or any(x not in vg.lvs or broken(stack, vg, x) for x, _ in images):
            return False
        chunk, n = s.val("stripe_size") * 512, len(devs)
        for row in range(size // chunk if level == 6 else 0):      # one of the two chunks that hold no data must be P
            have = [int.from_bytes(d.read(row * chunk, chunk), "little") for d in devs]
            data, x = {ld.raid_disk(6, layout, n, row, d) for d in range(n - 2)}, 0
            for i in data:
                x ^= have[i]
            if x not in [have[i] for i in range(n) if i not in data]:
                return True
        for at in range(0, size if level != 6 else 0, 1 << 20):
            n, x = min(1 << 20, size - at), 0
            for d in devs:
                x ^= int.from_bytes(d.read(at, n), "little")
            if x:
                return True
    except (ld.Unsupported, ld.Bad, KeyError):
        pass
    return False


def broken(stack, vg, name):
    try:
        stack.dev(vg, name).read(0, 512)
        return False
    except ld.Unsupported:
        return True


def log_facts(o, stack, vg, s):
    d = stack.plain(vg, s.val("mirror_log"))
    lg = ld.mirror_log(d)
    if lg is None:
        return
    region = s.val("region_size") or 0
    regions = -(-(s.val("extent_count") or 0) * (vg.extent // 512) // region) if region else 0
    n = lg["nr_regions"]
    f = {"magic_ok": lg["magic"] == 0x4D695272, "magic_zero": lg["magic"] == 0, "version": lg["version"], "nr_regions": n, "regions": regions,
         "nr_is": "unset" if n == ld.MAX64 else cmp(n, regions, "fewer", "more"), "log_extents": vg.lvs[s.val("mirror_log")].extents,
         "on_image_pv": bool(pvs_under(vg, s.val("mirror_log")) & set().union(*(pvs_under(vg, x) for x, _ in ld.areas(s)[0] if x in vg.lvs)))}
    raw = ld.safe_read(d, 1024, (regions + 7) // 8)
    if regions:   # also where the log is too small for them
        f["room_needed"] = -(-(1024 + (regions + 7) // 8) // vg.extent)
    if regions and len(raw) == (regions + 7) // 8:
        on = bin(int.from_bytes(raw, "little") & ((1 << regions) - 1)).count("1")
        f.update({"set": on, "clear": regions - on})
    put(o, "lvm:mlog.", f)


def mirror_facts(o, stack, vg, s):
    a, _ = ld.areas(s)
    size = (s.val("extent_count") or 0) * vg.extent
    if len(a) < 2 or size > HASH_LIMIT:
        return
    devs = [stack.area(vg, x, e, s.val("extent_count")) for x, e in a]
    region = (s.val("region_size") or 1024) * 512
    bits = None
    if s.val("mirror_log") in vg.lvs:
        bits = ld.safe_read(stack.plain(vg, s.val("mirror_log")), 1024, (size // region + 8) // 8)
    differ, in_clear = 0, True
    for r in range(-(-size // region)):
        n = min(region, size - r * region)
        first = devs[0].read(r * region, n)
        if any(d.read(r * region, n) != first for d in devs[1:]):
            differ += 1
            in_clear = in_clear and bits is not None and not bits[r // 8] >> (r % 8) & 1
    put(o, "lvm:mirror.", {"images_equal": differ == 0, "regions_differ": differ, "differs_in_clear": differ > 0 and in_clear})


def sm_facts(o, pre, sm):
    f = {k: sm.get(k) for k in ("nr_blocks", "nr_allocated", "bitmap_root", "ref_count_root", "tail_used", "not_used", "full_bitmaps", "nr_free_cut",
                                "partial_last", "index_used", "index_padding", "index_junk")}
    f["root_tail_zero"], f["root_tail_word"] = sm["tail_zero"], sm["tail_word"]
    if "index" in sm:
        c = sm["counts"]
        f.update({"index_short": len(sm["index"]) < -(-sm["nr_blocks"] // 16320), "bitmaps": len(sm["index"]), "ones": c[1], "twos": c[2], "threes": c[3], "overflow": len(sm["overflow"]),
                  "full": sm["nr_allocated"] == sm["nr_blocks"], "allocated_is": cmp(sm["nr_allocated"], c[1] + c[2] + c[3], "fewer", "more"),
                  "fill": "empty" if not sm["nr_allocated"] else "full" if sm["nr_allocated"] == sm["nr_blocks"] else "part",
                  "counts": "used" if sm["overflow"] else "empty",
                  "none_free_middle": any(0 < x[2] < 16320 for x in sm["index"])})
    put(o, pre, f)


def pool_meta(stack, vg, name):
    key = (vg.name, name, "facts")
    if key not in stack._devs:
        meta, _ = stack.thin_pool(vg, name)
        maps = {d: meta.mappings(d) for d in meta.tops()} if meta.formatted else {}
        depth = {}
        for d, root in (meta.tops() if meta.formatted else {}).items():
            _, depth[d] = meta.walk(root, "mapping")
        stack._devs[key] = (meta, maps, depth, meta.details() if meta.formatted else {})
    return stack._devs[key]


def old_roots(meta):
    """How many different device trees the blocks of a pool's metadata hold, whatever the superblock names: leaves with a right checksum
    and 8-byte values that each name the root of a mapping tree. thin_repair chooses among them (metadata_repair.rs find_root_pairs)."""
    leaf, top = {}, set()
    for n in range(1, meta.dev.size // 4096):
        b = meta.dev.read(n * 4096, 4096)
        if not any(b[:32]) or struct.unpack_from("<I", b, 0)[0] != ld.block_csum(b, "btree"):
            continue
        _, flags, at, count, most, vs, _ = struct.unpack_from("<IIQIIII", b, 0)
        if at == n and vs == 8 and count <= most <= 252:
            leaf[n] = struct.unpack_from(f"<{count}Q", b, 32 + 8 * most) if flags & 2 else ()
    for n, vals in leaf.items():
        if vals and all(v in leaf for v in vals):
            top.add(vals)
    return len(top)


def pool_facts(o, stack, vg, lv, s):
    meta, maps, depth, details = pool_meta(stack, vg, lv.name)
    sb = meta.sb
    if not meta.formatted:
        put(o, "lvm:tsb.", {"zero": meta.zero, "magic": sb["magic"], "csum_ok": meta.csum_ok, "dev_blocks": meta.dev.size // 4096,
                            "old_roots": 0 if meta.zero else old_roots(meta)})
        return
    blocks = meta.dev.size // 4096
    put(o, "lvm:tsb.", {**sb, "formatted": True, "csum_ok": meta.csum_ok, "needs_check": bool(sb["flags"] & 1), "unknown_flags": sb["flags"] & ~1,
                        "uuid_zero": not any(sb["uuid"]), "tail_zero": not any(meta.raw[364:]), "dev_blocks": blocks,
                        "trans_is": cmp(sb["trans_id"], s.val("transaction_id") or 0, "behind", "ahead"),
                        "nr_is": cmp(sb["metadata_nr_blocks"], blocks), "roots_differ": sb["data_mapping_root"] != sb["device_details_root"]})
    tops = meta.tops()
    count = {}
    for m in maps.values():
        for b in {x[0] for x in m.values()}:
            count[b] = count.get(b, 0) + 1
    sm = meta.space_map(meta.raw[64:192], False)
    sm_facts(o, "lvm:dsm.", sm)
    sm = meta.space_map(meta.raw[192:320], True)
    sm_facts(o, "lvm:msm.", sm)
    roots = set(tops.values()) | {sb["data_mapping_root"], sb["device_details_root"]}
    bt = [n for n in meta.nodes if n["kind"] == "btree"]
    ids = sorted(tops)
    put(o, "lvm:tbt.", {
        "devices": len(ids), "max_dev": max(ids, default=None), "min_dev": min(ids, default=None), "gaps": bool(ids) and ids != list(range(ids[0], ids[0] + len(ids))),
        "top_depth": meta.top_depth, "map_depth": max(depth.values(), default=0), "nodes": len(bt), "internal": sum(1 for n in bt if n["flags"] & 1),
        "full": sum(1 for n in bt if n["entries"] == n["max"]), "min_nonroot": min((n["entries"] for n in bt if n["at"] not in roots), default=None),
        "empty_root": any(n["entries"] == 0 for n in bt), "nonroot_84": any(n["entries"] == 84 and n["max"] == 252 and n["at"] not in roots for n in bt),
        "csum_bad": sum(1 for n in meta.nodes if not n["csum_ok"]), "padding": max((n["padding"] for n in bt), default=0),
        "shared_roots": len(ids) - len(set(tops.values())), "shared_blocks": sum(1 for c in count.values() if c > 1),
        "max_refs": max(count.values(), default=0), "max_time": max((t for m in maps.values() for _, t in m.values()), default=0),
        "max_block": max(count, default=0), "empty_devices": sum(1 for m in maps.values() if not m),
        "details_ahead": sum(1 for d in details.values() if d["transaction_id"] > sb["trans_id"]),
        "details": len(details)})


def thin_facts(o, stack, vg, s):
    meta, maps, depth, details = pool_meta(stack, vg, s.val("thin_pool"))
    if not meta.csum_ok or any(not n["csum_ok"] for n in meta.nodes):
        return   # as drop_unsound: a device read through a wrong block says nothing
    d = s.val("device_id")
    pool = vg.lvs[s.val("thin_pool")].segments[0]
    f = {"seg_trans_is": cmp(s.val("transaction_id") or 0, pool.val("transaction_id") or 0, "behind", "ahead"), "device": d in maps}
    if d in maps:
        m = maps[d]
        blocks = -(-(s.val("extent_count") * vg.extent) // (meta.sb["data_block_size"] * 512))
        f["size_cut"] = s.val("extent_count") * vg.extent % (meta.sb["data_block_size"] * 512) != 0
        vb = sorted(m)
        others = {b for k, x in maps.items() if k != d for b, _ in x.values()}
        f.update(details.get(d, {}))
        runs = 1 + sum(1 for a, b in zip(vb, vb[1:]) if b != a + 1) if vb else 0
        f.update({"runs": runs, "hole_start": bool(vb) and vb[0] > 0, "hole_middle": runs > 1, "hole_end": bool(vb) and vb[-1] < blocks - 1,
                  "full": len(vb) == blocks, "depth": depth[d], "shared": sum(1 for b, _ in m.values() if b in others),
                  "snapshotted": details.get(d, {}).get("snapshotted_time", 0) > details.get(d, {}).get("creation_time", 0),
                  "times_equal": d in details and details[d]["snapshotted_time"] == details[d]["creation_time"],
                  "trans_is": cmp(details[d]["transaction_id"], meta.sb["trans_id"], "behind", "ahead") if d in details else None,
                  "max_time": max((t for _, t in m.values()), default=0), "past_end": bool(vb) and vb[-1] >= blocks})
    put(o, "lvm:tdev.", f)
    chain, n = s, 0
    while chain is not None and chain.val("origin") in vg.lvs and n < 64:
        chain, n = vg.lvs[chain.val("origin")].segments[0], n + 1
    o["lvm:tdev.chain"] = n
    if s.val("external_origin") in vg.lvs and d in maps:
        o["lvm:tdev.external_read"] = not o.get("lvm:tdev.full", False)


def cache_facts(o, mdev, data, origin):
    c = ld.CacheMeta(mdev)
    if not c.formatted:
        put(o, "lvm:csb.", {"zero": not any(c.raw), "dev_blocks": mdev.size // 4096})
        return
    sb = c.sb
    put(o, "lvm:csb.", {**sb, "formatted": True, "csum_ok": c.csum_ok, "clean_shutdown": bool(sb["flags"] & 1), "needs_check": bool(sb["flags"] & 2),
                        "unknown_flags": sb["flags"] & ~3, "policy": name_of(sb["policy_name"]) or None, "name_len": len(name_of(sb["policy_name"])),
                        "name_full": b"\0" not in sb["policy_name"], "policy_version": f"{sb['policy_major']}.{sb['policy_minor']}.{sb['policy_patch']}",
                        "hints": "array" if sb["hint_root"] and sb["policy_hint_size"] else "none" if not sb["hint_root"] and not sb["policy_hint_size"] else "mixed",
                        "stats": any(sb[k] for k in ("read_hits", "read_misses", "write_hits", "write_misses")), "uuid_zero": not any(sb["uuid"]),
                        "dev_blocks": mdev.size // 4096})
    valid = [(i, m) for i, m in enumerate(c.mapping) if m[1] & 1]
    live = [i for i, _ in valid if i in c.dirty]
    sm_facts(o, "lvm:msm.", c.space_map(c.raw[64:192], True))
    f = {"blocks": len(c.mapping), "valid": len(valid), "dirty": len(c.dirty), "dirty_live": len(live), "clean_live": len(valid) - len(live), "half": 2 * len(valid) == len(c.mapping) and bool(valid), "full": bool(c.mapping) and len(valid) == len(c.mapping),
         "flags_seen": "-".join(str(x) for x in sorted({m[1] for m in c.mapping})), "blocks_of_array": c.shape["blocks"], "depth": c.shape["depth"],
         "last_entries": c.shape.get("last"), "array_max": c.shape.get("max"), "last_partial": c.shape.get("last") != c.shape.get("max"),
         "dirty_words": len(c.mapping) and -(-len(c.mapping) // 64) if sb["version"] == 2 and sb["dirty_root"] else None,
         "origin_zero": any(m[0] == 0 for _, m in valid), "origin_max": max((m[0] for _, m in valid), default=None),
         "origin_last48": any(m[0] == (1 << 48) - 1 for _, m in valid)}
    if sb["hint_root"] and sb["policy_hint_size"] == 4:
        hints, shape = c.array(sb["hint_root"], "I")
        f.update({"hints": len(hints), "hint_max": shape.get("max"), "hints_zero": bool(hints) and not any(hints)})
    if sb["discard_root"] and sb["discard_nr_blocks"]:
        w, _ = c.array(sb["discard_root"], "Q")
        f["discards"] = sum(bin(x).count("1") for x in w)
    if data is not None and origin is not None and live:
        bs = sb["data_block_size"] * 512
        f["dirty_dev"] = sum(1 for i in live if data.read(i * bs, bs) != origin.read(c.mapping[i][0] * bs, bs))
    f["array"] = "partial" if f["last_partial"] else "full"
    f["fill"] = "empty" if not valid else "all" if len(valid) == len(c.mapping) else "half" if f["half"] else "some"
    f["csum_bad"] = sum(1 for n in c.nodes if not n["csum_ok"])
    put(o, "lvm:cmap.", f)


def writecache_facts(o, dev):
    w = ld.Writecache(dev)
    f = {**w.sb, "formatted": w.formatted, "zero": w.zero, "reserved_zero": w.reserved_zero}
    if w.formatted and w.entries:
        sb, bs = w.sb, w.sb["block_size"]
        n = (dev.size - 64) // (bs + 16)
        while n and -(-(64 + 16 * n) // bs) * bs + n * bs > dev.size:
            n -= 1
        live = [s for s, q in w.entries if q != ld.MAX64 and q < sb["seq_count"]]
        f["twice"] = len(live) - len(set(live))   # sectors that an earlier committed entry holds too
        f.update({"free": sum(1 for s, q in w.entries if q == ld.MAX64), "free_full": any(s == q == ld.MAX64 for s, q in w.entries),
                  "committed": len(w.committed()), "uncommitted": sum(1 for _, q in w.entries if q != ld.MAX64 and q >= sb["seq_count"]),
                  "blocks_fit": n, "freed": sum(1 for s, q in w.entries if q == ld.MAX64 and s != ld.MAX64), "n_is": cmp(sb["n_blocks"], n, "fewer", "more"), "all_free": all(q == ld.MAX64 for _, q in w.entries)})
    put(o, "lvm:wc.", f)


def integrity_facts(o, dev, origin_size):
    g = ld.Integrity(dev)
    if not g.formatted:
        put(o, "lvm:isb.", {"zero": g.zero})
        return
    sb = g.sb
    flags = {f"flag_{n}": bool(sb["flags"] >> i & 1) for i, n in enumerate(ISB_FLAGS)}
    prov, rec = sb["provided_data_sectors"], sb["recalc_sector"]
    put(o, "lvm:isb.", {**sb, **flags, "formatted": True, "tail_zero": g.tail_zero, "salt_zero": not any(sb["salt"]), "flags_unknown": sb["flags"] & ~0x7F,
                        "block_size": 512 << sb["log2_sectors_per_block"], "size_is": cmp(prov * 512, origin_size),
                        "size_unaligned": bool(prov % (1 << sb["log2_sectors_per_block"])),
                        "recalc_is": "zero" if rec == 0 else "end" if rec >= prov else "middle", "recalc_unaligned": bool(rec % (1 << sb["log2_sectors_per_block"] + sb["log2_blocks_per_bitmap_bit"])),
                        "pads_zero": sb["pad"] == 0 and sb["pad2"] == 0,
                        "bit_sectors": 1 << sb["log2_sectors_per_block"] + sb["log2_blocks_per_bitmap_bit"]})
    js = g.journal()
    if js:
        put(o, "lvm:ij.", {"sections": len(js), "used": sum(s["used"] for s in js), "progress": sum(s["progress"] for s in js),
                           "sequences": len({s["seq"] for s in js if s["seq"] is not None}), "torn": sum(1 for s in js if s["seq"] is None),
                           "entry_size": g.entry_size, "per_sector": g.per_sector, "section_sectors": g.section_sectors,
                           "high_sector": any(x[0] >> 32 for s in js for x in s["entries"]),
                           "fresh": all(s["seq"] == 0 and not s["used"] for s in js)})
        tags = ld.safe_read(dev, g.tags_at, 1 << 16)
        put(o, "lvm:ij.", {"tags_filler": b"\xf6" * (2 * sb["integrity_tag_size"]) in tags})
    if sb["flags"] & 4 or sb["version"] == 3:
        bits = ld.safe_read(dev, 4096, 4096)
        n = -(-prov // (1 << sb["log2_sectors_per_block"] + sb["log2_blocks_per_bitmap_bit"]))
        if 0 < n <= 32768:
            o["lvm:ij.bitmap_set"] = bin(int.from_bytes(bits, "little") & ((1 << n) - 1)).count("1")


def snapshot_facts(o, stack, vg, lv, s, role):
    st = ld.SnapStore(stack.plain(vg, lv.name))
    h, ex = st.header, st.exceptions
    origin = s.val("origin")
    sib = sum(1 for _, _, r in vg.parents.get(origin, []) if r == "origin")
    f = {"segment": True, "section_untimed": any(s in x.segments and x.node.val("creation_time") is None for x in vg.lvs.values()),
         "seg_extents_is": cmp(s.val("extent_count") or 0, vg.lvs[origin].extents, "fewer", "more") if origin in vg.lvs else None,
         "seg_chunk_size": s.val("chunk_size"), "origin": origin, "siblings": sib, "merging": role == "merging_store", "zero": st.zero,
         "magic_ok": st.formatted, "origin_type": ld.seg_type(vg.lvs[origin].segments[0])[0] if origin in vg.lvs else None}
    if st.formatted:
        new = [n for _, n in ex]
        f.update({**h, "seg_chunk_is": cmp(h["chunk_size"], s.val("chunk_size") or 0), "exceptions": len(ex), "areas": st.areas,
                  "per_area": getattr(st, "per_area", None),
                  "origin_cut": origin in vg.lvs and h["chunk_size"] and vg.lvs[origin].extents * vg.extent % (h["chunk_size"] * 512) != 0, "last_area_full": bool(ex) and len(ex) % st.per_area == 0,
                  "monotonic": new == sorted(new), "old_sorted": [a for a, _ in ex] == sorted(a for a, _ in ex),
                  "run": len(ex) > 1 and all(b[0] == a[0] + 1 and b[1] == a[1] + 1 for a, b in zip(ex, ex[1:])),
                  "has_run": any(b[0] == a[0] + 1 and b[1] == a[1] + 1 for a, b in zip(ex, ex[1:])),
                  "max_new": max(new, default=0), "store_chunks": st.dev.size // (h["chunk_size"] * 512) if h["chunk_size"] else None,
                  "header_tail_zero": not any(ld.safe_read(st.dev, 16, h["chunk_size"] * 512 - 16))})
        # what a merge or a crash leaves: no entry any more, or fewer than the chunks behind them hold
        cs = h["chunk_size"] * 512
        f["covers_origin"] = origin in vg.lvs and st.dev.size >= vg.lvs[origin].extents * vg.extent
        if cs and cs * 3 <= st.dev.size:
            after = 2 + len(ex) + len(ex) // st.per_area if ex else 2
            f["data_used"] = not ex and any(ld.safe_read(st.dev, 2 * cs, cs))
            f["cleared_last"] = bool(ex) and (after + 1) * cs <= st.dev.size and any(ld.safe_read(st.dev, after * cs, cs))
        if h["chunk_size"] and ex:
            f["full"] = max(new) + 1 >= f["store_chunks"] - 1
    put(o, "lvm:snap.", f)
    o["lvm:snap.exceptions"] = len(ex)


def vdo_facts(o, v):
    if not v.formatted:
        old = struct.unpack_from("<III", v.raw, 0) == (5, 2, 0)
        put(o, "lvm:geo.", {"zero": v.zero, "old_v2": old})
        region, start = struct.unpack_from("<IQ", v.raw, 44)   # vdo 6.1: header, release, nonce, two regions of (id, start block)
        if old and region == 1 and (start + 1) * 4096 <= v.dev.size:
            o["lvm:geo.old_release"] = struct.unpack_from("<I", v.dev.read(start * 4096, 512), 20)[0]
        return
    put(o, "lvm:geo.", {**v.geometry, "formatted": True, "version": f"{v.geometry['major']}.{v.geometry['minor']}"})
    sb = v.sb
    slabs = v.slabs()
    put(o, "lvm:vsb.", {**sb, "slabs": len(slabs), "slabs_are": "one" if len(slabs) == 1 else "several", "state_name": VDO_STATES[sb["state"]] if sb["state"] < 8 else "unknown",
                        "state": sb["state"], "partitions": len(v.partitions),
                        "partition_base": max((struct.unpack_from("<Q", v.raw_sb, 154 + 25 * i)[0] for i in range(min(sb["partition_count"], 4))), default=0)})
    o["lvm:vsb.state"] = sb["state"]
    o["lvm:vsb.physical_is"] = cmp(sb["physical_blocks"] * 4096, v.dev.size)
    rd = v.dev.read
    pages, entries = v.pages()
    refs, slots, zero, plain, comp = {}, 0, 0, 0, 0
    fragments = {}
    for _, pbn, st in entries:
        if pbn == 0:
            zero += 1
            continue
        if st == 1:
            plain += 1
            refs[pbn] = refs.get(pbn, 0) + 1
        else:
            comp += 1
            slots = max(slots, st - 2)
            fragments.setdefault(pbn, {}).setdefault(st - 2, 0)
            fragments[pbn][st - 2] += 1
    one = 0
    for pbn in fragments:
        sizes = struct.unpack_from("<14H", rd(pbn * 4096, 4096), 8)
        one += sum(1 for x in sizes if x) == 1
    put(o, "lvm:vmap.", {"roots": len(pages["root"]), "interior": len(pages["interior"]), "leaves": len(pages["leaf"]), "entries": len(entries),
                         "uncompressed": plain, "compressed": comp, "zero_block": zero, "compressed_blocks": len(fragments), "fragments_one": one,
                         "shared": sum(1 for n in refs.values() if n > 1) + sum(1 for f in fragments.values() for n in f.values() if n > 1),
                         "max_refs": max(refs.values(), default=0), "max_slot": slots, "unmapped_lbn": sb["logical_blocks"] > len(entries),
                         "unused_bytes": any(any(rd(p * 4096 + 33, 3)) for k in pages.values() for p in k)})
    # slabs
    single = shared = m254 = prov = plainj = incj = wrapped = jblocks = 0
    maxseq = 0
    commit_differs = False
    for at in slabs:
        used = {b - at for b in [*refs, *fragments] if at <= b < at + sb["data_blocks"]}
        if not used and not jblocks:
            pass
        raw = rd((at + sb["data_blocks"]) * 4096, sb["ref_count_blocks"] * 4096)
        for sec in range(0, len(raw), 512):
            part = raw[sec + 8:sec + 512]
            if not any(part):
                continue
            single += part.count(1)
            m254 += part.count(254)
            prov += part.count(255)
            shared += sum(1 for x in part if 1 < x < 254)
        for b in range(0, len(raw), 4096):
            commit_differs |= len({raw[b + k * 512:b + k * 512 + 8] for k in range(8)}) > 1
        for j in range(sb["slab_journal"]):
            h = rd((at + sb["data_blocks"] + sb["ref_count_blocks"] + j) * 4096, 36)
            _, seq, _, nonce, mt, inc, n = struct.unpack("<QQQQBBH", h)
            if nonce == sb["nonce"] and mt == 2 and seq % sb["slab_journal"] == j:
                jblocks += 1
                maxseq = max(maxseq, seq)
                incj += bool(inc)
                plainj += not inc
                wrapped += seq >= sb["slab_journal"]
    f = {"count": len(slabs), "ref_single": single, "ref_shared": shared, "ref_max254": m254, "ref_provisional": prov, "journal_blocks": jblocks,
         "journal_plain": plainj, "journal_increments": incj, "journal_wrapped": bool(wrapped), "journal_max_sequence": maxseq,
         "torn_ref_block": commit_differs}
    if 3 in v.partitions:
        raw = rd(v.partitions[3][0] * 4096, 4096)
        e = [struct.unpack_from("<BB", raw, 2 * i) for i in range(min(len(slabs), 2048))]
        f.update({"dirty": sum(1 for _, x in e if x & 0x80), "clean": sum(1 for _, x in e if not x & 0x80), "loaded": sum(1 for _, x in e if x & 0x40),
                  "tails": sum(1 for t, _ in e if t)})
    put(o, "lvm:vslab.", f)
    # the recovery journal
    start, count = v.partitions.get(2, (0, 0))
    good = []
    for i in range(count):
        h = rd((start + i) * 4096, 53)
        bh, sh, seq, nonce, mt, n, _, _, check, rc = struct.unpack("<QQQQBHQQBB", h)
        if nonce == sb["nonce"] and mt in (1, 3) and seq & (count - 1) == i and check == ((seq // count) & 0x7F | 0x80):
            good.append((seq, mt, n, rc, i, bh, sh))
    top = max(good, default=None)
    f = {"blocks": len(good), "max_sequence": top[0] if top else 0, "wrapped": bool(top) and top[0] >= count, "type_old": sum(1 for g in good if g[1] == 1),
         "full_blocks": sum(1 for g in good if g[2] == 217), "empty_blocks": sum(1 for g in good if g[2] == 0), "one_entry": sum(1 for g in good if g[2] == 1),
         "live": sum(1 for g in good if g[0] >= sb["journal_start"]), "live_entries": sum(g[2] for g in good if g[0] >= sb["journal_start"]),
         "partial": sum(1 for g in good if g[2] % 31), "recovery_count": top[3] if top else 0,
         "hole": any(s >= sb["journal_start"] and not any(rd((start + (s & (count - 1))) * 4096, 4096))
                     for s in set(range(max(1, top[0] - count + 1), top[0])) - {g[0] for g in good}) if top else False}
    maps = data = torn = 0
    for seq, mt, n, rc, i, _, _ in good[:4096]:
        b = rd((start + i) * 4096, 4096)
        if mt != 3:
            continue
        for k in range(-(-n // 31)):
            sec = b[(k + 1) * 512:(k + 2) * 512]
            if sec[0] != b[51] or sec[1] != b[52]:
                torn += 1
                continue
            for e in range(min(31, sec[2])):
                maps += sec[3 + 16 * e] & 3 == 1
                data += sec[3 + 16 * e] & 3 == 0
    f.update({"map_entries": maps, "data_entries": data, "torn": torn})
    put(o, "lvm:vjrn.", f)
    # the UDS index region
    start = v.geometry["index_start"]
    b = rd(start * 4096, 4096)
    at = b.find(b"*ALBIREO*SINGLE*FILE*LAYOUT*001*")
    if at >= 0:
        o["lvm:uds.layout_magic"] = True
        nonce, version, bs, idx, saves = struct.unpack_from("<QIIHH", b, at + 64)
        put(o, "lvm:uds.", {"layout_version": version, "block_size": bs, "saves": saves})
        area = rd(0, min(v.dev.size, v.geometry["data_start"] * 4096, 256 << 20))
        c = area.find(b"ALBIC")
        if c >= 0:
            o["lvm:uds.config_version"] = area[c + 5:c + 10].decode("latin-1")
            o["lvm:uds.config_at"] = c // 4096
        # the save slots by the layout's region table (dm-vdo indexer/index-layout.c encode_region_table): they lie behind the index volume
        regions = [struct.unpack_from("<QQIHH", b, 24 + 24 * i) for i in range(min(struct.unpack_from("<H", b, 20)[0], 16))]
        slots = [struct.unpack_from("<H", s, 16)[0] for r in regions if r[3] == 202
                 for s in [rd((start + r[0] - regions[0][0]) * 4096, 4096)] if s[:8] == struct.pack("<Q", 0x416C6252676E3031)]
        put(o, "lvm:uds.", {"saved": slots.count(2), "unsaved": slots.count(4)})
        if regions:
            put(o, "lvm:uds.", index_facts(v, rd, start - regions[0][0], regions))


def index_facts(v, rd, first, regions):
    """The newest save's open chapter with its first record (dm-vdo indexer/open-chapter.c), and the first page of the chapter volume's index."""
    f, saves = {}, []
    for at, _, _, kind, _ in regions:
        b = rd((first + at) * 4096, 4096)
        if kind == 202 and struct.unpack_from("<QQH", b, 0)[::2] == (0x416C6252676E3031, 2):
            n = min(struct.unpack_from("<H", b, 20)[0], 16)
            saves.append((struct.unpack_from("<Q", b, 24 + 24 * n)[0], [struct.unpack_from("<QQIHH", b, 24 + 24 * i) for i in range(n)]))
        if kind == 201:
            h = rd((first + at) * 4096 + 32768, 20)       # one header page of 32 KiB, then chapter 0
            f["page_big_endian"] = any(h[8:]) and struct.unpack(">QHH", h[8:])[:2] == (0, 0) and 0 < struct.unpack(">H", h[18:])[0] < 4096
            f["page_big_endian"] &= struct.unpack(">Q", h[:8])[0] != 0 and not 0 < struct.unpack("<H", h[18:])[0] < 4096
    at = next((r[0] for r in max(saves)[1] if r[3] == 303), None) if saves else None
    if at is None:
        return f
    b = rd((first + at) * 4096, 4096)
    if not any(b):
        return {**f, "open_chapter": "zero"}
    if b[:10] != b"ALBOC02.00":
        return f
    f["open_chapter"] = "records" if any(b[10:14]) else "empty"
    if any(b[10:14]):
        state, pbn = b[31], struct.unpack_from("<Q", b, 32)[0]
        inside = any(s <= pbn < s + v.sb["data_blocks"] for s in v.slabs())
        f["advice"] = "state-0" if not state else "pbn-0" if not pbn else "data" if inside else "no-data"
    return f


# ---- everything ------------------------------------------------------------------------------------------------------------------

def facts(disk, others=()):
    stack = ld.Stack([ld.Disk(disk)] + [ld.Disk(p) for p, _ in others])
    errors = []
    objects = []
    uuids = [p.uuid for p in stack.pvs if p.label and hasattr(p, "uuid")]
    vol = {"lvm:set.disks": len(stack.disks), "lvm:set.pvs": len(uuids), "lvm:set.vgs": len(stack.vgs),
           "lvm:set.mda_counts": "-".join(str(n) for n in sorted({len(p.mdas) for p in stack.pvs if p.label}))}
    if len(set(uuids)) < len(uuids):
        vol["lvm:set.duplicate_pv"] = True
    ids = [vg.node.val("id") for vg in stack.vgs.values()]
    if len(set(ids)) < len(ids):
        vol["lvm:set.vg_id_twice"] = True
    ids = [i for vg in stack.vgs.values() for i in {lv.node.val("id") for lv in vg.lvs.values()} - {None}]
    if len(set(ids)) < len(ids):
        vol["lvm:set.lv_id_twice"] = True
    ids = [(i, vg.node.val("id")) for vg in stack.vgs.values() for i in {lv.node.val("id") for lv in vg.lvs.values()} - {None}]
    if len({i for i, _ in set(ids)}) < len(set(ids)):
        vol["lvm:set.lv_id_other_vg"] = True
    by_pv = {}
    for p in stack.pvs:
        by_pv[p.number] = pv_facts(p, stack)
        objects.append(by_pv[p.number])
    for vg in stack.vgs.values():
        objects.append(vg_facts(stack, vg))
        used = {}
        for lv in vg.lvs.values():
            for s in lv.segments:
                a, _ = ld.areas(s)
                t = ld.seg_type(s)[0]
                for x, e in a:
                    if x in vg.pvs and isinstance(e, int):
                        n = s.val("extent_count") or 0
                        used.setdefault(x, []).append((e, n if t == "mirror" else n // max(1, len(a))))
        for node in vg.pvs.values():
            p = stack.by_uuid.get(node.val("id"))
            o = by_pv[p.number] if p else {"path": f"/{vg.name}#{node.key}", "lvm:object": "missing_pv"}
            if p and "lvm:pv.name" in o:   # a PV two groups list (a cut vgsplit): the second group's section on an object of its own
                n = 2 + sum(1 for x in objects if x["path"].startswith(o["path"] + "#"))
                o = {"path": f"{o['path']}#{n}", "lvm:object": "pv", "lvm:pv.listed_twice": True}
                objects.append(o)
            elif not p:
                objects.append(o)
            pv_section_facts(o, stack, vg, node, used)
        for lv in vg.lvs.values():
            objects += lv_facts(stack, vg, lv, errors)
    for o in objects:
        drop_unsound(o)
    set_facts(vol, objects)
    paths = [o["path"] for o in objects]
    if len(set(paths)) < len(paths):   # the tally file stores objects by path: the later one would replace the first unseen
        raise ValueError(f"two objects have one path: {sorted({p for p in paths if paths.count(p) > 1})[:5]}")
    return {"volume": vol, "objects": objects, "errors": errors}


# A structure with a checksum -> (the fact that says it is right, the facts that stay when it is not, the prefixes of what it alone leads
# to). A reader refuses the structure before it looks at a field, so a field of it is no form of the case about that field.
SOUND_FACTS = {
    "lvm:tsb.": ("csum_ok", ("formatted", "zero", "magic", "dev_blocks", "csum_ok"), ("lvm:dsm.", "lvm:msm.")),
    "lvm:csb.": ("csum_ok", ("formatted", "zero", "magic", "dev_blocks", "csum_ok"), ("lvm:msm.",)),
    "lvm:geo.": ("crc_ok", ("formatted", "zero", "crc_ok"), ("lvm:vsb.", "lvm:vmap.", "lvm:vslab.", "lvm:vjrn.")),
    "lvm:vsb.": ("crc_ok", ("crc_ok",), ("lvm:vmap.", "lvm:vslab.", "lvm:vjrn.")),
    "lvm:mda1.": ("checksum_ok", ("offset", "size", "checksum_ok"), ()),
    "lvm:mda2.": ("checksum_ok", ("offset", "size", "checksum_ok"), ()),
}


# Where a checksum is wrong (`tally.py checksums`); a zeroed superblock is an empty device, not a wrong checksum.
WRONG_CHECKSUMS = ("lvm:label.bad_crc>0", "lvm:mda1.checksum_ok=false", "lvm:mda2.checksum_ok=false", "lvm:mda1.text_crc_ok=false",
                   "lvm:mda2.text_crc_ok=false", "lvm:mda1.slot1_crc_ok=false", "lvm:mda2.slot1_crc_ok=false", "lvm:tsb.csum_ok=false & !lvm:tsb.zero",
                   "lvm:tbt.csum_bad>0", "lvm:csb.csum_ok=false & !lvm:csb.zero", "lvm:cmap.csum_bad>0", "lvm:geo.crc_ok=false & !lvm:geo.zero",
                   "lvm:vsb.crc_ok=false")
CHECKSUM_CASES = set()


def drop_unsound(o):
    """Take the fields of a structure with a wrong checksum out of the object's facts. The btrees and arrays of a pool or a cache count
    their wrong blocks (csum_bad): with one, only `nodes` and `csum_bad` stay, and nothing of the space maps, whose blocks are among them."""
    for pre, (ok, stay, below) in SOUND_FACTS.items():
        if o.get(pre + ok) is False:
            keep = {pre + k for k in stay}
            for k in [k for k in o if k.startswith((pre, *below)) and k not in keep]:
                del o[k]
    for pre in ("lvm:tbt.", "lvm:cmap."):
        if o.get(pre + "csum_bad"):
            for k in [k for k in o if k.startswith((pre, "lvm:dsm.", "lvm:msm.")) and k not in (pre + "nodes", pre + "csum_bad")]:
                del o[k]


_NAMES = []


def old_names(case):
    """The names that the case itself had on its disks and in its break, by catalog/lvm/names.tsv; a case that was merged into it gave none."""
    if not _NAMES:
        _NAMES.append(casebook.names(Path(__file__).resolve().parents[3] / "catalog" / "lvm"))
    return [r["old"] for r in _NAMES[0] if r["new"] == case and r["new_image"] and r["old"]]


def disk_names(case):
    """The names that the case's own volumes and groups can have on the disks. An image keeps the names of the day it was built."""
    return list(dict.fromkeys(ld.disk_name(c) for c in old_names(case) or [case]))


def old_rule(case):
    """`<AREA>-<NNN>` of the rule that the case's image breaks, which is what lvmcheck.py's checks are numbered by; None for any other case."""
    return next((o[8:] for o in old_names(case) if o.startswith("LVM-INV-")), None)


def own_paths(cid, objects):
    """The paths of the objects made for a case: the volumes and groups named after it (thin-012, or with a suffix after `.` or `_`), the
    pools of those volumes, and the PVs of its group, those too that only their own text or no text has in it."""
    names = disk_names(cid)

    def mine(path):
        return any(x == t or x.startswith((t + ".", t + "_")) for x in path.split("#")[0].split("/")[1:] for t in names)
    own = {o["path"] for o in objects if mine(o["path"])}
    own |= {f"/{o['path'].split('/')[1]}/{o[k]}" for o in objects if o["path"] in own
            for k in ("lvm:seg.thin_pool", "lvm:seg.cache_pool", "lvm:seg.vdo_pool") if k in o}
    return own | {o["path"] for o in objects for k in ("lvm:pv.vg", "lvm:pvh.text_vg") if k in o and mine(f"/{o[k]}")}


def view_path(path):
    """The view line's path of an object's path."""
    return path.split("#")[0]


def set_facts(vol, objects):
    def add(name, v):
        if v is True:
            vol[name] = True
        elif isinstance(v, (int, str)) and v is not False:
            if not isinstance(v, int) or v > 0:
                vol[name] = True
            if re.fullmatch(r"[A-Za-z0-9_.+-]+", str(v)):
                vol[f"{name}.{v}"] = True
    for o in objects:
        t = o.get("lvm:seg.type")
        if isinstance(t, str) and re.fullmatch(r"[A-Za-z0-9_-]+", t):
            vol[f"lvm:set.seg.{t}"] = True
            for k in SET_SEG:
                v = o.get(f"lvm:seg.{k}")
                if v is None:
                    vol[f"lvm:set.seg.{t}.{k}.none"] = True
                add(f"lvm:set.seg.{t}.{k}", v)
        for k in SET_HAS:
            add(f"lvm:set.has.{k}", o.get(f"lvm:{k}"))


def facts_md():
    """catalog/lvm/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# lvm facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs lvm` from `VOCABULARY` in `tools/corpus/common/tally_lvm.py`; do not "
            "edit by hand.", "",
            "Every fact of an lvm tally (fixture.md section 8) is `lvm:<structure>.<field>`. The case rules (`tally-rules.tsv`) are "
            "expressions over these facts. A name ending in `.` is a family: any name with that prefix. Scope `volume`: a fact of the "
            "whole set of disks; `object`: a fact of one PV, group or LV segment. Source `read`: a field of the disk, read by "
            "`tools/corpus/common/lvmdisk.py`; `computed`: derived from read values (a family marked `read` names its computed members). "
            "A false or absent value is left out.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"
