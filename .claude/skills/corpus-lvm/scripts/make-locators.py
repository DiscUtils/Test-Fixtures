#!/usr/bin/env python3
"""Write locators.tsv (record-format section 5) for lvm.

Usage: python make-locators.py [--lists .corpus-work/lvm/lists] [--out locators.tsv]
Needs lists/on-disk/struct-fields.tsv and vdo-layout.tsv (the (sizeof) rows give struct names, sizes, pointers).
Columns: structure size locator kind pointer. kind: fixed (a place the label scan or geometry gives) or field
(found through a field of another structure or a path). Structures with no struct (text, thin, cache, raid, ...) are
added from the EXTRA table, size empty. Exits non-zero on a missing list, an unknown struct or a self-check mismatch.
"""
import argparse, csv, sys
from pathlib import Path

LABEL = "the label of PV P: the first sector s in 0..3 of the device whose first 8 bytes are LABELONE and sector_xl == s"
PVH = "the pv_header of PV P: label start + offset_xl (32)"
DL = "a disk_locn of the data-area or mda list of the pv_header of PV P, or of the bootloader list of its extension"
PVX = "the pv_header_extension of PV P: after the null-terminated mda list of the pv_header"
MDA = "mda header i of PV P: at the offset of the i-th disk_locn of the mda list, 512 bytes"
RAW = "raw_locn slot k (0 committed, 1 precommitted) of mda header i of PV P: after the mda_header fields, 24 bytes each"
TEXT = ("the current text of VG V: mda start + raw_locn[0].offset for raw_locn[0].size bytes, wrapping at mda size "
        "back to start + 512; the precommitted text is raw_locn[1]")
VDOG = "the geometry block of the vdo volume: block 0 of the backing device of the vdo LV"
VDOC = "inside a component of the vdo volume, found through the volume_geometry regions and the vdo super block component states"
FIXED = {
    "label_header": (LABEL, "fixed"),
    "pv_header": (PVH, "field"),
    "disk_locn": (DL, "field"),
    "pv_header_extension": (PVX, "field"),
    "mda_header": (MDA, "field"),
    "raw_locn": (RAW, "field"),
}
VDO_SPECIAL = {
    "volume_geometry": (VDOG, "fixed"),
    "volume_geometry_4_0": (VDOG, "fixed"),
    "geometry_block": (VDOG, "fixed"),
}
# structures with no struct in the lists: (name, size, locator, kind, pointer)
EXTRA = [
    ("lvm2_text_metadata", "", TEXT, "field", "lvm2:lib/format_text/format-text.c:456"),
    ("pv_text_section", "", "the PV section of PV P: inside the current text of VG V, section physical_volumes", "field", "lvm2:lib/format_text/import_vsn1.c"),
    ("lv_data_extent", "", "extent e of LV L: PV pe_start + extent * extent_size, taken from the segment areas of the text", "field", "lvm2:lib/format_text/import_vsn1.c"),
    ("thin_superblock", "", "the superblock of the metadata of LV L: block 0 of the _tmeta sub-LV of the thin pool", "field", "linux:drivers/md/dm-thin-metadata.c:101"),
    ("thin_btree_node", "", "btree node N of the metadata of LV L: the metadata block named by a root or child pointer, from the thin superblock", "field", "linux:drivers/md/persistent-data/dm-btree.c"),
    ("cache_superblock", "", "the superblock of the metadata of LV L: block 0 of the _cmeta sub-LV (magic 06142003)", "field", "linux:drivers/md/dm-cache-metadata.c:23"),
    ("writecache_superblock", "", "the superblock of the cache of LV L: block 0 of the writecache device (magic 0x23489321)", "field", "linux:drivers/md/dm-writecache.c:58"),
    ("raid_superblock", "", "the superblock of the rmeta sub-LV of LV L (magic 0x64526D44)", "field", "linux:drivers/md/dm-raid.c:1954"),
    ("md_bitmap_superblock", "", "the write-intent bitmap of LV L: after the dm-raid superblock in the rmeta sub-LV (magic 0x6d746962)", "field", "linux:drivers/md/md-bitmap.h:10"),
    ("integrity_superblock", "", "the superblock of the integrity image of LV L: sector 0 of the integrity metadata (magic integrt)", "field", "linux:drivers/md/dm-integrity.c:62"),
    ("snapshot_exception_store", "", "the exception store of the snapshot LV L: chunk 0 header, then exception areas of the cow sub-LV", "field", "linux:drivers/md/dm-snap-persistent.c"),
    # added by repair/elaborate-lint-4
    ("log_header_disk", "16", "the disk header of the mirror log of LV L: start of the log device (magic, version, nr_regions)", "field", "linux:drivers/md/dm-log.c:203"),
    ("mirror_region_bitmap", "", "the clean region bitmap of the mirror log of LV L: after the log_header_disk, at byte 1024 (LOG_OFFSET 2 sectors) of the log device, one bit per region", "field", "linux:drivers/md/dm-log.c:201"),
    ("integrity_journal_section", "", "journal section n of the integrity image of LV L: after the superblock, journal_sections sections of journal_section_sectors sectors", "field", "linux:drivers/md/dm-integrity.c:102"),
    ("integrity_journal_entry", "", "journal entry j of journal section n of the integrity image of LV L: in the entries area of the section's journal_sector list, journal_entry_size bytes each (sector, then tag)", "field", "linux:drivers/md/dm-integrity.c:102"),
    ("integrity_journal_sector", "512", "sector s of journal section n of the integrity image of LV L: entries and mac bytes, last 8 bytes the commit_id", "field", "linux:drivers/md/dm-integrity.c:131"),
    ("integrity_journal_commit_id", "8", "the last 8 bytes of each journal sector of journal section n of the integrity image of LV L (commit_id_t, little-endian)", "field", "linux:drivers/md/dm-integrity.c:99"),
    ("integrity_tag_area", "", "the tag area of the integrity image of LV L: after the journal, tag_size bytes per data sector, interleaved or in the metadata area per buffer", "field", "linux:drivers/md/dm-integrity.c:111"),
    ("snapshot_disk_header", "16", "the header of the exception store of the snapshot LV L: chunk 0 of the cow sub-LV (magic, valid, version, chunk_size)", "field", "linux:drivers/md/dm-snap-persistent.c:68"),
    ("snapshot_disk_exception", "16", "exception i of an exception area of the snapshot LV L: in a chunk of the cow sub-LV after chunk 0, 16 bytes each (old_chunk, new_chunk)", "field", "linux:drivers/md/dm-snap-persistent.c:87"),
    ("snapshot_exception_area", "", "exception area a of the snapshot LV L: one chunk of the cow sub-LV, followed by the chunks its exceptions point to", "field", "linux:drivers/md/dm-snap-persistent.c:66"),
    ("dm_array_block", "", "an array block of the metadata of LV L: the metadata block named by a dm-array btree leaf value, 24-byte header (csum, max_entries, nr_entries, value_size, blocknr) then the values", "field", "linux:drivers/md/persistent-data/dm-array.c:24"),
    ("dm_bitset_block", "", "a bitset block of the metadata of LV L: a dm-array block whose values are 64-bit words, bit i in word i/64", "field", "linux:drivers/md/persistent-data/dm-bitset.c:148"),
    ("cache_mapping_entry", "8", "mapping entry c of the metadata of LV L: value c of the dm-array at mapping_root of the cache superblock (le64: oblock << 16 | flags)", "field", "linux:drivers/md/dm-cache-metadata.c:734"),
    ("cache_hint_entry", "", "hint entry c of the metadata of LV L: value c of the dm-array at hint_root of the cache superblock, policy_hint_size bytes", "field", "linux:drivers/md/dm-cache-metadata.c:302"),
    ("cache_dirty_bitset", "", "the dirty bitset of the metadata of LV L: the dm-bitset at dirty_root of the cache superblock, one bit per cache block", "field", "linux:drivers/md/dm-cache-metadata.c:155"),
    ("cache_discard_bitset", "", "the discard bitset of the metadata of LV L: the dm-bitset at discard_root of the cache superblock, one bit per discard block", "field", "linux:drivers/md/dm-cache-metadata.c:116"),
    ("wc_memory_entry", "16", "entry i of the entry array of the cache of LV L: after the writecache superblock, 16 bytes each (original_sector, seq_count with the 48-bit seq and 16-bit hint)", "field", "linux:drivers/md/dm-writecache.c:61"),
    ("md_bitmap_bits", "", "the bit array of the write-intent bitmap of LV L: after the 256-byte md_bitmap_superblock, one bit per chunk", "field", "linux:drivers/md/md-bitmap.h:37"),
]


def rows(p):
    with open(p, newline="", encoding="utf-8") as f:
        r = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        head = next(r)
        return [dict(zip(head, x)) for x in r if x]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", default=".corpus-work/lvm/lists")
    ap.add_argument("--out", default="locators.tsv")
    a = ap.parse_args()
    od = Path(a.lists) / "on-disk"
    out = []
    for r in rows(od / "struct-fields.tsv"):
        if r["group"] != "(sizeof)":
            continue
        n = r["item"]
        if n not in FIXED:
            sys.exit(f"no locator for struct {n}")
        loc, kind = FIXED[n]
        out.append((n, r["value"].split(":")[-1], loc, kind, r["ref"]))
    for r in rows(od / "vdo-layout.tsv"):
        if r["group"] != "(sizeof)":
            continue
        n = r["item"]
        loc, kind = VDO_SPECIAL.get(n, (f"{VDOC} ({n})", "field"))
        out.append((n, r["value"].split(":")[-1], loc, kind, r["ref"]))
    out.extend(EXTRA)
    names = [o[0] for o in out]
    if len(names) != len(set(names)):
        sys.exit("duplicate structure")
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        f.write("structure\tsize\tlocator\tkind\tpointer\n")
        for o in out:
            f.write("\t".join(o) + "\n")
    if len(Path(a.out).read_text(encoding="utf-8").splitlines()) - 1 != len(out):
        sys.exit("self-check failed")
    nk = {}
    for o in out:
        nk[o[3]] = nk.get(o[3], 0) + 1
    print(f"locators {len(out)} {nk}")


main()
