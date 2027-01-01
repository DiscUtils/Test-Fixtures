# Reader trace: `btrfs check` on super block, trees, checksums, extents, free space, quota, log (btrfs-progs v7.3)

Read from source, nothing run. `P:` = `btrfs-progs:`; `main.c` = P:check/main.c, `disk-io.c` = P:kernel-shared/disk-io.c. Original mode; lowmem differences at the end. "clean" = run 1 exit 0; "aborted" = no `found ... bytes used` line. **(inf)** = follows from the lines, not confirmed. Not repeated: chunk, device, mirror, block-group-usage and data-mirror checks (`reader-check-chunk.md`); exit status and tree-checker item rules (`reader-check-dir.md`).

Phase order (main.c:11044-11360): open, early critical roots, log prompt (repair), `[1/8]` log, `[2/8]` root items, `[3/8]` extents, super size, `[4/8]` free space, `[5/8]` fs roots, `[6/8]` csums, `[7/8]` root refs, recow, `[8/8]` quota. A failure in `[5/8]` or `[7/8]` jumps to the verdict line, skipping what follows.

## check: super block validation [BTRFS-SB BTRFS-INV-SB]

- Only the primary (64 KiB) of the given device is read; copies 1 and 2 are never a fallback (`-s N` selects one) (disk-io.c:1981 btrfs_read_dev_super; main.c:10840-10850). A primary that fails gives `No valid btrfs found` / `cannot open file system`: aborted; `--repair` the same (`btrfs rescue super-recover` is the tool).
- Refusals (disk-io.c:1809-1963 btrfs_check_super; all aborted):
  - stored `bytenr` not 65536: skipped silently (disk-io.c:2008-2012); magic all zero on the primary: stop (disk-io.c:2014).
  - csum type >= number of types: `unsupported checksum algorithm N`; csum: `superblock checksum mismatch: wanted .. found ..`.
  - `tree_root|chunk_root|log_root level too big`; `.. block unaligned` (4096, not sectorsize); `nodesize too small|unaligned` (< 4096 or not a multiple of 4096; power of two not tested); `invalid sectorsize` (not power of two, outside 4096..65536); `invalid total_bytes 0`; `invalid bytes_used` (< 6 nodes); `invalid stripesize`; `dev_item UUID does not match fsid`; device count and sys array (chunk trace).
- Magic: a non-zero wrong magic with a **recomputed** csum is not rejected by btrfs_check_super (only the temporary mkfs magic is) **(inf; the device-scan path may differ, run it)**. With a stale csum it is refused by the csum.
- Sector size 64 KiB: no page-size condition in userspace.

## check: feature bits and super flags [BTRFS-SB]

- Unknown incompat bit: `couldn't open because of unsupported option features`, aborted (disk-io.c:930-942 btrfs_check_fs_compatibility, called at 1651).
- Unknown compat_ro bit: read-only open goes on (run 1 clean); a writable open refuses `couldn't open RDWR because of unsupported option features` (disk-io.c:953-964), so `--repair` aborts. compat bits: not looked at.
- Missing MIXED_BACKREF is set in memory (disk-io.c:944-948).
- Flags: only `CHANGING_FSID` refuses (`Filesystem UUID change in progress`, disk-io.c:1632). `CHANGING_BG_TREE` additionally loads the block group tree (disk-io.c:1278). No test of `CHANGING_DATA_CSUM`/`CHANGING_META_CSUM`, `ERROR`, `SEEDING` in check or the open: check proceeds **(inf; a half-converted csum volume then fails on whichever blocks have the other type)**. `METADUMP` skips data verification.
- Geometry: `total_bytes` is compared with the sum of the **dev items'** total_bytes, not the image size: smaller prints `super total bytes .. smaller than real device(s) size`, exit 1; other difference is a warning only (main.c:8784-8830 is_super_size_valid). So BTRFS-VAL-SUPER-004 (image larger than the filesystem) is clean.
- Backup roots are not read unless `-b` is given (disk-io.c:1198-1225). Stale or odd values in them: clean.

## check: root pointers and opening the trees [BTRFS-SB BTRFS-TREE]

- Root tree read with the super's level and generation; failure `Couldn't read tree root`: aborted (disk-io.c:1225-1240). Wrong level or address: fails. Wrong generation only: the block is accepted (ALLOW_TRANSID_MISMATCH), queued for recow: `transid errors in file system`, exit 1; `--repair` recows it (main.c:11300-11357) (chunk trace, tree block reads). `--tree-root`/`--chunk-root` name another block. Chunk root: chunk trace.
- Extent, csum, free-space-tree roots unreadable or without ROOT_ITEM: run 1 cannot open (disk-io.c:1030-1110 load_global_roots_objectid; partial open only with `--repair`, then `global root [..] not uptodate` or `found N .. roots, expected M`, main.c:10657 check_global_roots_uptodate) **(inf)**.
- Block group tree unreadable: `couldn't load block group tree`, abort. Device tree: chunk trace. UUID tree and quota tree load failures are ignored at open (quota then "not enabled") (disk-io.c:1300-1325); their blocks are still walked by `[3/8]` through the root item.
- Top-level ROOT_ITEM (5) missing or unreadable: open fails (disk-io.c:1361-1368) (BTRFS-INV-TREE-011): aborted.
- Root tree items of types check does not know, DIR_ITEMs, root refs: no complaint. Dev stats, UUID and balance item **contents** are not checked at all: clean.
- `--repair` refuses to start on a reloc tree or running replace (chunk trace).

## check: tree blocks, levels, keys and item order [BTRFS-TREE BTRFS-INV-TREE]

- Read-time checks (bytenr, level, nritems, fsid, csum, parent generation) over all copies: chunk trace "tree block reads over copies". All copies bad: the failing phase reports it. In `[5/8]` the block is recorded corrupt and the root walk returns -EIO: `errors found in fs roots` (main.c:1926-2070 walk_down_tree). `--repair` (main.c:3726 repair_btree) removes the pointer to the block, losing what it held. Csum tree leaf in `[6/8]`: `Error going to next leaf`, and the walk stops; whether err is set is **unobserved**.
- Child checks in `[5/8]`: `Wrong key of child node/leaf`, `Wrong block of child node/leaf`, `Wrong generation of child node/leaf` (P:check/mode-common.c:554 check_child_node): exit 1.
- Leaf rules in all walks (P:kernel-shared/tree-checker.c:1898-2062 __btrfs_check_leaf): level 0, strictly ascending keys (`bad key order`), item ends contiguous (`unexpected item end`), inside the leaf, no overlap with headers. Node: level, nritems, blockptr, key order (tree-checker.c:2076-2126). `[3/8]` prints `bad block N` (main.c:4784 check_block): exit 1.
- `--repair` fixes only bad key order and bad item offsets (main.c:4709 try_to_fix_bad_block, fix_key_order 4579, fix_item_offset 4641), then rescans; any other status stays. Run 3 clean expected for one swapped key pair **(inf)**.
- Empty leaf: check opens with SKIP_LEAF_ITEM_CHECKS, so `nritems 0` returns clean before the "must never be empty" rule (tree-checker.c:1920-1924). An emptied root or subvolume tree (BTRFS-INV-TREE-010) is found only through other checks (extent refs, missing root dir `root R root dir 256 not found`, main.c:3309) **(inf)**. An empty csum tree root is valid (BTRFS-VAL-TREE-002).
- Header owner: no direct comparison for non-empty blocks. A wrong owner surfaces in `[3/8]` as `owner ref check failed` / `backpointer mismatch` / `ref mismatch` (main.c:4413 check_owner_ref, 8385-8465) **(inf)**. Blocks shared with a snapshot (BTRFS-VAL-SUBVOL-007) and RELOC/WRITTEN flag bits (BTRFS-VAL-TREE-008) are valid.
- Unused bytes (BTRFS-VAL-TREE-003), zero-size items, blocks of different generations: not checked, clean. A block generation above super generation + 1 gives `invalid generation for extent`, exit 1, repaired by `--repair` (main.c:8395-8415).
- Unknown key type (BTRFS-VAL-TREE-009) in a **subvolume** leaf: `unknown key (o t f) found in leaf B`, `errors found in fs roots`, exit 1; `--repair` leaves it, problem left (main.c:1914-1920, 4101). In root, csum, extent or device tree leaves it is ignored: clean. Key types of a known kind in the wrong tree: `Invalid key type(..) found in root(..)` in `[3/8]` (main.c check_type_with_root, ~6405-6450).

## check: root items and root refs [BTRFS-TREE BTRFS-SUBVOL]

- `[2/8]`: `Found N roots with an outdated root item.`, exit 1; `--repair` rewrites them (main.c:11170-11192 repair_root_items).
- `[7/8]`: `fs tree R refs mismatch found A expect B`, `missing orphan item`, `unresolved ref root ..` (main.c:3549-3720 check_root_refs); detail in the dir trace "subvolume entries".
- Relocation tree root item with its key offset changed (BTRFS-INV-SPACE-004): reloc trees are walked as fs roots in `[5/8]` (main.c:4040-4050) and counted in `[3/8]`; which message appears is **unobserved**. A volume holding a reloc tree: `--repair` refuses to run.

## check: checksum tree and data checksums [BTRFS-CSUM BTRFS-INV-CSUM]

- Checksum of the super and tree blocks uses the super's `csum_type` for all four types; bytes after the digest are not compared (disk-io.c:1834-1847: only `csum_size` bytes).
- `[5/8]`, per regular file extent (main.c:1822-1850): fewer sums than the extent in a file without NODATASUM → `root R inode I errors .., some csum missing`; sums on a NODATASUM inode or on unwritten prealloc → `odd csum item` (main.c:880-895). Compressed extent: sums over the whole stored extent. Holes, inline data, prealloc unwritten: none expected. Exit 1, `errors found in fs roots`, `[6/8]` skipped. `--repair` has no fix for either flag: problem left.
- `[6/8]` (main.c:6162-6281 check_csum_root), run even without data verification:
  - overlapping items (BTRFS-INV-CSUM-004): `csum overlap, current bytenr=.. prev_end=..`;
  - item with more entries than a leaf allows: `csum too large`;
  - sums for a range with no extent: `csum exists for A-B but there is no extent record` (the last run of the tree is not tested by this loop, main.c:6255-6275);
  - each gives `errors found in csum tree`, exit 1. No repair: problem left.
  - Item size not a multiple of the width (BTRFS-GRD-CSUM-013): entries are `size / width`, remainder ignored; unaligned key offset (BTRFS-INV-CSUM-006): no direct test. Leaf item checks are off. Outcome only through the two messages above or `some csum missing` **(inf: may be clean)**.
- Data mismatch, mirrors, RAID5/6 behaviour: chunk trace "data checksums over copies". NODATASUM data is not verified.
- Item starting before the extent, split across leaves, partial extent references, one item per run: all valid.
- Unreadable csum tree root: see root pointers (`No valid csum tree found` when reached, main.c:6180).

## check: extent tree and block groups [BTRFS-SPACE BTRFS-INV-SPACE]

- `[3/8]` rebuilds references from all trees and compares (main.c:8306 check_extent_refs): `ref mismatch on [s l] extent item X, found Y`, `backpointer mismatch`, `owner ref check failed`, `metadata level mismatch`, `bad full backref`, `bad extent [..), type mismatch with chunk`, `bad metadata [..) crossing stripe boundary`, `unaligned extent rec`, `extent item B has multiple extent items`. Then `errors found in extent allocation tree or chunk allocation`, exit 1.
- `--repair`: rebuilds refs, flags and accounting (fixed expected); crossing-stripe and type-mismatch have no repair; a failed repair calls exit(1) (`failed to repair damaged filesystem, aborting`: aborted).
- Block group items against chunks and against `used`, super `bytes_used`: chunk trace.
- A healthy extent tree with inline, keyed, shared and skinny refs: clean (BTRFS-VAL-SPACE-001). `[3/8]` also reads every tree block, so a corrupt block in any tree with a root item shows here.

## check: free space tree [BTRFS-SPACE]

- `[4/8] checking free space tree`: per block group load_free_space_tree and compare with the extents (P:common/clear-cache.c:750 check_space_cache, 834 validate_free_space_cache); then orphan info items (clear-cache.c:383 check_free_space_tree).
- Messages: `free space info recorded N extents, counted M` (P:kernel-shared/free-space-tree.c:1350, 1437; BTRFS-INV-SPACE-002); `free space extent .. overlaps|is unmerged with previous ..`, `.. ends beyond end of block group`; `could not load free space tree`; `there is no free space entry for A-B`, `wanted offset`, `wanted bytes`, `There are still entries left in the space cache`, `cache appears valid but isn't B`; `Space key logical .. has no corresponding block group`; `Failed to find a space info key`. Exit 1.
- `--repair`: clears and recreates the whole tree (clear-cache.c:856-868): run 3 clean expected.
- Orphan info entries are tested only when the per-group pass succeeds.

## check: free space cache v1 [BTRFS-SPACE]

- Skipped with `cache and super generation don't match, space cache will be invalidated` when super `cache_generation` is neither 0 nor -1 and differs from `generation`: clean (clear-cache.c:841-850).
- Per group (P:kernel-shared/free-space-cache.c:286, 451 load_free_space_cache): inode generation differing from the header, bad crc (`btrfs: csum mismatch on free space cache`), duplicates → cache ignored, not an error (`failed to load free space cache for block group B` may print): clean. Total differing from the block group: `block group B has wrong amount of free space, ..`; error **only** when the cache has more free space than the group (`.. could leads to serious corruption`); less is clean.
- Total right but ranges wrong (BTRFS-INV-SPACE-005): verify pass messages as above plus `cache appears valid but isn't B`, exit 1.
- `--repair` has no v1 rewrite here (only the free space tree branch). Run 3: the repair commits, which may move `generation` past `cache_generation` and so skip the check (clean) **(unobserved)**. `rescue clear-space-cache v1` is the tool.

## check: quota groups [BTRFS-SPACE BTRFS-INV-SPACE]

- `[8/8]` when the quota tree loaded; else `skipped (not enabled on this FS)`. Accounting is recomputed from extent refs (P:check/qgroup-verify.c:1458 qgroup_verify).
- Difference in referenced or exclusive of any info item: `Counts for qgroup id: L/ID are different` with `our:`, `disk:`, `diff:` lines, exit 1 (qgroup-verify.c:1340-1400, 1438-1550; main.c:11325-11345). BTRFS-INV-SPACE-003.
- Status flag RESCAN or INCONSISTENT (read at qgroup-verify.c:911): differences are not counted as errors: clean (`Qgroup rescan is running, ..` or `Rescan hasn't been initialized, ..`).
- `--repair`: rewrites the info items and the status item (`Repair qgroup ..`, flags ON, +SIMPLE_MODE) (qgroup-verify.c:1665-1765): fixed.
- Simple quota uses per-extent owner accounting with `enable_gen`. Limits and relations are not validated beyond loading.
- Earlier `[5/8]` or `[7/8]` failure skips quota.

## check: log tree [BTRFS-LOG BTRFS-INV-LOG]

- Log root read at open with `log_root`, `log_root_level`, generation = super generation + 1 (disk-io.c:558-585 find_and_setup_log_root). Unreadable (bad address, level, csum): `Couldn't setup log root tree`, run 1 aborted. Under `--repair` (partial) the open goes on and the log is then zeroed. A wrong block generation only: accepted and queued for recow → `transid errors in file system`, exit 1 (BTRFS-INV-LOG-001) **(inf)**.
- `[1/8] checking log` (main.c:10254 check_log): for each log root ROOT_ITEM of a subvolume, load it (load failure → error) and check **only data checksums**: for every REG, non-hole extent of an inode item in that log without NODATASUM, sums must be in the log tree or the csum tree, else `csum missing in log (root R inode I offset O address A length L)`, then `errors found in log`, exit 1 (main.c:10117-10208 check_log_root).
- Nothing else in the log is checked: not names, DIR_LOG_INDEX ranges, extent types ((a dropped record), BTRFS-GRD-LOG-024), link counts, deleted subvolume, generation-0 or nlink-0 inodes, DIR_ITEM copies. Log blocks have no extent records. So BTRFS-VAL-LOG-001..BTRFS-VAL-LOG-020 are clean in run 1 (a fsynced extent with no sum at all excepted), with no replay.
- (a dropped record) (level >= 8), (a dropped record) (unaligned to 4096): super refusal, aborted.
- Only the primary super is read, so mirrors without `log_root` (BTRFS-VAL-LOG-001) do not matter.
- `--repair` with `log_root != 0`: before any check asks `repair mode will force to clear out log tree, are you sure?`; `y` → `Clearing tree-log`, log_root zeroed, fsynced data discarded; anything else → exit 1, nothing done (main.c:11040-11060, 10034 zero_log_tree). So a "fixed" verdict on a log volume means the log was thrown away. This happens only when run 1 failed for some reason.

## check: repair run behaviour [BTRFS-SB]

- `--repair --force` skips the 10 s warning (main.c:10930-10955). `--repair` with `--readonly` is refused.
- Any `--repair` run that reaches the extent phase writes the volume (commits), so super generation and backup roots change **(inf)**.

## check: lowmem differences (`--mode=lowmem`; not part of the runs of rules.md section 3)

- `[3/8]` and `[5/8]` use P:check/mode-lowmem.c (check_chunks_and_extents_lowmem, check_fs_roots_lowmem); `[7/8]` is done inside `[5/8]` (main.c:4171, 9543, 11275-11293).
- Own wording: `block group[s l] used U but extent items used V`, `referencer count mismatch`, `backref lost`, `root R EXTENT_DATA[I O] csum missing, have: .., expected: ..`, `.. nodatasum shouldn't have datasum`, `.. prealloc shouldn't have csum`, `.. gap exists`, `ITEM[o t f] UNKNOWN TYPE in leaf B` (mode-lowmem.c:2830-2837).
- Repair is narrower (extent data items, chunk items, block accounting; mode-lowmem.c:3306, 5067, 5960). Which damage it leaves: **unobserved**.
- Log, free space, csum tree and quota phases are the same code.

## Corrections for the stubs

- BTRFS-CHK-SUPER-012: refusal holds for a wiped (zero) magic or a stale csum; see super block validation for a recomputed non-zero magic.
- BTRFS-INV-TREE-010, BTRFS-GRD-CSUM-013/BTRFS-INV-CSUM-006: the checker may not report these although the kernel refuses; build and observe.
- BTRFS-INV-SPACE-005 reports through the verify pass; a v1 cache that only has too little free space is clean.
