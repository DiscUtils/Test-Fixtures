# Trace: kernel-cache (writers: linux v7.3 dm-cache and dm-writecache)

Pointers are `linux:` at v7.3 unless another tag is named. Layouts, format, open and load checks already traced are not repeated: `lvm2-cache.md` ("kernel:" sections), `lvm2-writecache.md` ("kernel:" sections), `reader-cache.md`, `reader-writecache.md`. `meta.c` = `drivers/md/dm-cache-metadata.c`, `target.c` = `drivers/md/dm-cache-target.c`, `wc.c` = `drivers/md/dm-writecache.c`.

## cache: variants and what the defaults select

- Metadata version 1 (dirty bit in the mapping value) or 2 (separate dirty bitset). The kernel table default is 1; feature `metadata2` gives 2: linux:drivers/md/dm-cache-target.c:2184 init_features. lvm2 picks 2 when the kernel offers it (lvm2-cache.md `## --cachemetadataformat`).
- IO mode defaults to writeback in the kernel (`CM_IO_WRITEBACK`): linux:drivers/md/dm-cache-target.c:2184, :447 writeback_mode. The mode is a table argument only; it is not stored in the dm-cache metadata. So a pool segment with neither `policy` nor `cache_mode` (LVM-CACHE-171) has no kernel-side trace of a mode.
- The version used at run time is the one on disk: `metadata_open` sets the fields from the table and then `__begin_transaction_flags` -> `read_superblock_fields` overwrites them from the superblock: linux:drivers/md/dm-cache-metadata.c:775-790, :620-637, :588-615.
- A device whose first 4096 bytes are all zero is formatted; otherwise it is opened: linux:drivers/md/dm-cache-metadata.c:262-289 __superblock_all_zeroes, :518-532 __open_or_format_metadata.

## cache superblock: values by point in time (CACHE_SUPERBLOCK_MAGIC, __save_sm_root, check_metadata_version)

Offsets as in lvm2-cache.md `## kernel: format`. All integers little-endian. First use = `__write_initial_superblock` (meta.c:334-390). Commit = `__commit_transaction` (meta.c:660-723).

| field (offset, size) | first use | each commit | clean stop (postsuspend) | left by a crash |
|---|---|---|---|---|
| csum (0,4) | crc32c(4..4095) ^ 9031977 | recomputed on every write (meta.c:173-183 sb_prepare_for_write) | same | valid for the last completed superblock write |
| flags (4,4) | 0 | cmd->flags, then CLEAN_SHUTDOWN (bit 0) cleared (commit(false)) or set (commit(true)) | bit 0 set if all metadata writes succeeded | normally bit 0 clear (see next section) |
| blocknr (8,8) | 0 | own location | 0 | 0 |
| uuid (16,16), magic (32,8 = 06142003 octal), version (40,4 = 1 or 2; accepted 1..2, meta.c:185-196) | written | not rewritten | unchanged | unchanged |
| policy_name (44,16), policy_hint_size (60,4), policy_version (272,12) | zero | rewritten from cmd, which holds what was read from disk | replaced by the running policy's values (write_hints) | values of the last clean stop; zero if never stopped cleanly |
| metadata_space_map_root (64,128) | disk_sm_root then zeroes | current root | same | root of the last commit |
| mapping_root (192,8) | empty array | current array root | same | last commit |
| hint_root (200,8) | 0 | cmd->hint_root | root of the newly built hint array | hints of the last clean stop, ignored on load because unclean |
| discard_root (208), discard_block_size (216,8), discard_nr_blocks (224,8) | empty bitset, 0, 0 | flushed bitset root | size and bits from the running target | stale; load feeds all false |
| data_block_size (232,4), metadata_block_size (236,4 = 8), cache_blocks (240,4) | table value, 8, 0 | cache_blocks = current | same | last commit |
| compat, compat_ro, incompat (244,248,252) | not set by the writer (zero) | never written | unchanged | unchanged |
| read_hits, read_misses, write_hits, write_misses (256..271) | 0 | cmd->stats (the values loaded at open) | current counters (save_stats, target.c:956-973) | values of the last clean stop |
| dirty_root (284,8; version 2 only) | empty bitset | flushed bitset root | a new bitset from the in-core bits | stale |

- `__save_sm_root` copies the space map's `disk_sm_root` (size from `dm_sm_root_size`) into the 128-byte `metadata_space_map_root` buffer, which `__copy_sm_root` writes whole: linux:drivers/md/dm-cache-metadata.c:308-327.
- Commit order: flush dirty bitset (v2), flush discard bitset, `dm_tm_pre_commit` (all other blocks), save sm root, then the superblock written last by `dm_tm_commit`: meta.c:673-722. Shadowed blocks mean a crash before the superblock write leaves the previous transaction.
- Feature support masks are all 0 (`DM_CACHE_FEATURE_COMPAT_SUPP`, `_COMPAT_RO_SUPP`, `_INCOMPAT_SUPP`: linux:drivers/md/dm-cache-metadata.h:50-52); no writer path sets a feature bit. The compat mask is not used to refuse (lvm2-cache.md `## kernel: open`).

## cache: CLEAN_SHUTDOWN, when set and cleared (dm_cache_commit)

- Cleared and flushed to disk at every metadata object open (table load), before any IO: `metadata_open` -> `__begin_transaction_flags(cmd, clear_clean_shutdown)` -> `dm_bm_flush`: linux:drivers/md/dm-cache-metadata.c:787-792, :620-637. This is its only caller of that helper in the lines read. `clean_when_opened` keeps the value found on disk (:508).
- `dm_cache_commit(cmd, clean)` commits and re-reads the superblock (`__begin_transaction`, which resets `changed`): meta.c:1619-1637, :614.
- `commit(cache, false)` callers: the batcher's `commit_op`, only when `changed` (target.c:1802-1810), and the status message without NOFLUSH and not suspended (target.c:3195-3210, unconditional).
- `commit(cache, true)` only from `sync_metadata`, in postsuspend and only in CM_WRITE mode: target.c:2779-2833. It passes `!r1 && !r2 && !r3` (dirty bitset, discard bitset, hints), so a failed metadata write leaves bit 0 clear.
- Code reading, not observed: after a clean suspend and a resume of the same table (no reopen), bit 0 stays set on disk until the next commit that has a change. Cache writes only set the in-core dirty bit (target.c:615-622 set_dirty), so a crash in that window would leave CLEAN_SHUTDOWN set with a stale dirty bitset. `unobserved` at run time.

## cache: mapping entries (mapping_bits, unpack_value, __remove)

- Value = oblock << 16 | flags, le64; low 16 bits are flags: linux:drivers/md/dm-cache-metadata.c:732-750 pack_value/unpack_value. Flags: M_VALID = 1, M_DIRTY = 2 (meta.c:50-60).
- Insert (promotion): `pack_value(oblock, M_VALID)`: meta.c:1253-1268 __insert, target.c:1250-1262.
- Remove (demotion, invalidation, resume truncation of blocks past the origin end): `pack_value(0,0)` = 0: meta.c:1227-1240 __remove; target.c:1263-1275, :1500-1510, :3040-3050 truncate_oblocks.
- Order on demotion: the removal is committed before the cache block is reused (`continue_after_commit` + `schedule_commit`): target.c:1280-1297; invalidation likewise: :1545-1554.
- Format time: empty array; resize at first preresume appends zero entries (lvm2-cache.md `## kernel: format`; target.c:3057-3075 cache_preresume, :3023-3037 resize_cache_dev).

## cache: dirty bits and discard bitset

- While running, dirtiness is only in core (`cache->dirty_bitset`): set by writes in writeback mode (target.c:767-776 remap_to_cache_dirty) and by promotion with overwrite; cleared after writeback, demotion and clean promotion (target.c:1188-1222). None of these touches the metadata, so writeback of a block leaves no on-disk change until postsuspend.
- Postsuspend writes them: v1 rewrites the M_DIRTY bit of each entry that differs (`__set_dirty_bits_v1` -> `__dirty`), v2 deletes and rebuilds the whole bitset: meta.c:1518-1601; target.c:2719-2731.
- Discard bitset on disk is written only at postsuspend: resize to the in-core size then set or clear every bit: target.c:2733-2758 write_discard_bitset; meta.c:1107-1165. `discard_block_size` = the cache block size, doubled while origin_size / it > 16384: target.c:2381-2400 calculate_discard_block_size.

## cache: clean stop, sequence

- postsuspend: stop background work, drain, then in CM_WRITE `sync_metadata`: dirty bitset, discard bitset, save_stats, write_hints, commit(clean): target.c:2779-2833. No writeback of dirty blocks happens at suspend: a cleanly stopped writeback cache can hold dirty blocks (LVM-CACHE-088). Reading such a volume must use the cache.
- Periodic commit: `do_waker` every `COMMIT_PERIOD` (HZ, 1 s) schedules a commit; it writes only if `changed`: target.c:238, :1905-1913. REQ_PREFLUSH and REQ_FUA bios complete after the next commit: :1760-1766, :1815-1823.

## cache: failure states (needs_check)

- `metadata_operation_failed` aborts the transaction (`dm_cache_metadata_abort`), sets NEEDS_CHECK, then read-only mode: target.c:916-941.
- `dm_cache_metadata_set_needs_check` changes the superblock buffer and unlocks it without `dm_bm_flush`; the mode switch then makes the block manager read-only: meta.c:1737-1760, target.c:902. Whether bit 1 reaches the disk: `unobserved`.
- With the flag set the cache cannot enter write mode (target.c:875-898); in non-write mode postsuspend writes nothing.

## cache: hints (hints_array_initialized)

- Written only by write_hints at clean shutdown: name (1..15 characters, else -EINVAL), version, then, if the policy's hint size is nonzero, the old array is deleted and a new array of `cache_blocks` le32 hints built: linux:drivers/md/dm-cache-metadata.c:1682-1710.
- `hints_array_initialized` = `hint_root && policy_hint_size`; load-only (reader-cache.md `## check: policy name, policy version, policy_hint_size`): meta.c:1310-1320.
- lvm2 flushes by switching to the `cleaner` policy; a suspend under it therefore records that policy's name, version and hints (code reading from write_hints using the running policy; run time `unobserved`).

## cache policies: name, version, hint size (mq_policy_type, smq_policy_type, dm_cache_policy_get_name)

- v7.3 policy sources (`dm-cache-policy.c`, `dm-cache-policy-smq.c`) are not in the source set; today's version numbers and hint size are `unobserved` here. There is no `dm-cache-policy-mq.c` in the v7.3 files cached.
- v3.12: `mq` = name "mq", version 1.0.0, hint size 4; the alias `default` is a separate type with no `real`, so a table naming `default` records "default": linux v3.12 drivers/md/dm-cache-policy-mq.c (mq_policy_type, default_policy_type), dm-cache-policy.c:145-150.
- v4.4: `mq` (mq.c:1432-1438) version 1.4.0; `smq` (smq.c:1711-1717) 1.0.0; `default` in smq.c (:1719-1726) has `real = &smq_policy_type`, so it records "smq" with the version of the alias or of the real type (`dm_cache_policy_get_version` not read: `unobserved`). Hint size 4 for all.
- v4.7 (mq.c removed): `smq` 1.5.0, `mq` alias in smq.c (:1779-1785) 1.5.0 **without** `real`, so it records "mq"; it runs as smq in mq-compatibility mode (:1762-1767). `default` has `real = &smq` and records "smq": dm-cache-policy.c:145-153.
- `cleaner` (v4.4, v4.7 dm-cache-policy-cleaner.c:436-442): version 1.0.0, hint size 4.

## cache: data placement (remap_to_cache)

- Cache block `cblock` starts at sector `cblock * sectors_per_block` of the cache data device (shift when the block size is a power of two, multiply otherwise); the offset within the block is `bio sector mod sectors_per_block`: linux:drivers/md/dm-cache-target.c:726-742.

## readers only (one line each)

- `__load_mappings`, `__load_mapping_v2`, `dm_cache_load_mappings`, `dm_bitset_cursor_begin` use: load path, see lvm2-cache.md `## kernel: open`, reader-cache.md `## check: dirty bitset (version 2) and bitset form` (meta.c:1363-1505). Added detail: a failed hint cursor advance only drops hints; a failed mapping or dirty cursor advance fails the load (meta.c:1462-1486). A dirty block past the origin end fails preresume with -EFBIG, a clean one is removed from the metadata (target.c load_filtered_mapping, :3040-3050).
- `__setup_mapping_info`: value sizes of the mapping array (8) and hint array (4, only when the policy has hints); writes nothing: meta.c:291-306.
- Passthrough resume needs `clean_when_opened` (target.c:2980-2992).

## writecache: variants and defaults

- SSD (`s`) or pmem (`p`) is chosen by the table; lvm2 picks `p` only for a pmem cachevol (lvm2-writecache.md `## activation: kernel table line`). One on-disk format, version 1.
- `HIGH_WATERMARK` 50 and `LOW_WATERMARK` 45 are percentages of used blocks, kept only in memory as free-list counts `(n_blocks * (100 - pct) + 50) / 100`: linux:drivers/md/dm-writecache.c:22-23, :2230-2231, :2637-2645. Not stored in the superblock.
- `start_sector` moves the superblock, entries and data: wc.c superblock write adds `wc->start_sector` (:550-572); resume reads from it (:980-995). lvm2 never emits it.

## writecache: entry and superblock commits (writecache_flush, writecache_flush_work)

Superblock: magic (0,4) 0x23489321, version (4,4) 1, block_size (8,4), n_blocks (16,8), seq_count (24,8); entry at 64+16*i: original_sector (0,8), seq_count (8,8); little-endian (lvm2-writecache.md `## kernel: superblock layout`).

| field | first use (init_memory) | on write | on commit | on writeback, discard | clean stop | left by a crash |
|---|---|---|---|---|---|---|
| sb magic, version, block_size, n_blocks | written once, magic last | never | never | never | unchanged | unchanged |
| sb seq_count | 0 | unchanged | +1 (FUA write in SSD mode) | unchanged | last value | last committed value |
| entry original_sector | all ones | origin sector | unchanged | unchanged (stale) | as before | may name a write that never committed |
| entry seq_count | all ones | the current superblock seq_count (= uncommitted) | unchanged; it becomes committed because the superblock moves past it | set to all ones | dirty entries stay committed | uncommitted ones have seq_count >= superblock |

- A new entry gets `(sector, wc->seq_count)` in one 16-byte assignment (`write_original_sector_seq_count`): linux:drivers/md/dm-writecache.c:434-446, :1383-1500. `clear_seq_count` changes only seq_count: :426-432.
- `writecache_flush` (:795-857): flush the uncommitted entries (newest back to the first committed); SSD: write the dirty metadata regions, wait for them, wait for data writes, preflush the SSD (`ssd_commit_flushed` :496-548); then `seq_count++`, write the superblock (first max(4096, block_size) bytes from start_sector, FUA: :550-572); then free older committed entries with the same original_sector and flush those (their seq_count becomes all ones).
- Triggers: REQ_FUA write (pmem path), flush bio (SSD: via the flush thread :1285-1323), `uncommitted_blocks >= autocommit_blocks` or the autocommit timer (`writecache_flush_work` :859-866), the `flush` message, suspend, and writeback meeting an uncommitted entry.
- SSD mode overwrites a committed entry that is not being written back in place (`overwrote_committed`, :1437-1460): the entry keeps its old seq_count, so a crash can leave new data with an old entry. If no free entry exists the write goes to the origin (`direct_write`).
- Duplicate original_sector with different seq_count can exist (older entry under writeback, or pmem); resume keeps the newest committed one (lvm2-writecache.md `## kernel: resume`).

## writecache: writeback

- Selects from the oldest end of the LRU while free + in-flight <= low watermark, or `writeback_all`, or older than max_age; uncommitted entries are committed first: linux:drivers/md/dm-writecache.c:1935-2100 writecache_writeback.
- SSD: kcopyd copies cache -> origin; a tail beyond the origin end is clipped, a block wholly beyond it is completed without copying (:1886-1933). The endio thread preflushes the origin unless FUA mode, frees each entry (seq_count all ones) and then commits that metadata: :1714-1788. After a copy error entries are not freed.
- Ordering: the origin is durable before the entry is freed, so a crash leaves either a committed entry (redo) or a freed one.

## writecache: discard and messages (writecache_message)

- Discard frees every entry in the range not under writeback, then commits the metadata; the superblock seq_count is not incremented: linux:drivers/md/dm-writecache.c:882-915. SSD: run by the flush thread, then forwarded to the origin (:1285-1315).
- Messages: `flush` (commit, then write back everything; EBUSY if suspended, EIO on error), `flush_on_suspend`, `cleaner` (sets flush_on_suspend and both watermarks to n_blocks, so everything is written back; new writes to uncached blocks go to the origin), `clear_stats`: :1113-1210. None stores a flag on disk.
- After a complete flush or cleaner: every entry seq_count all ones (original_sector keeps the old value), superblock seq_count > 0 (LVM-WCACHE-011).

## writecache: clean stop (suspend)

- `writecache_suspend` (:926-958): stop timers, `writecache_flush` (commit), write back everything only if `flush_on_suspend`, wait for writeback; pmem also flushes CPU cache. No clean flag exists: a clean stop and a crash after a commit look the same on disk, and dirty entries remain unless written back.

## writecache: constructor and load (writecache_ctr, writecache_read_metadata)

- Writes to disk only through init_memory when magic and version are both zero (lvm2-writecache.md `## kernel: superblock init`, `## kernel: superblock checks`). `writecache_read_metadata` only reads (:980-995): one line, reader-writecache.md.
- `wc_memory_entry`, `wc_memory_superblock`: structures above (:58-80).

## Corrections to other traces

- lvm2-cache.md `## kernel: open`: "set_needs_check writes flags to the superblock immediately" - it only modifies the buffer; no flush there (meta.c:1737-1760).
- lvm2-cache.md `## kernel: commit and clean shutdown`: the clear of CLEAN_SHUTDOWN happens at metadata open (meta.c:787-792), not when a write transaction starts; the `commit(false)` paths are resolved above.
- lvm2-cache.md `## --cachemetadataformat`: the table/disk version mismatch is resolved: the disk value wins (meta.c:588-615 runs after meta.c:775-792).
- lvm2-writecache.md `## kernel: commit and flush`: the seq_count of a new entry, writeback and freeing are resolved above.
- Catalog, not a trace: LVM-CACHE-108 says that from v4.6 `mq` is an alias that records smq; at v4.7 the alias has no `real` and records "mq" (agrees with LVM-CACHE-116).
