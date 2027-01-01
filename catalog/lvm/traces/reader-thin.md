# Reader trace: thin (kernel dm-thin metadata reader and thin_check)

Tags: linux v7.3 (`linux:` = `drivers/md/`), thin-provisioning-tools v1.3.5 (`tpt:`), lvm2 v2_03_44 (`lvm2:`).
"Refuse" = the open or table load fails. "Ignore" = no check exists in the code read. Where a stub disagrees with the code, the code is stated.

## check: open path and unformatted device
- `linux:dm-thin.c:2934 pool_create` calls `dm_pool_metadata_open(.., format_device)` with `format_device = !read_only` (`dm-thin.c:2942`); `read_only` is the pool feature arg (`dm-thin.c:3176`, passed from `:3363 __pool_find`).
- `linux:dm-thin-metadata.c:957 dm_pool_metadata_open` -> `:787 __create_persistent_data_objects` (4096-byte blocks) -> `:773 __open_or_format_metadata`.
- `:455 __superblock_all_zeroes` reads block 0 with no validator. All 4096 bytes zero: format if `format_device` (`:600 __format_metadata`), else `-EPERM` (`:782`). Any non-zero byte: `:689 __open_metadata`, never a format.
- After open: `:830 __begin_transaction` re-reads block 0 through `sb_validator` and loads time, roots, held_root, trans_id, flags, data_block_size (`:841-848`).
- Failure ends as "Error creating metadata object" (`linux:dm-thin.c:2948`) and the table load fails.

## check: superblock validator (sb_check)
- `linux:dm-thin-metadata.c:265 sb_check`, in this order: (1) `blocknr` field != block location (0) -> `-ENOTBLK`; (2) `magic` != 27022010 (`:80`) -> `-EILSEQ`; (3) csum != crc32c over `block_size - 4` bytes from `&flags` (bytes 4..4095) xor `SUPERBLOCK_CSUM_XOR` 160774 (`:251`) -> `-EILSEQ`.
- The checksum covers the whole 4096-byte block; stub LVM-CHK-CACHE-035 says "4..512", the code says 4..4095.
- A failure makes `__open_metadata` return the error ("couldn't read superblock", `:697`): refuse.
- Not tested here: version, uuid, time, trans_id, held_root, flags, sizes (next sections).

## check: version field
- `linux:dm-thin-metadata.c:82 THIN_VERSION` is written at format (`:587`). `__open_metadata` (`:689`) never reads `version` back. Ignore: a version other than 2 opens in the kernel.
- `tpt:src/thin/superblock.rs:47 unpack` parses `version`; `read_superblock` does not test it. Ignore in thin_check.
- `unobserved`: whether thin_dump, thin_repair or thin_restore refuse another version.

## check: incompat, compat_ro and compat flags
- `linux:dm-thin-metadata.h:55-57`: `THIN_FEATURE_COMPAT_SUPP`, `_COMPAT_RO_SUPP`, `_INCOMPAT_SUPP` are all 0.
- `linux:dm-thin-metadata.c:661 __check_incompat_features`: (a) any `incompat_flags` bit -> `-EINVAL`, open refused (`:666`); (b) if the metadata bdev is read-only (`bdev_read_only`), return 0 (`:676`); (c) any `compat_ro_flags` bit -> `-EINVAL`, a read-write open is refused (`:679`). Called from `__open_metadata` (`:704`-`:711`) after the data_block_size check.
- Stub LVM-INV-THIN-003 says the kernel "opens read-only only": the code refuses the open unless the bdev itself is read-only. The pool `read_only` argument does not make the bdev read-only.
- `compat_flags` is never read: ignore.
- Offsets (struct `:96-:150`, packed): flags 4, blocknr 8, uuid 16, magic 32, version 40, time 44, trans_id 48, held_root 56, data_sm_root 64, metadata_sm_root 192, data_mapping_root 320, device_details_root 328, data_block_size 336, metadata_block_size 340, metadata_nr_blocks 344, compat_flags 352, compat_ro_flags 356, incompat_flags 360.
- thin_check: `tpt:src/thin/superblock.rs:47 unpack` stops after `nr_metadata_blocks`; the three flag words are not read. Ignore.

## check: data_block_size and metadata_block_size
- Kernel `__open_metadata` (`linux:dm-thin-metadata.c:704`): on-disk `data_block_size` != the table's block size -> `-EINVAL` "changing the data block size ... not supported": refuse.
- Table limits, `linux:dm-thin.c:3342 pool_ctr`: non-zero, >= 128 sectors (`DATA_DEV_BLOCK_SIZE_MIN_SECTORS` `:45`), <= 2^21 sectors (`:46`), `block_size & 127 == 0`, else "Invalid block size". Valid: multiples of 128 sectors in [128, 2^21]. "Multiple of 64" in stub LVM-INV-THIN-008 is wrong.
- `metadata_block_size` (offset 340) is written (`dm-thin-metadata.c:593`) and never read back by the kernel: ignore. thin_check parses and discards it (`tpt:src/thin/superblock.rs:61`); its blocks are fixed 4096 bytes (`tpt:src/checksum.rs:7 BLOCK_SIZE`).
- thin_check does not validate `data_block_size`: ignore.

## check: metadata_nr_blocks versus device size
- Written at format as `bdev_size >> 3` after clamping to `THIN_METADATA_MAX_SECTORS` (`linux:dm-thin-metadata.c:559-562`, `:594`; `dm-thin-metadata.h:20`; `persistent-data/dm-space-map-metadata.h:21-22`, 255*(2^14-64) blocks).
- The kernel does not read the field on open. The metadata sm size is `metadata_space_map_root.nr_blocks` (`persistent-data/dm-space-map-common.c:1086 sm_ll_open_metadata`).
- Sm extend clamps `nr_blocks` to `DM_SM_METADATA_MAX_BLOCKS` (`persistent-data/dm-space-map-metadata.c:802-803`): blocks past the limit stay unused.
- Pool ctr/resume compares device and sm sizes (`linux:dm-thin.c:3405-3430 maybe_resize_metadata_dev`, data device at `:3470-3491`): device smaller than the sm -> `-EINVAL` "metadata device ... too small"; larger -> `dm_pool_resize_metadata_dev` (`dm-thin-metadata.c:2035`), except with needs_check set: "unable to grow the metadata device until repaired", returns 0 without growing (`dm-thin.c:3526`; data device `:3479`).
- thin_check: `nr_metadata_blocks` is parsed (`superblock.rs:64`), not compared with the file size. sm size comes from `metadata_sm_root.nr_blocks` (`tpt:src/thin/check.rs:1230 create_metadata_sm`). A root >= nr_blocks: "block N out of space map boundary" (`check.rs:386`).

## check: trans_id
- The kernel only stores `trans_id` (`linux:dm-thin-metadata.c:845`); the comparison with the lvm2 `transaction_id` is lvm2's (`lvm2:lib/thin/thin.c:108`, `lvm2:lib/metadata/thin_manip.c` update_pool_lv, `:623` region).
- Pool message `set_transaction_id <old> <new>` -> `linux:dm-thin-metadata.c:1296 dm_pool_set_metadata_transaction_id`: `fail_io` or `pmd->trans_id != current_id` -> `-EINVAL` "mismatched transaction id" (`:1307`); success changes core only, written at the next `__commit_transaction` (`:887`, `:925`).
- Details `transaction_id` is never compared with the superblock `trans_id` by kernel or thin_check: ignore. thin_check reads `trans_id` (`superblock.rs:57`) and does not compare.

## check: flags field and needs_check
- `linux:dm-thin-metadata.h:32 THIN_METADATA_NEEDS_CHECK_FLAG` = bit 0. The whole 32-bit `flags` is loaded (`dm-thin-metadata.c:845`) and written back at commit (`:926`); unknown bits above bit 0 are kept, never refused.
- Set path: `linux:dm-thin.c:2638 abort_transaction` -> `dm_pool_abort_metadata` (`dm-thin-metadata.c:1872`, reopens from the last committed superblock; failure sets `fail_io`) -> `dm_pool_metadata_set_needs_check` (`:2091-2116`: sets the bit in core and in block 0's `flags` buffer; it does not flush, so the time it reaches disk is not shown by this code). Failure of either -> `set_pool_mode(PM_FAIL)` (`dm-thin.c:2645`, `:2650`).
- Read path: `dm_pool_metadata_needs_check` (`:2118`). `linux:dm-thin.c:2540 set_pool_mode`: a request for `PM_WRITE` with needs_check is refused ("unable to switch pool to write mode until repaired"); the mode stays the old one, or `PM_READ_ONLY` if the old one equals the requested (`:2551-2558`). A pool whose superblock has needs_check comes up `PM_READ_ONLY` via `bind_control_target` (`:2862`) and does not grow (`:3479`, `:3526`).
- thin_check: `needs_check = flags & 1` (`tpt:src/thin/superblock.rs:57`); not a refusal, only printed (`check.rs:1051 print_info`) and cleared by `clear_needs_check_flag` (`check.rs:1355`): returns false if already clear, else rewrites block 0 (`superblock.rs:147 write_superblock`) with checksum. The rewrite writes uuid zero, `metadata_block_size` 8, and leaves everything after `nr_metadata_blocks` zero (compat words zeroed); `metadata_snap` is kept.

## check: held_root (metadata snapshot)
- Kernel open: `held_root` is copied into `pmd->held_root` (`linux:dm-thin-metadata.c:723`, `:846`); no check of range or that it names a superblock copy: ignore.
- `dm_pool_reserve_metadata_snap` (`:1395`, `:1336 __reserve_metadata_snap`): already held -> `-EBUSY` "snapshot already exists"; commits; shadows block 0 into a new block; zeroes both sm roots in the copy (`:1364-1369`); increments the two btree roots; sets `pmd->held_root` (on disk at the next commit).
- `dm_pool_release_metadata_snap` (`:1437`, `:1407`): none held -> `-EINVAL`; reads the copy with `sb_validator` (a bad copy returns its error and held_root stays); deletes both trees; decs the copy block.
- thin_check: when `metadata_snap > 0` the copy is read with `read_superblock` (`tpt:src/thin/check.rs:1343`), which tests only the checksum type. Without `-m`, an unreadable copy, or one whose mapping and details roots disagree (`metadata_repair.rs:814 is_superblock_consistent`, "inconsistent device ids"), is kept as an `Err` and returned late as a `metadata snap` fatal after the main mappings (`check.rs:1459-1463`). With `-m`: held_root 0 -> "no current metadata snap" (`:1349`); an unreadable copy returns at once (`:1354`). `inc_superblock` adds one reference to the held-root block (`check.rs:33`).
- `unobserved`: whether any reader consults the zeroed sm roots of the copy.

## check: space map root and index
- Root areas are 128 bytes (`linux:dm-thin-metadata.c:93 SPACE_MAP_ROOT_SIZE`); `struct disk_sm_root` is 32 bytes: nr_blocks, nr_allocated, bitmap_root, ref_count_root (`persistent-data/dm-space-map-common.h:101-106`).
- Kernel open: `sm_ll_open_metadata` (`dm-space-map-common.c:1057`) and `sm_ll_open_disk` (`:1235`) refuse only a root shorter than 32 bytes. They copy the four fields; no check that nr_allocated <= nr_blocks, that nr_blocks matches the device, or that the roots are in range. A bad root fails at first use through the validators.
- Metadata sm index read at open (`metadata_ll_open`) with `dm-space-map-common.c:36 index_check`: blocknr first (`-ENOTBLK`), then csum xor `INDEX_CSUM_XOR` 160478 over bytes 4..4095 (`-EILSEQ`). Failure: "tm_open_with_sm failed", open refused (`dm-thin-metadata.c:712-720`).
- Data sm index is a btree of `disk_index_entry` (`:1128 dm_btree_lookup`), read through `btree_node_validator` at use, not at open.
- thin_check: `tpt:src/pdata/space_map/metadata.rs:72 load_metadata_index`: block type must be INDEX ("bad checksum in index block" / "not an index block", `:67-68`); `blocknr != loc` -> "blocknr mismatch" (`:76`); entries truncated to `ceil(nr_blocks / entries per bitmap)` (`:78`); max 255 entries (`:18`).
- thin_check uses `nr_blocks` for its in-memory aggregator (`check.rs:1230-1238`); `nr_allocated` is parsed (`space_map/common.rs:149-172`) and not compared: ignore.
- `unobserved`: thin_check on a metadata root whose nr_blocks needs more than 255 bitmaps.

## check: bitmap blocks and index entries
- `linux:persistent-data/dm-space-map-common.c:84 dm_bitmap_check`: blocknr != location -> `-ENOTBLK`; csum xor `BITMAP_CSUM_XOR` 240779 over bytes 4..4095 (header: csum, not_used, blocknr) -> `-EILSEQ`. Applied when a bitmap is read: `sm_ll_lookup_bitmap` (`:280`); block >= nr_blocks -> `-EINVAL` "metadata block out of bounds" (`:288`).
- Index entry `nr_free` and `none_free_before` are trusted (`sm_ll_find_free_block` `:337`); no consistency check against the bitmap: ignore.
- Entry value 3 with no ref-count entry: inc/dec -> `-EINVAL` "overflow btree is missing an entry" (`:573`, `:788`).
- thin_check `tpt:src/pdata/space_map/checker.rs:81 check_low_ref_counts`: block not a BITMAP -> fatal "Index entry points to block (N) that isn't a bitmap" (`:112`); entry 1 where expected 0 -> leak, non-fatal "N <kind> blocks have leaked" (`:127`, `:163`); any other mismatch -> fatal "Bad reference count for <kind> block N. Expected E, but space map contains A." (`:136`); entry 3 where expected < 3 -> fatal (`:144`). Any fatal ends as `Err` "Fatal errors in <kind> space map" (`:167`). Entries at or past `nr_blocks` are skipped (`:117`).
- thin_check does not compare index `nr_free` / `none_free_before`. `unobserved`: whether `repairer.rs` recomputes them.

## check: ref_count btree (overflow counts)
- Value 4 bytes (`persistent-data/dm-space-map-common.c:194 sm_ll_init`); `sm_ll_insert` (`:422`) stores counts above 2 with bitmap entry 3.
- thin_check `checker.rs:35 OverflowChecker::visit`: each key's value must equal the expected count, else "Bad reference count for <kind> block K. Expected E, but space map contains V." (`:48`). Walked with `BTreeWalker` (`:232`, `:269`), so the node checks below apply.

## check: btree node validator (kernel)
- `linux:persistent-data/dm-btree-spine.c:32 node_check`, in order: (1) blocknr != location -> `-ENOTBLK`; (2) csum xor `BTREE_CSUM_XOR` 121107 over bytes 4..4095 -> `-EILSEQ`; (3) `32 + (8 + value_size) * max_entries > block_size` -> `-EILSEQ` "max_entries too large"; (4) `nr_entries > max_entries` -> `-EILSEQ`; (5) flags with neither `INTERNAL_NODE` (1) nor `LEAF_NODE` (2) -> `-EILSEQ`. Header at `dm-btree-internal.h:29-38`.
- Not checked by the validator or lookup: `padding` (offset 28), `max_entries` a multiple of 3 or equal to `calc_max_entries` (`dm-btree.c:117`), `value_size` against the tree's value type (lookup strides by the node's own `value_size`, `dm-btree-internal.h:121 value_ptr`), key order, minimum fill, parent key against child keys, depth, loops. Ignore for each.
- A validator error at lookup propagates to the caller: `dm_thin_find_block` (`dm-thin-metadata.c:1648`) -> bio error and `metadata_operation_failed` where the caller handles it (pool modes below).
- `unobserved`: behaviour of a node with flags 3 (both bits) in `dm-btree.c` lookup.

## check: btree depth, loops, deletion
- Lookups have no depth cap and no loop test. `unobserved`: whether a lookup in a looped tree terminates (only if a key resolves).
- Deletion (`dm_btree_del`, used by held-root release and device delete): `struct del_stack` with `MAX_SPINE_DEPTH 64` (`linux:persistent-data/dm-btree.c:164`); deeper -> `-EINVAL` "btree deletion stack out of memory" (`:216-217`).
- Cursor (`dm_btree_cursor_*`): depth >= `DM_BTREE_CURSOR_MAX_DEPTH - 1` (16, `dm-btree.h:188`) -> `-EINVAL` "stack depth too high" (`dm-btree.c:1497-1499`).
- thin_check `tpt:src/pdata/btree_walker.rs:115 walk_nodes`: a visit count per block through the sm; a block seen twice is not re-read (accepted as shared when clean: `visit_again`), so a loop is not named; the bottom-level checker (`check.rs:376 read_internal_nodes`) reads `get_depth` layers and uses `aggregator.test_and_inc` (`:398`). A loop therefore shows up as wrong reference counts. `unobserved`: any message naming a loop.

## check: btree nodes in thin_check
- `tpt:src/pdata/btree.rs:100 unpack_node_raw`, in order: header unpack, `is_leaf = (flags == LEAF_NODE)`, any other flags value (0, 1, 3, 4) is read as internal, no refusal (`btree.rs:54`); leaf `value_size != V::disk_size()` -> `ValueSizeMismatch`; `(value_size+8)*max_entries + 32 > 4096` -> `MaxEntriesTooLarge`; `nr_entries > max_entries` -> `NumEntriesTooLarge`; unless `--ignore-non-fatal-errors`: `max_entries % 3 != 0` -> `MaxEntriesNotDivisible`, non-root `nr_entries < max_entries/3` -> `NumEntriesTooSmall`; keys not strictly ascending -> `KeysOutOfOrder`. Padding ignored.
- `check.rs:669 verify_checksum`: block type from the xor of computed and stored checksum must be NODE: unknown -> `ChecksumError`; another known type (superblock, bitmap, index) -> `NotANode`.
- Blocknr: `header.block != loc` -> `BlockNrMismatch` (`check.rs:339` internal, `:699` leaf).
- Mapping (bottom-level) leaves use `check.rs:678 examine_leaf_`: same checks, but keys only need to be non-decreasing (`k < last`, `:725`; duplicates pass), no minimum-fill test, flags not tested, and a data block >= data sm nr_blocks counts as an error mapping (`:742-746`).
- Reports: mapping-tree node errors -> fatal "N nodes in data mapping tree contain errors", "io errors, checksum errors" (`check.rs:569-587`); per device `:992 check_mapped_blocks`: errors -> fatal "Thin device D has E errors and is missing M mappings, while expected X"; count differs from details -> fatal "unexpected number of mappings, expected X, actual Y"; missing root -> fatal; all end as `Err("Check of mappings failed")` (`:1033`).
- Top-level and details trees: `check.rs:1080 get_devices_` through `btree_to_map_with_aggregator`; errors are wrapped as `mapping top-level` or `device details tree` and returned at once.

## check: parent key range and balance
- Kernel: none (lookup uses the parent key only to pick a child).
- thin_check bottom level: `check.rs:442 get_and_check_sum` and `:467 summarize_tree_`: `split_key_ranges` failure (keys mismatched or overlapping) -> error summary; a child `key_low` below the parent's key or `key_high` at or above the next parent key (right-open) -> error summary; non-root internal node below `MIN_ENTRIES` (unless ignore_non_fatal, `:478`) -> error. An error summary surfaces as the device messages above. The code has a TODO that tree balance (equal leaf depth) is not checked (`check.rs:465`): so uneven depth is not detected.
- `unobserved`: `MIN_ENTRIES` value; key-range error names for the top-level and details trees (`btree_walker.rs`).

## check: mapping tree contents
- Mapping leaf value is 8 bytes, `(block << 24) | time` (`linux:dm-thin-metadata.c:309 pack_block_time`, `:314 unpack_block_time`): block is the high 40 bits, time the low 24 bits. The stubs' "high 48 bits" is wrong.
- Kernel does not validate a mapped block against the data sm size or refcount at lookup (`dm_thin_find_block` `:1648`): ignore. `unobserved`: the effect for a block beyond the data device (a block-layer I/O error is expected).
- Mapping `time` above the superblock `time`: no check; time is only compared with the device `snapshotted_time` for sharing (`dm-thin-metadata.c:1505-1516`): ignore.
- Device ids in the trees are not validated; `MAX_DEV_ID` (2^24-1, `linux:dm-thin.c:51`) applies to the create message (`:3692`).
- Details versus mapping key sets: the kernel opens a device through the details lookup (`dm-thin-metadata.c:1136` region, `-ENODATA` if missing), no cross-check: ignore. thin_check: fatal "Inconsistency between the details tree and the mapping tree" (`check.rs:1121`), either direction, returned at once.
- `mapped_blocks` against the mapping leaf count: kernel no check; thin_check fatal as above.

## check: pool modes (dm-thin.c)
- `linux:dm-thin.c:203 enum pool_mode`: `PM_WRITE`; `PM_OUT_OF_DATA_SPACE` (metadata writable, no new data blocks); `PM_OUT_OF_METADATA_SPACE` (reported as read-only, may return to write after a metadata resize); `PM_READ_ONLY`; `PM_FAIL`.
- `:2540 set_pool_mode`: needs_check blocks `PM_WRITE` (see flags); an old `PM_FAIL` never changes (`:2564`). `PM_FAIL`: `dm_pool_metadata_read_only`, every bio fails (`process_bio_fail`). `PM_READ_ONLY` and `PM_OUT_OF_METADATA_SPACE`: metadata read-only, reads served, writes needing a new mapping fail, discards succeed. `PM_OUT_OF_DATA_SPACE`: provisioned blocks still written, new blocks queued or errored. `PM_WRITE`: `dm_pool_metadata_read_write`.
- Entries to degrade: `:2654 metadata_operation_failed` = `abort_transaction` (sets needs_check) then `PM_READ_ONLY`; called for failed insert_block, remove_range, inc/dec data range, commit (`:1492`), free-block counts, data-block allocation (other than -ENOSPC), resizes (`:3491`, `:3542`).
- `:1443 check_for_metadata_space`: no free metadata blocks -> `PM_OUT_OF_METADATA_SPACE`; a metadata resize in that mode -> `PM_WRITE` (`:3537`, subject to needs_check). `:1530-1556 alloc_data_block`: no free data after a commit -> `PM_OUT_OF_DATA_SPACE` and `-ENOSPC`; `:1461 check_for_data_space` returns to `PM_WRITE` once the data device grows.
- `error_if_no_space`: table feature (`:3178`). In `PM_OUT_OF_DATA_SPACE` bios get `BLK_STS_NOSPC` at once when set (`:1601`); otherwise they are queued until `:2446 do_no_space_timeout` sets it and errors the queue. `set_pool_mode(PM_WRITE)` restores the requested value (`:2617`). `unobserved`: the default timeout (`no_space_timeout_secs` module parameter, value not read).
- `read_only` feature (`:3176`): requested mode `PM_READ_ONLY`, bdev opened without write (`:3328`), `format_device` false.
- Status line (`:3910-4015`): `fail` when `PM_FAIL`; `out_of_data_space`; ro/rw; discard passdown; `error_if_no_space` or `queue_if_no_space`; `needs_check`.
- A static image fault gives refusal at open (sections above), not a pool mode; a mode needs a runtime failure of an I/O or commit. `unobserved`: the mode after a validator failure on a non-superblock block, which depends on which call sees it.

## check: open-time ordering
- Table load order: (1) all-zero block 0 with read_only -> `-EPERM`; (2) `sb_check` (blocknr, magic, csum); (3) data_block_size vs table; (4) incompat_flags; (5) compat_ro_flags if the bdev is writable; (6) metadata sm open (index validator); (7) data sm open (root length only); (8) `__begin_transaction` re-reads block 0. Btree roots and sm bitmaps are first read by later operations (status, thin device open, I/O), not by the open.

## thin_check: command, options and exit codes
- `tpt:src/commands/thin_check.rs:14-102 cli`: `--auto-repair`, `--clear-needs-check-flag`, `--ignore-non-fatal-errors`, `--metadata-snap`, `--quiet`, `--super-block-only`, `--skip-mappings`, `--override-mapping-root`, `--override-details-root`, plus engine and verbosity options.
- Preconditions (`thin_check.rs:124`): input exists, size not 0..4095 (`utils.rs:68 check_file_not_tiny`), not XML (`check_not_xml`); otherwise `Err` before any read.
- `tpt:src/commands/utils.rs:158 to_exit_code`: any `Err` is reported fatal and returns `exitcode::USAGE`; success returns `exitcode::OK`. Comment there: "FIXME: we need a way of getting more meaningful error codes". `report.non_fatal` does not change the code by itself. `unobserved`: the numeric values (the `exitcode` crate is not in the source tree; sysexits gives 0 and 64).
- Superblock read: `superblock.rs:100 read_superblock` tests only that the checksum xor identifies THIN_SUPERBLOCK (`checksum.rs:41 metadata_block_type`): magic, blocknr and version are not tested. Failure: `Err("bad checksum in superblock")`.
- Order in `check.rs:1323 check`: repair-option conflict -> superblock -> held-root superblock -> `print_info` -> `--super-block-only` return (clearing the flag if asked) -> metadata sm aggregator -> details and top-level trees -> `--skip-mappings` return -> background reads of the data and metadata sm -> mapping tree check -> per-device counts -> held-root result -> data sm compare -> metadata sm compare -> leak repair -> clear flag.

## thin_check: --skip-mappings
- `check.rs:1417`: after the details and top-level trees are read (errors there already returned), call `clear_needs_check_flag` and return Ok. Not examined: bottom-level mappings, sm comparison, leaks, held-root errors. The flag clear writes only when `mk_context` opened the engine for write (`check.rs:1043-1046`: `auto_repair || clear_needs_check`).
- `unobserved`: the error when `--skip-mappings` alone meets a set needs_check on a read-only engine (it calls the clear regardless).

## thin_check: --ignore-non-fatal-errors
- Passed as `ignore_non_fatal` down to node unpacking: drops the `max_entries % 3` and minimum-fill tests and the internal underfull test (`check.rs:478`).
- Leaks: with neither `--auto-repair` nor `--clear-needs-check-flag`, leaks return `Err` "space map contains leaks / perhaps you wanted to run with --auto-repair" (`check.rs:1452-1466`) unless this option is set. Fatal errors still fail.

## thin_check: --auto-repair and --clear-needs-check-flag
- Both open the device for write (`check.rs:1043`) and both repair leaks (`repair_space_map` for data and metadata, `:1447`, `:1462`) and then clear needs_check (`:1473-1477`). `--clear-needs-check-flag` is therefore also a leak repair. Neither repairs bad refcounts, node errors or mapping errors: those return `Err` earlier.
- lvm2 defaults (`lvm2:lib/config/defaults.h:108-115`): `-q`, plus `--clear-needs-check-flag` when built with `THIN_CHECK_NEEDS_CHECK`. Run by `lvm2:lib/activate/dev_manager.c:2701 _pool_callback` before pool activation (`:2839`): skipped if the first 64 bytes of `_tmeta` are zero (an unformatted pool is not checked); a missing tool (`ENOENT`) is skipped with a warning; a failing check logs "Check of pool ... failed ... Manual repair required!" (preload) or a warning, and the code carries a FIXME that the activation is not blocked here.

## thin_check: -m/--metadata-snap and root overrides
- With `-m` only the held-root trees are checked (`check.rs:1349`, `:1389`); the main trees, sm compare and leaks are skipped (`:1517`); the engine is not opened exclusive (`:1046`), so it works on a live pool.
- `--override-mapping-root` / `--override-details-root` replace the superblock roots before reading (`:1339-1340`). With a repair option or `-m`: `Err("cannot perform repair outside the actual metadata")` (`:1324`).

## thin_check: what the needs_check flag changes
- Nothing about what is checked; only `print_info` output and the clear. A block read as the wrong kind reports `NotANode` (btree) or "isn't a bitmap" (fatal).

## thin_check: reference accounting
- Metadata sm aggregator: the superblock and the held-root block (`check.rs:33`), every node of the details tree, top-level tree and all bottom-level trees (shared subtrees counted per parent reference via `test_and_inc`), plus the on-disk sm structures read by `read_metadata_space_map` / `read_data_space_map` with the metadata aggregator passed in. Data sm aggregator: one per leaf mapping (`examine_leaf_` `data_blocks`, `:742`).
- Result is compared as in the bitmap section: a difference in either direction is fatal except "on disk 1, expected 0" (leak).
- `unobserved`: exact accounting of the data sm's own index, bitmap and ref-count blocks inside the metadata sm.
