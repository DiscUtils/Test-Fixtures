# Reader trace: Linux v7.3 dm-writecache (reader-writecache)

Pointers are `linux:drivers/md/dm-writecache.c:<line> <symbol>` at tag v7.3. Table line: `writecache <s|p> <origin dev> <cache dev> <block size> <#opt> <opts...>`; the constructor parses in that order (writecache_ctr :2221; mode :2300-2327, origin and cache device after it, block size :2362-2380, optional args :2386-2491). The lvm2 text side (segment keys) is not this unit; see the last section.

On-disk structures: `wc_memory_entry` {original_sector le64 @0, seq_count le64 @8}, 16 bytes: linux:drivers/md/dm-writecache.c:62-64 struct wc_memory_entry. `wc_memory_superblock` = a union of {magic le32 @0, version le32 @4, block_size le32 @8, pad le32 @12, n_blocks le64 @16, seq_count le64 @24} and padding[8] (64 bytes), then entries[] at byte 64: :66-77 struct wc_memory_superblock. MAGIC 0x23489321 (bytes 21 93 48 23), VERSION 1: :58-59. In SSD mode the superblock is read from `start_sector` of the cache device: :980-994 writecache_read_metadata.

## kernel: SSD mode metadata read at load
- Mode `s` = SSD: :2300. memory_map_size = cache device bytes: :2362 area (`wc->memory_map_size = bdev_nr_bytes`), then less start_sector<<9: :2516. calculate_memory_size gives n_blocks and n_metadata_blocks; failure "Invalid device size": :2527-2531. Then only the first block (block_size bytes) is read: failure "Unable to read first block of metadata": :2568-2571 writecache_ctr.
- At resume the whole metadata area (metadata_sectors) is read: :1011-1012 writecache_resume. Read error: writecache_error "unable to read metadata" (error state) and the entries area is filled with 0xFF (every entry original_sector -1, seq_count -1, free): :1013-1021.
- The superblock copy is `copy_mc_to_kernel`; failure "Hardware memory error when reading superblock": :2574-2579 (hardware-error path, unobserved on plain SSD).

## kernel: superblock initialise-when-zero
- Condition: `magic == 0 && version == 0` (both zero): :2580. Then init_memory; failure "Unable to initialize device": :2581-2585. Superblock re-read after it.
- init_memory writes: padding[0..7] = 0, version 1, block_size = table block size, n_blocks = from calculate_memory_size over memory_map_size, seq_count 0, every entry original_sector -1 and seq_count -1, flush, then magic last, flushed: :2141-2170 init_memory. So pad (bytes 12..15) and bytes 32..63 are 0. Only the 64-byte header and 16*n_blocks bytes of entries are written; data blocks are untouched.
- Magic 0 with version non-zero (or magic non-zero with version 0): the init branch is not taken; the magic check refuses (magic 0) or the version check refuses (version 0): :2580, :2594, :2600.

## kernel: superblock magic check
- `magic != 0x23489321`: "Invalid magic in the superblock", -EINVAL, the table load is refused: :2594-2598 writecache_ctr. Zero magic with zero version is not an error (initialised, above).

## kernel: superblock version check
- `version != 1`: "Invalid version in the superblock", -EINVAL, refused: :2600-2604. After the magic check; version 0 with a valid magic fails here.

## kernel: superblock block size check
- `sb.block_size != table block size`: "Block size does not match superblock", -EINVAL, refused: :2606-2610.

## kernel: table block size checks
- Block size parsed with `%u%c` (a single number), must be >= 512, <= PAGE_SIZE and a power of two, else "Invalid block size": :2368-2375. PAGE_SIZE is 4096 on x86; other architectures `unobserved`.
- Smaller than the logical block size of the origin or the cache bdev: "Block size is smaller than device logical block size": :2376-2381.

## kernel: n_blocks size check
- offset = n_blocks*16; `offset/16 != n_blocks` -> "Overflow in size calculation": :2612-2618. offset += 64 with a wrap check (same error), offset rounded up to block_size, data_size = n_blocks*block_size with a division check, `!offset` and `offset+data_size < offset` (same error): :2619-2628 (error text :2617).
- `offset + data_size > memory_map_size`: "Memory area is too small", -EINVAL: :2629-2633. memory_map_size already excludes start_sector (SSD).
- Only an upper bound is checked: n_blocks smaller than the device could hold, or 0, passes here; metadata_sectors = offset>>9 and block_start follow from the superblock n_blocks: :2635-2636. What happens with n_blocks 0 later (writecache_alloc_entries :960-978 with a zero-size vmalloc_array, the resume loop) is `unobserved`.
- Layout the reader derives: metadata area = round_up(64 + 16*n_blocks, block_size); data block i at metadata_size + i*block_size: :2622, :2636, :397-405 memory_data.

## kernel: calculate_memory_size
- n_blocks = device_size / (block_size + 16), decreased until round_up(64 + 16*n, block_size) + n*block_size <= device_size: :2106-2125 calculate_memory_size.
- n_blocks 0: -ENOSPC (ctr says "Invalid device size"): :2113-2114. n_blocks too big for size_t arithmetic: -EFBIG: :2115-2118. Index bit-field (47 bits on 64-bit) overflow: -EFBIG: :2127-2130. Also a bitmap-bit count > 2^31: "Invalid device size": :2535-2540.
- A cache device that cannot hold one metadata block plus one data block is refused as "Invalid device size".

## kernel: entry reading on resume (committed, uncommitted, free)
- wc->seq_count = superblock seq_count (0 if the memory read errors): :1032-1042 writecache_resume.
- Committed means entry seq_count < wc->seq_count, unsigned 64-bit: :790-793 writecache_entry_is_committed.
- Uncommitted (seq_count >= sb seq_count): if seq_count != -1 the entry is erased (clear_seq_count writes -1 into seq_count only, original_sector stays) and need_flush is set; in both cases the entry goes to the freelist: :1067-1075; clear_seq_count :426-432. The origin keeps its old data.
- Committed: looked up by original_sector in the tree; none found: inserted: :1076-1080.
- Duplicate original_sector with equal seq_count: writecache_error(-EINVAL, "two identical entries, position %llu, sector %llu, sequence %llu"): the cache goes to the error state, and the loop continues (the old entry is then freed and the new one inserted, since old > new is false): :1081-1094. Old seq_count > new: the new (lower) is erased (goto erase_this): :1086-1090, :1070. Old < new: the old is freed, the new inserted, need_flush: :1091-1094.
- need_flush: all metadata marked dirty and committed: :1098-1101.
- original_sector is not compared with the origin device size at load or resume (data_device_sectors is read :1006 and not used in the loop). A committed entry beyond the origin end is kept; the effect when it is written back is `unobserved`.
- Hardware-error variant (DM_WRITECACHE_HANDLE_HARDWARE_ERRORS, needs pmem and copy_mc): per-entry copy_mc_to_kernel, an unreadable entry is treated as free and writecache_error set: :1043-1066. Not on plain SSD builds; configuration dependent.

## kernel: discard of a range
- writecache_discard frees the entries in [start,end) found by original_sector (writecache_free_entry), uncommitted ones adjust the counter, and commits: :882-912. An entry freed has seq_count -1 afterwards (writecache_free_entry :750; whether original_sector is also rewritten is `unobserved`, body not read).

## kernel: commit, sequence count and writeback (runtime)
- Commit/flush increments the in-memory seq_count and writes it with the entries to the superblock; in SSD mode only dirty parts of metadata are written (dirty bitmap): :790-860 writecache_flush region, :859 writecache_flush_work; body `unobserved`.
- Dirty committed entries are the only copy of the current data until written back; the flush message (writecache_message :1192, process_flush_mesg :1107-1145, returns -EBUSY if suspended and -EIO in error state :1119-1124) and the cleaner option (activate_cleaner: :1172 message, :2647-2648 ctr) write them to the origin.

## kernel: start_sector option
- `start_sector N` (needs one more argument): `%llu%c` one number, must fit sector_t and be < cache device sectors, else "Invalid optional argument": :2397-2407. SSD: the metadata read starts at start_sector :986; data I/O adds it :525, :563; memory_map_size reduced :2516. pmem: memory_map and size shifted: :338-339.
- Whether lvm2 ever passes it is not in this unit.

## kernel: pmem mode
- Needs a synchronous DAX device, else -EOPNOTSUPP "Asynchronous persistent memory not supported as pmem cache": :2500-2504. Claim failure "Unable to map persistent memory for cache": :2507-2511.
- Mode `p` with a kernel without DM_WRITECACHE_HAS_PMEM (CONFIG_ARCH_HAS_PMEM_API and CONFIG_FS_DAX, :40-42): -EOPNOTSUPP "Persistent memory or DAX not supported on this system": :2302-2314. Otherwise pmem_mode, writeback_fua default true: :2303-2306.
- Same superblock read in place (no first-block read), same init-when-zero, magic, version, block size and n_blocks checks: :2574-2633. Resume does not read metadata from disk in pmem mode, only invalidates the cache: :1009-1010.
- `fua`, `nofua` only in pmem mode; in SSD mode "Invalid optional argument": :2459-2470. `pause_writeback` refused in pmem mode: :2473-2478.

## kernel: constructor optional arguments
- Count 0..18 else "Invalid number of feature args": :2234-2236.
- high_watermark, low_watermark: `%d%c`, 0..100, else "Invalid optional argument": :2408-2423; 0 and 100 accepted. After parsing, `high < low`: "High watermark must be greater than or equal to low watermark", -EINVAL: :2493-2497. Defaults 50 and 45: :22-23 HIGH_WATERMARK, LOW_WATERMARK.
- writeback_jobs `%u`: :2424-2428. autocommit_blocks `%u`: :2429-2433. autocommit_time `%u` ms, > 3600000 invalid: :2434-2444. max_age `%u` ms, > 86400000 invalid: :2445-2455. cleaner (no value): :2456-2458. metadata_only (no value): :2471-2472. pause_writeback `%u` ms, > 60000 invalid: :2473-2484.
- fua and nofua together: no cross-check, the later one sets writeback_fua (both mark writeback_fua_set): :2459-2470; pmem only.
- Unknown option, an option missing its value (`opt_params >= 1` false) or a malformed number: "Invalid optional argument": :2485-2491.
- Watermark conversion: freelist_high_watermark = (n_blocks*(100-high)+50)/100, low likewise: :2638-2645.

## kernel: error states
- writecache_error sets wc->error once (first code kept) and logs: :447-452. writecache_has_error :454.
- In error state: flush message -EIO (:1123), flush bio WC_MAP_ERROR (:1506), discard/other maps error (:1530); resume itself carries on after setting the error.
- A load-time failure sets ti->error and the table load fails (dtr): :2665-2670 bad_arguments, bad.
- Status prints the error count first (:2682, writecache_status :2673) and the table form of the options in the order start_sector, high_watermark, low_watermark, writeback_jobs, autocommit_blocks, autocommit_time, max_age, cleaner, fua/nofua, metadata_only, pause_writeback: :2726-2746.

## no code here (lvm2 only, not dm-writecache.c)
- check: writecache segment text keys (origin, writecache, writecache_block_size, high_watermark, low_watermark, writeback_jobs, autocommit_blocks, autocommit_time, fua, nofua, cleaner, max_age, metadata_only, pause_writeback, writecache_setting_key/val) and their import refusals: lvm2:lib/writecache/writecache.c `_writecache_text_import`; the kernel has no such keys. `unobserved` here.
- check: LV status flags WRITECACHE, WRITECACHE_ORIGIN, LV_CACHE_VOL, the origin variants (linear, striped, raid) and the LV layout: lvm2 text only; the kernel sees opaque origin and cache block devices. `unobserved` here.
- check: table line built from the segment (mode p or s by lv_on_pmem, option count, omitting cleaner/max_age on older kernels): lvm2:lib/writecache/writecache.c `_writecache_add_target_line`. `unobserved` here; the kernel side is the optional-argument rules above.
