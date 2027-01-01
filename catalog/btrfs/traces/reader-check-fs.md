# Reader trace: btrfs check (btrfs-progs v7.3) on inodes, file extents and subvolume roots

Pointers are `btrfs-progs:` v7.3, `check/` unless a path is given. All read from source, nothing run: verdicts are what the code implies
(rules.md section 3). Every edit is assumed to recompute the tree block checksum. Original mode unless "lowmem". Directory entries, names
and link counts of directories: `reader-check-dir.md`. Exit status path, message form `root R inode I errors X, <words>`, and the skipped
tree-checker: `reader-check-dir.md` "check: how an inconsistency reaches the exit status" and "check: tree-checker rules are not applied by
btrfs check". Verdict words below: clean, fixed, problem left (run 1 exit 1 in the last two).

## check: phase order and what a failure hides [BTRFS-INODE BTRFS-FILE BTRFS-SUBVOL]

- [1/8] log, [2/8] root items, [3/8] extents, [4/8] free space, [5/8] fs roots, [6/8] csums, [7/8] root refs, [8/8] qgroups (main.c:11146-11355).
- An fs-roots failure jumps to the end: csums and root refs are not checked in that run (main.c:11243-11250).
- The extents phase reports data backref mismatches too: an edit of disk_bytenr, disk_num_bytes or offset usually also fails [3/8] (main.c:4212-4240; its per-field outcomes: unobserved).

## check: inode item bits and their repair [BTRFS-INODE BTRFS-INV-INODE]

Set in `process_inode_item` (main.c:924), `maybe_free_inode_rec` (main.c:837), `check_inode_recs` (main.c:3200). Words: main.c:600.
`try_repair_inode` (main.c:3133) acts only on the "fixed" rows; any other bit stays.

| Condition | Words (bit) | --repair | Verdict |
|---|---|---|---|
| mode type not one of 7, or bits above 0177777 | invalid inode mode bit 0N (0x80000) | mode detected from items and names (main.c:3055) | fixed (detected type: unobserved) |
| generation or transid > super generation + 1 | invalid inode generation or transid (0x100000) | both set to the new transid (main.c:3097) | fixed |
| symlink with IMMUTABLE or APPEND | odd inode flags (0x10000) | none | problem left |
| directory nlink >= 2 (not 256) | directory has invalid nlink N (0x200000), plus link count wrong | nlink rebuilt; the invalid-nlink bit is not cleared in run 2 | fixed (inferred) |
| subvolume top directory (256) nlink != 1 or an entry naming it | root dir: errors printed by `check_root_dir` (main.c:2092); nlink 2 gives invalid nlink | nlink 2: none | problem left; other forms unobserved |
| nlink differs from the names found (non-directory) | link count wrong (0x2000) | names unlinked and re-added; no name left: moved to `lost+found` (main.c:2645) | fixed |
| items or names but no inode item | no inode item (0x1) | inode rebuilt, mode 0700, type from names or extents (main.c:2758) | fixed (inferred) |
| objectid -12 (`inode_cache` inode, BTRFS-VAL-INODE-015) | deprecated free inode cache (0x800000); hint `btrfs rescue clear-ino-cache` (main.c:11246) | link count repaired, into lost+found (seen 2026-12-28 on an edited image without the extents) | fixed |

- Not checked: unknown flag bits (either half), item size other than 160, times (any value, nanoseconds >= 1e9), reserved, block_group,
  rdev, uid/gid, mode permission bits, compress/nocompress flags against extents, BTRFS_INODE_READONLY, inode numbers above 2^32
  (main.c:924-979): clean.
- Directory `nbytes` is not checked (only REG and LNK, main.c:837).

## check: orphan items and link count 0 [BTRFS-INODE]

- nlink 0 sets "no orphan item" (0x2), cleared when `(ORPHAN, ORPHAN_ITEM, ino)` exists (main.c:907 `check_orphan_item`, 3200). With the item: clean, nbytes not compared.
- nlink 0 without the item: repair adds it (main.c:2182): fixed.
- Orphan items are otherwise skipped (main.c:1854): an item for an inode with links (BTRFS-VAL-VERITY-002) or with no inode: clean, and repair leaves it.
- A nlink 0 directory's entries are ignored (main.c:1483 `process_dir_item`).
- lowmem: "root R INODE[I] is orphan item" when nlink 0 without the item (mode-lowmem.c:2901).

## check: nbytes [BTRFS-INODE BTRFS-FILE BTRFS-INV-FILE]

- REG and LNK with nlink > 0: `nbytes` must equal inline `ram_bytes` (unrounded) plus `num_bytes` of every item with disk_bytenr > 0, prealloc
  included; explicit holes count 0 (main.c:1721 `process_file_extent`, 837). "nbytes wrong" (0x400). Repair sets the sum (main.c:2196): fixed.
- mkfs `--rootdir` symlink (ram_bytes = nbytes = size + 1): clean.
- Size against nbytes or against inline data is not compared (size shorter or longer than the data: clean, but see holes).
- lowmem: "root R INODE[I] nbytes N not equal to extent_size M" (mode-lowmem.c:2916).

## check: file extent holes [BTRFS-FILE]

- Volume with NO_HOLES: gaps are never reported (main.c:837; flag read at main.c:11231).
- Without it, nlink > 0 and size > 0: first item not at 0, a gap below size, or items ending (rounded up to sector) below size gives
  "file extent discount" (0x100) plus `Found file extent holes:` / `start: S, len: L`. Repair punches hole items (main.c:2823): fixed.
- Items past size (prealloc beyond size), no-hole gaps beyond size: clean.
- lowmem: "gap exists, expected: EXTENT_DATA[...]" (mode-lowmem.c:2095 `check_file_extent`), and "size N should have a file extent hole" (mode-lowmem.c:2930).

## check: file extent overlap, type and fields [BTRFS-INV-FILE BTRFS-INV-COMP]

- Key offset below the previous item's end: "file extent overlap" (0x80), not repaired: problem left (main.c:1721).
- "bad file extent" (0x40), none repaired (main.c:1721): type >= 3; num_bytes 0 or unaligned; offset + num_bytes > ram_bytes (also uncompressed with
  small ram_bytes); prealloc with compression or other encoding; compressed extent on a NODATASUM inode; empty inline (ram_bytes 0); any extent on a
  directory, device, FIFO or socket (BTRFS-DMG-INODE-018; directory also "odd file extent", 0x20). Problem left.
- A data extent whose start is unaligned is recorded in [3/8] ("unaligned extent rec on [..]", main.c:8435) and --repair deletes the file
  extent item (main.c:3026); resulting hole handling and run 3: unobserved.
- Not read by check: compression value 4 or more, encryption byte (except inline limits), a key offset that is unaligned by itself (only through
  overlap or hole), inline extent at key offset other than 0 (only through overlap or hole), key offset + num_bytes overflow (unobserved),
  compressed stream content, LZO framing, zstd window: never decompressed. BTRFS-CHK-EXTENT-017/BTRFS-GRD-COMPRESS-013/BTRFS-DMG-COMPRESS-014/BTRFS-INV-COMP-005 and compressed stream forms: clean
  unless the data checksum is wrong.
- Item size not 53 or under 21 bytes: tree-checker skipped; what `process_file_extent` then reads is out of the item: unobserved.
- Reflinked, shared and partly used extents are legal; no file-level test.

## check: inline extent limits [BTRFS-FILE BTRFS-COMP BTRFS-INV-FILE]

(main.c:1721; lowmem mode-lowmem.c:2010 `check_file_extent_inline`, same limits.) L = min(sector - 1, leaf maximum) = 4095 on 4 KiB sectors.

- Uncompressed: ram_bytes > L gives "inline file extent too large" (0x8000): problem left (4096 included).
- Uncompressed: item size - 21 != ram_bytes gives "invalid inline ram bytes" (0x20000); repair sets ram_bytes to item length (main.c:2863).
  But run 2 also computed the nbytes sum from the old ram_bytes: repair_inode_nbytes runs first (main.c:3184-3187). If nbytes was correct,
  run 2 writes the bad sum into nbytes; if nbytes equalled the bad ram_bytes, nothing resets it. Either way run 3 reports nbytes wrong:
  problem left (inferred).
- Compressed: stored length > L, or ram_bytes > sector size, gives "too large"; ram_bytes = 4096 is accepted.
- lowmem repairs ram_bytes in the file walk (mode-lowmem.c:1947); nbytes follows there, run 3 unobserved.

## check: symlinks [BTRFS-SYMLINK BTRFS-INV-SYMLINK]

- Regular or prealloc extent on a symlink: "inline file extent too large" (main.c:1721): problem left (ntfs2btrfs/WinBtrfs long targets, BTRFS-DMG-SYMLINK-007).
  lowmem: "should not have regular/prealloc file extent" (mode-lowmem.c:2095).
- Compressed inline target: allowed within the inline limits.
- No extent item: nbytes 0 matches; NO_HOLES: clean. Without NO_HOLES and size > 0: hole discount; repair inserts a hole item, which on a symlink
  is a regular extent: problem left (inferred). Size larger than the inline data within one sector: clean.
- Target content, NUL, length over 4095 (beyond the inline limit), mode of the link: not checked.

## check: extended attributes [BTRFS-XATTR BTRFS-INV-XATTR]

(main.c:1580 `process_xattr_item`.)

- Only `name_len > 255`: "inode I has overlong xattr name ..." and "invalid xattr" (0x400000), not repaired: problem left (BTRFS-DMG-XATTR-012).
- Not checked: key offset against the name hash ((a dropped record)), ACL content (BTRFS-CHK-XATTR-010), data_len or name_len (<= 255) running past the item
  (BTRFS-GRD-XATTR-011; loop just ends, clean expected), duplicates, collisions, empty values, location key, type byte.
- lowmem: no xattr check read (mode-lowmem.c:2830 skips the key): unobserved.

## check: verity [BTRFS-VERITY BTRFS-INV-VERITY]

- VERITY_DESC and VERITY_MERKLE items are skipped by both modes (main.c:1911, mode-lowmem.c:2831): descriptor bytes, reserved bytes, Merkle tree,
  RO_VERITY flag and the interrupted-enable orphan item are never checked: clean.

## check: data checksums, missing or surplus [BTRFS-INODE BTRFS-FILE]

Per extent item (main.c:1721; lowmem mode-lowmem.c:2095), csum range = disk_bytenr+offset for num_bytes, or whole disk extent when compressed.

- Regular extent, inode without NODATASUM, csum entry (partly) absent: "some csum missing" (0x1000); compressed likewise. Not repaired: problem left.
  lowmem: "csum missing, have: X, expected: Y".
- NODATASUM inode with csum entries: "odd csum item" (0x800): problem left. Prealloc item with csum for a range no regular item covers: same
  (main.c:1721; mode-common.c:192 `check_prealloc_extent_written`).
- A wrong, short or missing csum hole over a prealloc or explicit hole: nothing to check.

## check: data checksum values and the csum tree [BTRFS-FILE BTRFS-COMP]

- Only with `--check-data-csum`, only if [5/8] passed. Every copy is read: `mirror M bytenr B csum F expected csum W`, `errors found in csum tree`, exit 1;
  never repaired: problem left (main.c:5943 `check_extent_csums`, 6162 `check_csum_root`; RAID5/6: rules.md section 3). Compressed data is checked as stored.
- Also: "csum overlap", "csum too large", "csum exists for A-B but there is no extent record" (main.c:6162). The last contiguous run of csum
  items is never tested for an extent record.

## check: root items [BTRFS-SUBVOL BTRFS-INV-SUBVOL]

- [2/8] compares each root item's bytenr, level, generation with the tree block found through the extent tree (main.c:10472, 10560
  `repair_root_items`): "root item for root R, current bytenr ...", "Found N roots with an outdated root item.", exit 1; --repair rewrites: fixed.
  Item generation newer than the block: "root R has a root item with a more recent gen"; repair stops there (main.c:11170-11195).
- Item generation > super generation + 1: "invalid generation for root R, have G expect (0, S]"; repair re-COWs the root (main.c:3804).
- Not read: item size (239 or 439 or other), generation_v2, UUIDs, times, received fields, flags (read-only, dead), inode embedded in the item,
  missing INODE_ROOT_ITEM_INIT: clean (no test in check/; loads `sizeof` bytes whatever the item size, kernel-shared/disk-io.c:647).
- Top directory 256 with no inode item: if any item or `..` reference of 256 remains, "no inode item" from `check_root_dir`, not rebuilt in run 2
  (try_repair_inode runs before the bit is set, main.c:3200): problem left (inferred). If 256 has no items at all: only "root R root dir 256
  not found", no error counted; --repair recreates it ("missing its root dir, recreating") (main.c:3200). lowmem checks 256 first and repairs
  item and `..` ref (mode-lowmem.c:5426, 5502 `check_fs_first_inode`).

## check: deleted subvolumes [BTRFS-SUBVOL]

- refs 0 root item: no inode checks of its items (main.c:1854, 3200); a drop_progress key starts the walk there (main.c:3804). With orphan item
  `(ORPHAN, ORPHAN_ITEM, id)` in the root tree: clean.
- refs 0, root item present, no orphan item: "fs tree N missing orphan item"; repair adds it (main.c:3549 `check_root_refs`,
  mode-common.c:1676 `repair_subvol_orphan_item`): fixed. lowmem: "missing orphan item for root N" (mode-lowmem.c:5604), also repaired.
- A directory entry in a snapshot for a removed or moved-away child (BTRFS-VAL-SUBVOL-008, BTRFS-VAL-SUBVOL-009), with no root ref under this root: entry ignored when the
  child has a back reference elsewhere (main.c:1372 `is_child_root`), else kept but unreachable: clean.

## check: root references and entry targets [BTRFS-SUBVOL BTRFS-INV-SUBVOL]

(Original: [7/8], main.c:3549 `check_root_refs`; a subvolume's refs = entries (DIR_ITEM) that have a ROOT_REF. None of these is repaired: problem left.)

| Break | Output |
|---|---|
| entry and refs present, root item missing (INV-005) | "fs tree N refs mismatch found 1 expect 0" |
| ROOT_BACKREF without ROOT_REF, or entry missing with both refs, or ref and backref agree but differ from the entry | "fs tree N refs mismatch found 0 expect 1" |
| ROOT_REF without ROOT_BACKREF, or the backref differing in dirid or name | "fs tree N refs 1" + "unresolved ref root R dir D index I ... , no root backref" |
| sequence differs between ref, backref, DIR_INDEX | "..., index mismatch" |
| name_len > 255 in a root ref | "..., name too long" (main.c:3672 `process_root_ref`) |
| name_len differing from item size - 18, within 255 | not tested |
| loop of subvolumes detached from 5 (INV-007) | clean: cycles not detected (comment at main.c:3566) |
| entry location ROOT_ITEM naming 0, 5 or an internal tree (INV-004) | clean (inferred: no ROOT_REF, so never reachable) |

- ROOT_ITEM missing for a referenced root also shows in [3/8] as unreferenced tree blocks if the tree still exists: unobserved.
- lowmem (no [7/8]): compares only ref with backref: "ROOT_REF[a b] couldn't find relative ref", "... mismatch relative ref" (mode-lowmem.c:5682
  `check_root_ref`); refs count against entries: not read.

## check: default entry and UUID tree [BTRFS-SUBVOL BTRFS-INV-SUBVOL]

- The root tree directory (objectid 6) is not walked (only fs roots, main.c:3990): a `default` entry that is missing or names a dead or absent
  subvolume (INV-008, BTRFS-VAL-SUBVOL-017): clean.
- The UUID tree is only walked as a tree (extents phase); its items are never read or compared with root items: size not a multiple of 8
  (INV-001), missing, stale or wrong entries: clean (no UUID tree code under check/).

## check: log tree [BTRFS-INODE]

- With `log_root`: [1/8] only tests that logged data extents have csums ("csum missing in log (root R inode I ...)", main.c:10117 `check_log_root`,
  10254). Logged inodes are not checked. --repair first asks "repair mode will force to clear out log tree" and zeroes it (main.c:11045).
