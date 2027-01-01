# Reader trace: cache (kernel dm-cache metadata reader and cache_check)

Tags: linux v7.3 (`linux:` = `drivers/md/`), thin-provisioning-tools v1.3.5 (`tpt:`), lvm2 v2_03_44.
"Refuse" = the open or table load fails. "Ignore" = no check exists in the code read. Where a stub disagrees with the code, the code is stated.
Superblock offsets (`cache_disk_superblock`; the userland unpack reads the same order, `tpt:src/cache/superblock.rs:80 unpack`): csum 0, flags 4, blocknr 8, uuid 16, magic 32, version 40, policy_name 44 (16), policy_hint_size 60, metadata_space_map_root 64 (128), mapping_root 192, hint_root 200, discard_root 208, discard_block_size 216, discard_nr_blocks 224, data_block_size 232, metadata_block_size 236, cache_blocks 240, compat_flags 244, compat_ro_flags 248, incompat_flags 252, read_hits 256, read_misses 260, write_hits 264, write_misses 268, policy_version[3] 272, dirty_root 284 (version 2 only).
cache_check exit codes: success 0 (`exitcode::OK`); every error `exitcode::USAGE` = 64 (`tpt:src/commands/utils.rs:158 to_exit_code`, `:176`, with the comment "we need a way of getting more meaningful error codes"). There is no exit code 1 or 2 in v1.3.5; stubs that say "exits 1" are wrong: the code gives 64.

## check: open path and unformatted device
- `linux:dm-cache-target.c:2491` calls `dm_cache_metadata_open(bdev, block_size, may_format, policy hint size, metadata_version)`. Failure ends as "Error creating metadata object" and the table load fails.
- `linux:dm-cache-metadata.c:860 dm_cache_metadata_open` -> `lookup_or_open` -> `metadata_open` -> `:534 __create_persistent_data_objects` (4096-byte blocks, `DM_CACHE_METADATA_BLOCK_SIZE`) -> `:518 __open_or_format_metadata`.
- `:262 __superblock_all_zeroes` reads block 0 with no validator. All 4096 bytes zero: format if `may_format` (`:392 __format_metadata`), else `-EPERM` (`:527`). Any non-zero byte: `:467 __open_metadata`, never a format.
- After open, `metadata_open` calls `__begin_transaction_flags(clear_clean_shutdown)` (`:620`): the CLEAN_SHUTDOWN bit is cleared in the superblock at once and `read_superblock_fields` (`:588`) loads all fields. A mounted cache is "unclean" on disk until the next `dm_cache_commit(clean_shutdown=true)`.
- A second open of the same bdev reuses the first object (`lookup_or_open`); `same_params` refuses a different `data_block_size` (`-EINVAL`).

## check: superblock validator (sb_check)
- `linux:dm-cache-metadata.c:198 sb_check`, in this order: (1) `blocknr` != block location 0 -> `-ENOTBLK`; (2) `magic` != 06142003 octal = 0x18c403 (`:23 CACHE_SUPERBLOCK_MAGIC`) -> `-EILSEQ`; (3) csum != crc32c over bytes 4..4095 (from `&flags`, `block_size - 4`) xor `SUPERBLOCK_CSUM_XOR` 9031977 (`:171`, `:219-221`) -> `-EILSEQ`; (4) `check_metadata_version` (next section).
- The checksum covers the whole 4096-byte block, not 4..512; stub LVM-INV-CACHE-003 says "4..512", the code says 4..4095 (`:221`). The struct is at most 512 bytes (`:665 BUILD_BUG_ON`), but the bytes after it are summed too.
- A failure makes `superblock_read_lock` fail in `__open_metadata` ("couldn't read lock superblock", `:476`): refuse.
- Not tested here: uuid, policy, sizes, roots, flags (other sections).

## check: version field (1 and 2)
- `linux:dm-cache-metadata.c:29-30` `MIN_CACHE_VERSION` 1, `MAX_CACHE_VERSION` 2. `:185 check_metadata_version`: version < 1 or > 2 -> `-EINVAL` "Cache metadata version %u found, but only versions between 1 and 2 supported"; called last in `sb_check` (`:231`): refuse. A bad blocknr, magic or csum is reported before the version.
- The version in force is the disk one: `read_superblock_fields` sets `cmd->version` from the superblock (`:590`), overriding the table feature (`dm-cache-target.c:2185` default 1, `:2226` `metadata2` -> 2). A table with `metadata2` on a version 1 image runs as version 1, and the reverse. `separate_dirty_bits` is `cmd->version >= 2` (`:329`).
- At format time `cmd->version` is the table's (`metadata_open`) and `__write_initial_superblock` writes it (`:361`).
- tpt: `read_superblock` (`tpt:src/cache/superblock.rs:152`) tests only the checksum type; version is parsed and not tested there. `dirty_root` is parsed only when `version >= 2` (`:116`). In `check`, version 1 and 2 select the mapping checker; any other value returns "unsupported metadata version N" (`tpt:src/cache/check.rs:354`) only when the mapping walk runs (not with `--super-block-only` or `--skip-mappings`; those exit 0 for version 0 or 3 unless `check_superblock` fails). `check_superblock` (`:282`): `version >= 2 && dirty_root == 0` -> "dirty bitset not found" (also with `--super-block-only`).

## check: magic and blocknr in the checker
- `tpt:src/cache/superblock.rs:152 read_superblock` never compares `magic` (`_magic`, `:85`) or `blocknr` (`block`, `:83`); `metadata_block_type` (`tpt:src/checksum.rs:34`) classifies by `crc32c(buf[4..]) ^ stored csum` equal to a known xor constant. A wrong magic or blocknr with a correct csum passes cache_check. A csum that is not the CACHE_SUPERBLOCK xor 9031977 (including one made with another block type's xor) -> "bad checksum in superblock" (`superblock.rs:156`) -> exit 64.

## check: flags field (CLEAN_SHUTDOWN, NEEDS_CHECK, unknown bits)
- `linux:dm-cache-metadata.c:39-44`: bit 0 `CLEAN_SHUTDOWN` (0x1), bit 1 `NEEDS_CHECK` (0x2). The whole 32-bit `flags` is loaded (`:591`) and written back at commit (`:660 __commit_transaction`: `disk_super->flags = cmd->flags`, then the mutator); bits >= 2 are kept and never refused.
- tpt: `SuperblockFlags` (`superblock.rs:26`) reads only bits 0 and 1; higher bits are ignored and dropped when `write_superblock` rewrites the block (`:35`).

## check: CLEAN_SHUTDOWN (clean_when_opened)
- `linux:dm-cache-metadata.c:508`: `clean_when_opened = test_bit(CLEAN_SHUTDOWN, flags)`, taken before `metadata_open` clears the on-disk bit. Format sets it true (`:430`).
- Set by `dm_cache_commit(clean_shutdown=true)` (`:1619`, mutator `set_clean_shutdown :574`); cleared by `clear_clean_shutdown` (`:581`) on every other commit.
- Effects when 0: `hints_array_available` false (`:1315`); dirty = true for every valid mapping (`dirty = true` default in `__load_mapping_v1` `:1322` / `__load_mapping_v2` `:1363`); all discard blocks reported not discarded (`__load_discards :1167`, else branch). When 1: dirty from M_DIRTY (v1) or the dirty bitset (v2); hints used if the policy is unchanged; the discard bitset is used.
- `linux:dm-cache-target.c:2980-2990`: resume in passthrough mode with `!clean_when_opened` fails ("unable to resume into passthrough mode after unclean shutdown").
- cache_check: `clean_shutdown` gates (a) `nr_origin_blocks` from the discard fields (`tpt:src/cache/check.rs:308`) and (b) whether the dirty bitset is cross-checked with the mappings (`:344`). It is not a refusal and is never printed.

## check: NEEDS_CHECK
- Kernel: `dm_cache_metadata_set_needs_check` (`:1737`) sets the bit in core and writes `flags` into the superblock at once; `dm_cache_metadata_needs_check` (`:1762`). `linux:dm-cache-target.c:875 set_cache_mode`: a request for `CM_WRITE` with needs_check is refused ("unable to switch cache to write mode until repaired") and the mode stays or becomes `CM_READ_ONLY`. Set from the failure paths (`dm-cache-target.c:929`, `:940`). A superblock with the bit opens (no refusal in `__open_metadata`) but cannot go to write mode; the status line shows `needs_check` (`:3258`).
- The commit rewrites `flags` from `cmd->flags` (`:660`), so the bit survives later commits.
- cache_check: not a failure by itself. `--clear-needs-check-flag` (or `--auto-repair`) calls `clear_needs_check_flag` (`tpt:src/cache/check.rs:430`): returns false when clear, else rewrites block 0 (`write_superblock`, `superblock.rs:218`) with checksum and warns "Cleared needs_check flag" (`check.rs:423`). It runs only after all checks passed (`check.rs:420`; skipped when a `--skip-*` option returns early at `:394`, or with `--super-block-only` at `:299`). The rewrite writes uuid zero and `metadata_block_size` 8, keeps the rest, and leaves everything after `dirty_root` zero.
- `unobserved`: whether lvm2 wraps the exit codes of cache_check (`lvconvert --repair`).

## check: compat, compat_ro and incompat flags
- `linux:dm-cache-metadata.h:50-52`: `DM_CACHE_FEATURE_COMPAT_SUPP`, `_COMPAT_RO_SUPP`, `_INCOMPAT_SUPP` are all 0. `linux:dm-cache-metadata.c:438 __check_incompat_features`, called from `__open_metadata` after the data_block_size check (`:491`): (a) any `incompat_flags` bit -> `-EINVAL` "could not access metadata due to unsupported optional features" (`:444`); (b) if `bdev_read_only(bdev)` return 0 (`:451`); (c) any `compat_ro_flags` bit -> `-EINVAL` (`:457`): a read-write open is refused.
- `compat_flags` is never read: ignore. The target's read-only state does not make the bdev read-only, so a compat_ro bit refuses the open unless the device itself is read-only.
- tpt: the three words are parsed (`superblock.rs:103-105`) and not tested by cache_check: ignore.

## check: data_block_size and metadata_block_size
- Kernel `__open_metadata` (`:481`): on-disk `data_block_size` != the table's block size -> `-EINVAL` "changing the data block size (from %u to %llu) is not supported": refuse.
- The table's limits are the target's (`linux:dm-cache-target.c`, block size parsing); the exact line was not read: `unobserved`. The metadata reader itself does not range-check `data_block_size`.
- `metadata_block_size` (236) is written as 8 (`:373`) and never read back by the kernel: ignore. tpt parses it (`superblock.rs:100`) and rewrites 8 (`:195`).
- cache_check does not validate `data_block_size` except as a divisor: `origin_sectors / sb.data_block_size` (`check.rs:311`). With `clean_shutdown` set, discard fields non-zero and `data_block_size` 0 this is an integer division by zero in Rust (a panic; `unobserved` which exit code).

## check: policy name, policy version, policy_hint_size
- Written by `write_hints` (`:1682`): name empty or longer than 15 characters -> `-EINVAL`; copies name and version; hint size 0 returns early (hints untouched); otherwise sets `policy_hint_size`, deletes the old hint array and `dm_array_new` of `cache_blocks` entries.
- Read: `read_superblock_fields` copies the name with `strscpy` into a 16-byte field (`:600`): a 16-byte name without NUL is truncated to 15 characters in core. `policy_unchanged` (`:1280` region): name `strncmp` over 16 bytes, major version equal (minor and patch ignored), hint size equal; any mismatch = policy changed.
- `hints_array_available` (`:1315`) = clean_when_opened && policy_unchanged && `hints_array_initialized` (`hint_root != 0 && policy_hint_size != 0`, `:1310`). When false the hints are not read. `hint_info` is created in `__setup_mapping_info` (`:291`) only when the table's policy hint size is non-zero.
- If the hint cursor runs out mid-load, `hints_valid` is set false and loading continues (`:1458` region).
- cache_check: `--skip-hints` skips. With `hint_root != 0 && policy_hint_size != 0`: size != 4 -> `Err` "cache_check only supports policy hint size of 4" (`tpt:check.rs:361`), returned at once after the mappings were checked (exit 64); size 4: the hint array is walked (csum and header checks only; `HintChecker::visit` does nothing, `check.rs:243`). `hint_root == 0` or size 0: no walk.

## check: mapping array (version 1 and 2) and the mapping entry
- Entry (`:743 unpack_value`): le64, oblock = value >> 16 (48 bits), flags = value & 0xffff (`FLAGS_MASK`). `M_VALID` 1, `M_DIRTY` 2 (`:50` region). Unmapped = 0.
- Load: `dm_cache_load_mappings` (`:1494`) -> `__load_mappings` (`:1405`): `cache_blocks == 0` returns 0 at once (`:1414`, the array is never opened); else walks `cache_blocks` entries with array cursors from `mapping_root`. An entry with `M_VALID` clear is skipped whatever its oblock, M_DIRTY or other bits (`if (flags & M_VALID)`, `:1337`, `:1383`). Bits 2..15 are never tested by the kernel: ignore.
- Version 1 (`__load_mapping_v1`): dirty = true unless clean_when_opened, then `flags & M_DIRTY`. Version 2 (`__load_mapping_v2`): dirty = true unless clean_when_opened, then the bit from the dirty bitset cursor; M_DIRTY in the entry is ignored.
- The kernel does not check duplicate oblocks, oblock range, or that the array length equals `cache_blocks`: a shorter array makes `dm_array_cursor_next` fail ("dm_array_cursor_next for mapping failed", `:1450` region; the load fails and the resume fails); a longer array leaves the extra entries unread. A duplicate oblock reaches the policy's `load_mapping` (policy side, `unobserved`).
- A non-zero return of the load callback: "policy couldn't load cache block" and the load stops.
- cache_check, version 1 (`tpt:src/cache/check.rs:34 format1::MappingChecker`): `check_flags` (`:57`): flags other than 1|2 -> "unknown flags in mapping: N"; M_DIRTY without M_VALID -> "dirty bit found on an unmapped block". `check_oblock` (`:75`): invalid entry with oblock > 0 -> "invalid block is mapped"; valid with `oblock >= nr_origin_blocks` -> "mapping beyond end of the origin device"; a repeated oblock -> "origin block already mapped".
- cache_check, version 2 (`format2`, `:124`): flags other than M_VALID (so M_DIRTY 2 too) -> "unknown flags in mapping" (`:161`); invalid entry with the dirty bit set (only when the bitset is passed, i.e. clean_shutdown) -> "dirty bit found on an unmapped block"; invalid with oblock > 0 -> "invalid mapped block"; range and duplicate as in version 1.
- Errors of one array block are aggregated (`:115`); each walk error is `report.fatal` and the run ends "metadata contains errors" (exit 64, `check.rs:388-392`).
- `nr_origin_blocks` (`check.rs:308`): only when `clean_shutdown && discard_block_size > 0 && discard_nr_blocks > 0`: `discard_block_size * discard_nr_blocks / data_block_size`; otherwise `None`, and the limit is `MAX_ORIGIN_BLOCKS` 1<<48 (`tpt:src/cache/mapping.rs:10`), so no range error is possible for an unclean or never-suspended cache.
- cache_check does not compare `cache_blocks` with the array length; the dirty bitset is read with `cache_blocks` bits.

## check: array block validator and array shape (dm-array)
- `linux:persistent-data/dm-array.c:24` header: csum 0, max_entries 4, nr_entries 8, value_size 12, blocknr 16 (packed, 24 bytes); values from 24. `:39 CSUM_XOR` 595846735. The checksum is crc32c over bytes 4..4095 xor CSUM_XOR (`:56`, `:76`).
- `:61 array_block_check`, in order: blocknr != location -> `-ENOTBLK`; csum -> `-EILSEQ`; `value_size == 0` -> `-EILSEQ`; `max_entries != calc_max_entries(value_size, block_size)` = `(4096-24)/value_size` (`:44`; 509 for 8, 1018 for 4) -> `-EILSEQ`; `nr_entries > max_entries` -> `-EILSEQ`. A failure fails the cursor or lookup, so the mapping or discard load fails and the resume fails.
- The kernel does not compare the block's `value_size` with the array's value type size; reading uses the info's size, so a block with another value_size and a consistent max_entries passes the validator (`unobserved` consequences).
- Layout: a btree (key = array block index) of u64 block numbers pointing at array blocks; all blocks full but the last, whose `nr_entries` is the remainder (`:541 grow_extend_tail_block`, `dm_array_new`). The btree node form is thin's (see `reader-thin.md`).
- cache_check (`tpt:src/pdata/array_walker.rs:51 visit_array_block`): the block type from csum xor must be ARRAY, else "checksum failed for array block N, <type>" (a bad csum and a block of another type look the same); `unpack_array_block` (`tpt:src/pdata/array.rs`) then checks `value_size != V::disk_size()` (8 mapping, 4 hint) -> "value_size mismatch"; `value_size * max_entries + 24 > 4096` -> "max_entries is too large"; `nr_entries > max_entries` -> error. cache_check does NOT check `blocknr` and does NOT require `max_entries == (4096-24)/value_size` (smaller values pass); the kernel requires equality.
- Tree walk errors (node csum, key order, blocks outside the space map) come from the btree walker shared with thin: `unobserved` here; see reader-thin.md.

## check: dirty bitset (version 2) and bitset form
- dm-bitset: 64 bits per array entry (`linux:persistent-data/dm-bitset.c:15 BITS_PER_ARRAY_ENTRY`), bit n = bit `n % 64` of entry `n / 64`, array of u64. Entry count `dm_div_up(nr_bits, 64)` (`:90`); unused trailing bits are not validated.
- Kernel version 2: `dirty_root` is read in `read_superblock_fields` (`:598`, only if `separate_dirty_bits`) and the bitset is opened with `cache_blocks` bits in `__load_mappings` (`dm_bitset_cursor_begin`, `dm-bitset.c:231`). That function returns `-ENODATA` for 0 bits, but `__load_mappings` returns before it when `cache_blocks == 0` (`:1414`). `dirty_root == 0` is not tested at open; the load would read block 0 as an array node and fail (`unobserved` exact error).
- Written on commit (`__commit_transaction :660`, `dm_bitset_flush`) in version 2 only; in version 1 the bytes at 284 are not read.
- cache_check version 2: `read_bitset_checked_with_sm(dirty_root, cache_blocks)` (`check.rs:328`); a walk error is `report.fatal`, not an early return. `dirty_root` 0 -> "dirty bitset not found" at `check_superblock`. Version 1: the bytes at 284 are not read (`superblock.rs:116`).
- Stale after an unclean shutdown: when `clean_shutdown` is 0 cache_check still reads the bitset but passes `None` to the mapping checker, so no dirty-versus-valid cross check (`check.rs:344`).

## check: discard bitset and discard fields
- Fields: `discard_root` 208, `discard_block_size` 216 (sectors), `discard_nr_blocks` 224. Format writes an empty bitset with both 0 (`:392 __format_metadata`). Resized by `dm_cache_discard_bitset_resize` (`:1107`) on resume (`dm-cache-target.c:2740`), written at commit (`__commit_transaction`).
- Load: `dm_cache_load_discards` (`:1215`) -> `__load_discards` (`:1167`): `discard_nr_blocks == 0` returns 0; clean_when_opened: the bitset is flushed and read with `discard_nr_blocks` bits; unclean: every block reported not discarded (the discard bits are ignored).
- cache_check: `--skip-discards` skips; `discard_root != 0` -> `read_bitset_checked_with_sm(discard_root, discard_nr_blocks)` (`check.rs:374`): a walk error is fatal. `discard_root == 0` is accepted (comment "never been suspended", `:372`). `unobserved`: the result when `discard_nr_blocks` exceeds what the array holds.

## check: metadata space map (disk_sm_root) and leak check
- `metadata_space_map_root` (64, 128 bytes, `SPACE_MAP_ROOT_SIZE`, `linux:dm-cache-metadata.c:36`): first 32 bytes `disk_sm_root` (nr_blocks, nr_allocated, bitmap_root, ref_count_root, u64 each), the rest zero. Kernel open: `dm_tm_open_with_sm` (`:487`) -> the shared metadata space map open (see reader-thin.md `check: metadata_nr_blocks versus device size`). The kernel compares nothing with the device size at open (`unobserved` what a smaller device does later).
- cache_check builds a core space map of `engine.get_nr_blocks()` (the file size in 4096-byte blocks, `check.rs:293`) with the superblock counted once (`:294`); each array or btree walk increments it. After the walks (not with `--skip-mappings/hints/discards`, `:394`): `check_metadata_space_map` (`tpt:src/pdata/space_map/checker.rs:243`) compares the walked counts with the on-disk bitmaps: a non-bitmap index entry -> fatal "Index entry points to block (N) that isn't a bitmap"; a count mismatch -> fatal "Bad reference count for metadata block N. Expected a, but space map contains b" (and an overflow variant); a block counted 1 on disk and unreferenced is a leak: `report.non_fatal` "N metadata blocks have leaked." (`checker.rs:163`).
- Leaks: with `--auto-repair` or `--clear-needs-check-flag` they are repaired ("Repairing metadata leaks.", `check.rs:409`); otherwise, without `--ignore-non-fatal-errors`, `Err` "metadata space map contains leaks\nperhaps you wanted to run with --auto-repair" (exit 64, `check.rs:413`); with `--ignore-non-fatal-errors` the leaks are ignored and the exit is 0. Fatal count mismatches: `Err` "Fatal errors in metadata space map" (exit 64).
- `unobserved`: exact text for a tree block outside `nr_blocks`.

## check: stats fields (read_hits, read_misses, write_hits, write_misses)
- Offsets 256..271. Loaded in `read_superblock_fields` (`:588`) and written at commit from `cmd->stats` (`:660`). No validation by the kernel or cache_check: ignore.

## check: uuid
- Written zero (`:334 __write_initial_superblock`); never read by the kernel; tpt skips it (`superblock.rs:84`) and writes zeros (`:176`). Ignore.

## check: cache_blocks versus array and bitset lengths
- Kernel: `cache_blocks` (240) is loaded in `read_superblock_fields` and drives the load loop (`:1414`, break at `cb >= cache_blocks - 1`). `dm_cache_resize` (`:1060`) grows or shrinks the array and the dirty bitset; a shrink that would cut a dirty block is refused with `-EINVAL` "unable to shrink cache due to dirty blocks".
- Array shorter than `cache_blocks`: the load fails when the cursor runs out. Longer: the extra entries are ignored by the kernel; cache_check walks them all, so their flags and oblocks are checked (`cbegin = index * max_entries`, `check.rs:206-212`; a dirty-bit lookup past the bitset gives None).
- `cache_blocks == 0`: the load returns early.

## check: dm-bitset and dm-array corruption reaching the load
- A damaged array block (bad csum, blocknr, value_size, max_entries, nr_entries) fails `dm_array_cursor_begin` or `_next`; the load returns the error and the target resume fails (`dm-cache-target.c:3088-3093` "dm_cache_load_mappings" -> `metadata_operation_failed`, which switches the target to a failure or read-only mode and sets needs_check, `:929`).
- cache_check reports the same blocks as fatal walk errors and exits 64 (see the array validator section).

## cache_check: command line, input checks and exit codes
- `tpt:src/commands/cache_check.rs:18 cli`: options `--auto-repair`, `--clear-needs-check-flag`, `--ignore-non-fatal-errors`, `-q/--quiet`, `--super-block-only`, `--skip-hints`, `--skip-discards`, `--skip-mappings`, plus the engine and verbosity options, and the required positional INPUT.
- `run` (`:90`): `check_input_file` (must exist and be a regular file or block device), `check_file_not_tiny` (size < 4096: "Metadata device/file too small.  Is this binary metadata?"), `check_not_xml` ("This looks like XML.  This tool only supports the binary metadata format."): each error goes through `to_exit_code` -> 64 (`tpt:src/commands/utils.rs:48`, `:68`, `:117`).
- `check` (`tpt:src/cache/check.rs:289`), in order: open the engine (write mode only with `--auto-repair` or `--clear-needs-check-flag`, `:272`) -> `read_superblock` -> `check_superblock` -> (`--super-block-only` returns Ok, `:299`) -> mappings -> hints -> discards -> outcome test -> space map check -> leak handling -> clear needs_check. A bad csum on block 0 -> `Err` -> 64.
- Outcome: any `report.fatal` -> "metadata contains errors" 64; NonFatal counts only with `--ignore-non-fatal-errors` (`check.rs:388`). The only `non_fatal` source seen is the leak report. Warnings ("Repairing metadata leaks.", "Cleared needs_check flag") do not change the exit code.
- `--quiet` only suppresses messages; the exit code is the same.
- `unobserved`: engine option semantics (`tpt:src/commands/engine.rs`, `parse_engine_opts(ToolType::Cache)`), not read.

## cache_check: kernel versus checker refusals (summary)
- Passes in tpt, refused by the kernel: wrong magic, wrong blocknr (csum fixed), version 0 or >= 3 (with `--super-block-only` or `--skip-mappings`), incompat or compat_ro bits, data_block_size differing from the table.
- Refused by cache_check, not by the kernel open: version 2 with `dirty_root` 0, `policy_hint_size` other than 0 or 4 with a `hint_root`, bad mapping flags, duplicate or out-of-range oblocks, space map count mismatches, leaks.
- Both refuse: a block 0 whose checksum type is not the cache superblock's.

## check: a freshly formatted image (kernel __format_metadata)
- `linux:dm-cache-metadata.c:392 __format_metadata`: new space map and transaction manager (`dm_tm_create_with_sm`, block 0 reserved for the superblock), an empty mapping array (`dm_array_empty`), version 2: an empty dirty bitset (`dm_bitset_empty`), an empty discard bitset, `discard_block_size` 0 and `discard_nr_blocks` 0, then `__write_initial_superblock` (`:334`): flags 0, uuid 0, magic, version = the table's, policy name and version zero, `policy_hint_size` 0, sm root copied, `mapping_root`, `hint_root` (0), `discard_root`, `metadata_block_size` 8, `data_block_size` (table), `cache_blocks` 0, stats 0, `dirty_root` (version 2 only).
- The size clamp: `bdev_size` limited to `DM_CACHE_METADATA_MAX_SECTORS` (`:341-343`; `dm-cache-metadata.h:23`); the warning threshold is `DM_CACHE_METADATA_MAX_SECTORS_WARNING` (`.h:28`, 16 GiB). `unobserved` where the clamped value takes effect (the local variable is not used again in this function).
- Set only after the first resume or commit: `cache_blocks`, `policy_name`, `policy_hint_size`, non-zero `discard_*`, `hint_root`.

## check: lvm2 side of the cache segment text (pointer only)
- The text keys of the cache-pool, cache and cachevol segments (cache_mode, policy, policy_settings, metadata_format, chunk_size ranges, pool sizing) are lvm2 import and tool rules, not the metadata reader. They belong to the segment traces (`reader-seg.md`, `lvm2-seg.md`); here `unobserved`. The kernel receives them in the table line (`linux:dm-cache-target.c:2185-2226`: `writethrough`, `writeback`, `passthrough`, `metadata2`, `no_discard_passdown`).
