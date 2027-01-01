#!/usr/bin/env python3
"""Build lists/invariant/copies-checksums.tsv.
Run: python -I copies-checksums.py <source_root> <repo_root> [--out <file>] [--lists-dir <dir>]
  --lists-dir  folder holding on-disk/ (default: <repo_root>/.corpus-work/lvm/lists; relative paths resolve from repo_root)
  --out        output file (default: <lists-dir>/invariant/copies-checksums.tsv); the inputs are never taken from --out.
Needs: on-disk anchor lists (struct-fields.tsv, vdo-layout.tsv) and source trees under source_root.
Exits non-zero if a source pattern is not found. Self-check recounts rows by group from the output."""
import sys, os, re, csv
args = sys.argv[1:]
opts = {}
pos = []
i = 0
while i < len(args):
    if args[i] in ("--out", "--lists-dir"):
        if i + 1 >= len(args):
            sys.exit(f"usage: missing value for {args[i]}")
        opts[args[i]] = args[i + 1]
        i += 2
    else:
        pos.append(args[i])
        i += 1
if len(pos) != 2:
    sys.exit("usage: copies-checksums.py <source_root> <repo_root> [--out <file>] [--lists-dir <dir>]")
src, repo = pos
lists = opts.get("--lists-dir", ".corpus-work/lvm/lists")
if not os.path.isabs(lists):
    lists = os.path.join(repo, lists)
od = os.path.join(lists, "on-disk")
out = opts.get("--out", os.path.join(lists, "invariant", "copies-checksums.tsv"))
TREE = {"lvm2": "lvm2/v2_03_44", "linux": "linux/v7.3", "tpt": "thin-provisioning-tools/v1.3.5"}
rows = []


def add(item, group, value, ref, how, notes=""):
    rows.append([item, group, value, f"{item}|{group}|{value}", ref, how, notes])


CK = re.compile(r"csum|crc|checksum", re.I)
RS = re.compile(r"reserved|pad|unused|zero_pading", re.I)
for fn in ("struct-fields.tsv", "vdo-layout.tsv"):
    with open(os.path.join(od, fn), encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            fld = r["group"]
            if fld == "(sizeof)":
                continue
            g = "checksum-field" if CK.search(fld) else "reserved-field" if RS.search(fld) else None
            if g:
                add(r["item"], g, f"{fld}@{r['value']}", r["ref"], "anchor-list", f"from {fn}")


def find(tree, path, pat):
    p = os.path.join(src, TREE[tree], path)
    with open(p, encoding="utf-8", errors="replace") as f:
        for i, l in enumerate(f, 1):
            if re.search(pat, l):
                return f"{tree}:{path}:{i}"
    sys.exit(f"pattern not found: {path} {pat}")


D = "drivers/md/"
S = [
 ("mda_header", "checksum-scope", "checksum_xl over bytes 4..511 (magic .. MDA_HEADER_SIZE)", "lvm2", "lib/format_text/format-text.c", r"mdah->checksum_xl != htole32", "crc32 INITIAL_CRC; checked on read, recomputed on write"),
 ("raw_locn", "checksum-scope", "checksum over the text metadata (size bytes at offset, ring-wrapped)", "lvm2", "lib/format_text/format-text.c", r"calc_crc,", "mismatch rejects that mda copy"),
 ("label_header", "checksum-scope", "crc_xl over bytes 20..511 of the label sector", "lvm2", "lib/label/label.c", r"calc_crc", "label in sectors 0-3; recomputed on write"),
 ("pv_header", "redundant-copy", "up to two mdas per PV (disk_areas_xl); mda1 at start, mda2 usually at end of PV", "lvm2", "lib/format_text/format-text.c", r"_read_mda_header_and_metadata|read_metadata_location", "each mda holds own header and text; reader uses a valid one"),
 ("metadata", "redundant-copy", "text metadata repeated in every PV mda of the VG", "lvm2", "lib/format_text/format-text.c", r"_vg_write_raw|vg_write_raw", "mda with older seqno or bad checksum is ignored and rewritten (vgck, pvck)"),
 ("raw_locn", "redundant-copy", "rlocn[0] current metadata, rlocn[1] precommitted slot", "lvm2", "lib/format_text/layout.h", r"struct raw_locn", "RAW_LOCN_IGNORED flag"),
 ("thin_disk_superblock", "checksum-scope", "crc32c of bytes 4..4095 xor salt SUPERBLOCK_CSUM_XOR", "linux", D + "dm-thin-metadata.c", r"SUPERBLOCK_CSUM_XOR", "block 0 of thin metadata"),
 ("node_header", "checksum-scope", "btree node csum, salt BTREE_CSUM_XOR", "linux", D + "persistent-data/dm-btree-spine.c", r"BTREE_CSUM_XOR", "every btree node block"),
 ("disk_bitmap_header", "checksum-scope", "space map bitmap block csum, salt BITMAP_CSUM_XOR", "linux", D + "persistent-data/dm-space-map-common.c", r"BITMAP_CSUM_XOR", ""),
 ("disk_metadata_index", "checksum-scope", "space map index block csum, salt INDEX_CSUM_XOR", "linux", D + "persistent-data/dm-space-map-common.c", r"INDEX_CSUM_XOR", ""),
 ("array_block", "checksum-scope", "array block csum, salt CSUM_XOR 595846735", "linux", D + "persistent-data/dm-array.c", r"define CSUM_XOR", "dm-cache mapping/dirty arrays"),
 ("cache_disk_superblock", "checksum-scope", "csum over flags..end of block, salt SUPERBLOCK_CSUM_XOR", "linux", D + "dm-cache-metadata.c", r"SUPERBLOCK_CSUM_XOR", ""),
 ("disk_sm_root", "redundant-copy", "space-map roots (data and metadata) embedded in the thin superblock; protected by the superblock csum only", "linux", D + "dm-thin-metadata.c", r"metadata_space_map_root", ""),
 ("mdp_superblock_1", "checksum-scope", "sb_csum: folded 32-bit sum over 256+max_dev*2 bytes, sb_csum zeroed", "linux", D + "md.c", r"calc_sb_1_csum", "md v1.x superblock in every rmeta"),
 ("mdp_superblock_1", "redundant-copy", "one md superblock per rmeta device (one per RAID leg)", "linux", D + "dm-raid.c", r"super_load|super_validate", "legs compared by events and state; stale leg resynced"),
 ("mdp_superblock_s", "checksum-scope", "sb_csum of v0.90 superblock", "linux", D + "md.c", r"calc_sb_csum", ""),
 ("bitmap_super_s", "checksum-scope", "write-intent bitmap superblock has no checksum; magic and version only", "linux", D + "md-bitmap.c", r"BITMAP_MAGIC", "recorded to state that no csum exists"),
 ("superblock", "checksum-scope", "dm-integrity superblock: magic and version, no csum field", "linux", D + "dm-integrity.c", r"SB_MAGIC", ""),
 ("journal_sector", "checksum-scope", "journal section sector mac/crc (journal_mac or crc over section)", "linux", D + "dm-integrity.c", r"section_mac|journal_mac", ""),
 ("integrity_tag", "checksum-scope", "per-sector tag (internal_hash or crc32c) in the interleaved tag area", "linux", D + "dm-integrity.c", r"integrity_sector_checksum", "tag size from superblock tag_size"),
 ("wc_memory_superblock", "checksum-scope", "writecache superblock: magic and version, no checksum; entries validated by seq_count", "linux", D + "dm-writecache.c", r"MEMORY_SUPERBLOCK_MAGIC", ""),
 ("volume_geometry", "checksum-scope", "VDO geometry block crc32 after encoded fields", "linux", D + "dm-vdo/encodings.c", r"vdo_crc32\(buffer, offset\)", "geometry in block 0"),
 ("super_block", "checksum-scope", "VDO super block crc32 over encoded header and components", "linux", D + "dm-vdo/encodings.c", r"vdo_crc32", ""),
 ("super_block", "redundant-copy", "VDO geometry block vs super block: nonce/uuid and layout cross-checked", "linux", D + "dm-vdo/encodings.c", r"vdo_parse_geometry_block|vdo_decode_super_block", ""),
 ("recovery_block_header", "checksum-scope", "VDO recovery journal block uses check_byte and recovery_count, no crc", "linux", D + "dm-vdo/encodings.h", r"check_byte", ""),
 ("slab_journal_block_header", "checksum-scope", "VDO slab journal block header check_byte and nonce, no crc", "linux", D + "dm-vdo/encodings.h", r"check_byte", ""),
 ("uds_index", "checksum-scope", "UDS index layout/volume page checksums and nonce", "linux", D + "dm-vdo/indexer/index-layout.c", r"crc|checksum|nonce", "mismatch: index rebuilt"),
 ("btree_node", "checksum-scope", "thin-provisioning-tools verifies node csum: crc32c(buf[4..]) ^ 0xffffffff", "tpt", "src/checksum.rs", r"fn checksum", "checker side"),
 ("log_header_disk", "checksum-scope", "snapshot exception store header: magic, no csum", "linux", D + "dm-snap-persistent.c", r"SNAP_MAGIC", ""),
]
for item, group, value, tree, path, pat, notes in S:
    add(item, group, value, find(tree, path, pat), "grep", notes)
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
with open(out, "w", encoding="utf-8", newline="") as f:
    f.write("item\tgroup\tvalue\tkey\tref\thow\tnotes\n")
    for r in rows:
        f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
n = {}
for l in open(out, encoding="utf-8").read().splitlines()[1:]:
    c = l.split("\t")
    assert len(c) == 7 and c[4]
    n[c[1]] = n.get(c[1], 0) + 1
assert sum(n.values()) == len(rows)
print(len(rows), "rows", n)
