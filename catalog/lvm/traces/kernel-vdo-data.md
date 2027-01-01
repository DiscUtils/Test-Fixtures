# Trace: kernel-vdo-data (linux v7.3, drivers/md/dm-vdo = `K/`): what the kernel stores, when, in what order

Writer trace for the data side (not the UDS index). All multi-byte integers are little-endian; structures are `__packed`. Block = 4096 bytes, sector = 512. Pointers `linux:K/<file>:<line> <symbol>`. The lvm2 default route formats with the kernel (`DEFAULT_VDO_USE_KERNEL_FORMAT 1`, lvm2:lib/config/defaults.h:172), so the defaults select geometry 5.0, super block 12.0, volume version 67.0, component 41.0, layout 3.0, recovery journal state 7.0 and block format 3 (RECOVERY_JOURNAL_2), slab depot 2.0, block map 2.0 and page 4.1, compressed block 1.0.

## CRC used by the geometry and super blocks
- `vdo_crc32(buf) = crc32(0, buf, len) ^ ~0` with the kernel's non-inverting crc32 (linux:K/encodings.h:1285 vdo_crc32). This is **not** zlib/IEEE CRC32, which seeds with 0xFFFFFFFF: an edited block must be re-summed with seed 0 and a final inversion (in Python: `zlib.crc32(buf, 0xFFFFFFFF)`).

## format: order of writes (kernel route)
- Trigger: block 0 all zero at load -> `vdo_format` (linux:K/vdo.c:542 initialize_vdo, :447 vdo_format): nonce = current time in microseconds, random uuid; config {logical, physical from table, slab_size from table, slab_journal_blocks 224, recovery_journal_size 32768}. `VDO_NO_SPACE` -> error "Minimum required size for VDO volume", nothing written.
- Pre-load phases (linux:K/dm-vdo-target.c:1490 pre_load_callback): (1) `vdo_clear_layout` zeroes block 1 (first index block), the whole block map partition and the whole recovery journal partition (linux:K/vdo.c:971); (2) super block (state NEW) with PREFLUSH|FUA; (3) geometry block with PREFLUSH|FUA (linux:K/vdo.c:1030, :1074). Crash before (3): block 0 still zero, the next load formats again. The geometry block is written only here; no later path rewrites it.
- Not written at format: slab journals, reference count blocks (old device content stays). The load then runs the depot in FORMATTING: the slab summary (all 64 blocks) is written from initial values (linux:K/slab-depot.c:4630 load_slab_summary), then the super block is saved as DIRTY.

## geometry block (block 0)
Written once by `vdo_encode_volume_geometry` (linux:K/encodings.c:298), version 5 (`VDO_DEFAULT_GEOMETRY_BLOCK_VERSION`, K/encodings.h:67).

| off | size | field | value at format |
|---|---|---|---|
| 0 | 8 | magic | "dmvdo001" |
| 8 | 4 | header id | 5 (VDO_GEOMETRY_BLOCK) |
| 12 | 4+4 | version major, minor | 5, 0 |
| 20 | 8 | header size | 101 (whole structure including magic and CRC) |
| 28 | 4 | unused | 0 (release_version in old volumes) |
| 32 | 8 | nonce | format time, us |
| 40 | 16 | uuid | random |
| 56 | 8 | bio_offset | 0 |
| 64 | 4+8 | region 0 (index) id, start_block | 0, 1 |
| 76 | 4+8 | region 1 (data) id, start_block | 1, 1 + index_blocks |
| 88 | 4 | index mem | table index memory |
| 92 | 4 | unused | 0 |
| 96 | 1 | sparse | 0/1 |
| 97 | 4 | CRC (above) over 0..96 | |

- Version 4.0 (past form, pre-8.2 writers): no bio_offset, size 93, sparse at 88, CRC at 89 (linux:K/encodings.c:298; `GEOMETRY_BLOCK_HEADER_4_0` :48). `GEOMETRY_BLOCK_HEADER_5_0` :34. index_blocks = `uds_compute_index_size`/4096 (linux:K/encodings.c:1630 vdo_compute_index_blocks).

## super block (first block of the data region, D = 1 + index_blocks)
`vdo_encode_super_block` (linux:K/encodings.c:1479) -> `vdo_encode_component_states` (:1458). Everything lies in the first sector; the rest of the block is the buffer's remainder (content `unobserved`). Each save writes the block with PREFLUSH|FUA (linux:K/vdo.c:1074).

| off | size | field | format value / later updates |
|---|---|---|---|
| 0 | 20 | header: id u32 0, version 12.0, size u64 418 | constant |
| 20 | 4 | unused | copy of geometry.unused (0) |
| 24 | 8 | volume_version 67.0 (u32+u32) | constant |
| 32 | 8 | component version 41.0 | constant |
| 40 | 4 | state | 1 NEW; see states |
| 44 | 8 | complete_recoveries | 0; +1 after each repair except upgrade rebuild |
| 52 | 8 | read_only_recoveries | 0; +1 at each FORCE_REBUILD repair |
| 60 | 8 | logical_blocks | table; grows |
| 68 | 8 | physical_blocks | table; grows |
| 76 | 8 | slab_size | table (lvm2 default 2^19) |
| 84 | 8 | recovery_journal_size | 32768 |
| 92 | 8 | slab_journal_blocks | 224 |
| 100 | 8 | nonce | = geometry nonce |
| 108 | 20 | layout header: id 1, version 3.0, size 117 | |
| 128 | 8,8,1 | first_free, last_free, partition count 4 | see layout |
| 145 | 4×25 | partitions: id u8, offset u64, base u64 (written 0), count u64 | |
| 245 | 20 | recovery journal header: id 2, 7.0, size 24 | |
| 265 | 8,8,8 | journal_start, logical_blocks_used, block_map_data_blocks | 1, 0, 0 |
| 289 | 20 | slab depot header: id 3, 2.0, size 73 | |
| 309 | 7×8 | slab_blocks, data_blocks, ref_count_blocks, journal_blocks, flushing, blocking, scrubbing thresholds | fixed by format |
| 365 | 8,8,1 | first_block, last_block, zone_count | zone_count 0 at format; later the running physical zone count |
| 382 | 20 | block map header: id 4, 2.0, size 32 | |
| 402 | 4×8 | flat_page_origin 1, flat_page_count 0, root_origin, root_count 60 | constant |
| 434 | 4 | CRC over 0..433 | |

- Encoders: `pack_vdo_component` / `encode_vdo_component` (K/encodings.c:1165, :1176; `VDO_COMPONENT_DATA_41_0`, `VDO_VOLUME_VERSION_67_0`), `encode_layout` (:1028), `encode_recovery_journal_state_7_0` (:526), `encode_slab_depot_state_2_0` (:610), `encode_block_map_state_2_0` (:467). Sizes: `VDO_COMPONENT_DATA_SIZE` 414, `VDO_SUPER_BLOCK_FIXED_SIZE` 24.
- `record_vdo` (K/vdo.c:945) fills state, block map, journal, depot and layout from memory before every save (`vdo_save_components` :1093). A failed super block write marks it unwritable: no later write, so the disk keeps the last good copy.
- journal_start recorded: `journal->tail` when the journal was saved (clean stop); otherwise min(block_map_head, slab_journal_head) (linux:K/recovery-journal.c:883 vdo_record_recovery_journal).
- zone_count: `vdo_record_slab_depot` writes the running zone count, or the old count if it is 0 (K/slab-depot.c, vdo_record_slab_depot; decode :4257-4268).

### partition order in the encoded layout
- `encode_layout` walks a list that `allocate_partition` builds by prepending (K/encodings.c:846, :1028). At format the creation order is block map(0), summary(3), journal(2), depot(1), so the disk order is **1, 2, 3, 0**. `decode_layout` (:1060) also prepends, in disk order, so each load+save reverses it: 0, 3, 2, 1 after the first load, 1, 2, 3, 0 after the next. Physical grow rebuilds the list (1, 2, 3, 0 again). A reader must locate partitions by id.

## states: who writes which value
| value | written by |
|---|---|
| 1 NEW | format (`vdo_initialize_component_states`, K/encodings.c:1550) |
| 0 DIRTY | end of load, LOAD_PHASE_MAKE_DIRTY (K/dm-vdo-target.c:2348); resume from CLEAN/NEW (:2449); in memory only when recovery finishes (RECOVERING -> DIRTY cmpxchg, K/slab-depot.c:2767) |
| 2 CLEAN | suspend (not noflush) from DIRTY or NEW (K/dm-vdo-target.c:2097) |
| 3 READ_ONLY_MODE | read-only notifier: set state, save super block (K/vdo.c:1157) |
| 4 FORCE_REBUILD | not written by the kernel; user tool `vdoforcerebuild` |
| 5 RECOVERING | set in memory by `vdo_enter_recovery_mode` (K/vdo.c:1452); reaches disk only if a save (suspend) happens during recovery |
| 6 REPLAYING | never set (retained for upgrade, K/types.h:85) |
| 7 REBUILD_FOR_UPGRADE | not written by this kernel (no setter found) |

- Suspend leaves 2, 3, 4, 5, 7 unchanged and fails (UDS_BAD_STATE) for 6 or unknown. noflush suspend (`suspend_type` SUSPENDING, :2083) or an earlier suspend error skips the super block write (:2200).
- A load that fails with VDO_UNSUPPORTED_VERSION suspends without saving (:2878).
- Crash leaves: DIRTY with journal_start as of the last save; the load repairs.

## suspend, resume, clean stop: order
- Suspend phases (K/dm-vdo-target.c ~2124-2210 suspend_callback): packer drain (all non-empty bins written, K/packer.c:627) -> data vios -> dedupe -> flushes -> device flush -> logical zones -> block map (all dirty pages written) -> recovery journal -> slab depot (slab journal tails committed, dirty reference blocks, summary) -> wait for read-only entry -> super block.
- Resume writes only the super block (CLEAN/NEW -> DIRTY).

## recovery journal (partition id 2, 32768 blocks)
Block for sequence S is at partition offset + (S & (size-1)) (`vdo_compute_recovery_journal_block_number`, K/encodings.h). Sequence starts at 1, so the first block written is partition block 1. Tail >= 2^48 makes the volume read-only (K/recovery-journal.c:638).

Header (sector 0, 53 bytes; `advance_tail` :938, `write_block` :1371):
| off | size | field | written |
|---|---|---|---|
| 0 | 8 | block_map_head | at every commit, current value |
| 8 | 8 | slab_journal_head | at every commit |
| 16 | 8 | sequence_number | at block open |
| 24 | 8 | nonce | volume nonce |
| 32 | 1 | metadata_type | 3 (RECOVERY_JOURNAL_2); 1 = old format |
| 33 | 2 | entry_count | at every commit |
| 35 | 8 | logical_blocks_used | value when the block was opened |
| 43 | 8 | block_map_data_blocks | value when opened |
| 51 | 1 | check_byte | ((S / size) & 0x7f) \| 0x80 (K/recovery-journal.h) |
| 52 | 1 | recovery_count | low 8 bits of complete_recoveries |

Sectors 1..7 (`packed_journal_sector`): check_byte, recovery_count, entry_count u8, then up to 31 entries of 16 bytes (217 per block). A sector's three header bytes are set only when it is opened (`set_active_sector` :924); unopened sectors stay zero because `advance_tail` zeroes the whole block buffer. Sector 0 holds only the block header.

Entry (16 bytes, `packed_recovery_journal_entry`, K/encodings.h; `add_queued_recovery_entries` :1329): byte0 = operation(bits 0-1; 0 data remap, 1 block map remap) | slot_low(bits 2-7); byte1 = slot_high(bits 0-3) | pbn_high(bits 4-7); 2..5 pbn_low u32 (pbn of the **block map page** holding the slot); 6..10 mapping (new, block map entry format); 11..15 unmapping (old).

- Commit: the block is rewritten in place each time more entries arrive, with REQ_PRIO|PREFLUSH|SYNC|FUA (:1371). Entries are never rewritten after a block is full.
- Counters: block map remap -> block_map_data_blocks++; otherwise +1 if new state is mapped, -1 if old state was mapped (:1062 update_usages). Zero-block mappings count as mapped.
- After repair: tail = highest_tail + 1, new recovery_count; old blocks are not erased (:825 vdo_initialize_recovery_journal_post_repair; K/repair.c:252 finish_repair).
- Past form, type 1: 11-byte entries, 311 per block, 46 per sector (35 in the last); the kernel reads it for read-only rebuild only and never writes it (`packed_recovery_journal_entry_1`, `RECOVERY_JOURNAL_1_ENTRIES_PER_BLOCK`).

## write path: order for one 4 KiB write (crash windows)
1. Zero detection on the incoming data (K/data-vio.c:568): an all-zero block maps to {pbn 0, state 1}; a discard maps to {0, 0}. No data write.
2. Block map tree pages allocated if missing (own journal entry, see block map).
3. Hash `murmurhash3_128(data, 4096, seed 0x62ea60be)` (K/data-vio.c:1833; K/murmurhash3.c:33) feeds dedupe; the name is stored only in the UDS index, not in the data-side metadata.
4. Data or compressed block written with plain REQ_OP_WRITE (K/data-vio.c:1873 write_data_vio).
5. Recovery journal entry, committed with PREFLUSH|FUA (K/data-vio.c:1666 journal_remapping).
6. Slab journal entries: increment for the new pbn, then decrement for the old (skipped for pbn 0); reference counts updated in memory.
7. Block map leaf updated in memory (written later).
So a crash after (5) leaves journal ahead of slab journals, reference blocks and block map; after (4) only, the data block is unreferenced garbage.

## reference counts (in each slab, at slab start + data_blocks)
Slab layout: data blocks, then ref_count_blocks, then slab journal (`vdo_get_slab_journal_start_block`, K/encodings.h; K/slab-depot.c:3808). Defaults for 2^19: data 523934, ref 130, journal 224; flushing 168, blocking 208, scrubbing 222 (`vdo_configure_slab`, K/encodings.c:761). Slab count = depot partition blocks / slab_size, remainder unused; 0 -> VDO_NO_SPACE, > 8192 -> VDO_TOO_MANY_SLABS (:712).

Block = 8 sectors, each {commit_point u64, 504 × u8 count}; 4032 counts per block (`pack_reference_block` K/slab-depot.c:1137).
- commit_point = slab journal position: (sequence << 16) | entry_count, same in all 8 sectors of one write (torn write leaves them different).
- Count values: 0 free; 1..254 references; 254 = block map page (`increment_for_block_map` :1533 sets MAXIMUM_REFERENCE_COUNT); 255 = provisional, in memory for a block under allocation or read lock; packed as is, so it can persist after a crash. Load turns 255 back into 0 (:2245 count_valid_references). `decrement_for_data` (:1470) can set 255 when a read lock is held.
- Written: when the slab journal passes the flushing threshold (:1220 reclaim_journal_space), at drain (save/scrub/rebuild; :2393 drain_slab). Each write is REQ_OP_WRITE|PREFLUSH (:1185). Clean save writes only dirty blocks, and only for slabs with status REBUILT. REBUILDING writes all blocks of a slab that has references, journal entries or was written before. A never-used slab's ref blocks are never written (old content).
- When all dirty blocks are out, the summary entry becomes clean, load_ref_counts 1 (:1066 finish_reference_block_write).

## slab journals (per slab, 224 blocks)
Block for sequence S at journal start + (S % 224); sequence starts at 1.

Header 36 bytes (`packed_slab_journal_block_header`): head u64 @0, sequence u64 @8, recovery_point u64 @16 ((recovery seq << 16) | entry count, entry count expanded to 2n for increment, 2n+1 for decrement, K/slab-depot.c:882), nonce u64 @24, metadata_type u8 @32 = 2, has_block_map_increments u8 @33, entry_count u16 @34. Payload 4060 bytes at 36.

Entry 3 bytes (`packed_slab_journal_entry`): slab block number low 8, mid 8, high 7 bits | increment bit 7 (K/encodings.h vdo_pack_slab_journal_entry; `encode_slab_journal_entry` K/slab-depot.c:846).
- Without block map increments: up to 1353 entries.
- With any: flag 1, at most 1299 entries (bytes 36..3932) and a 163-byte bitmap at 3933..4095, bit n set = entry n is a block map increment (`full_slab_journal_entries`). Bitmap zeroed when the first such entry is added.
- Written when full or forced (recovery journal pressure, drain) with plain REQ_OP_WRITE (:744 write_slab_journal_block); head = current head. Partially filled blocks are written once; the buffer is not cleared, so bytes beyond entry_count may be stale entries of earlier blocks.
- The block counts only after the summary points at it. A clean stop commits the tail (`commit_tail` :805).
- Reopen after scrubbing: head = tail, nothing erased (:661). Read-only rebuild zeroes every slab journal with kcopyd (:3490 erase_next_slab_journal).
- Recovery replays journal entries into slab journals (K/repair.c:851 vdo_replay_into_slab_journals; K/slab-depot.c:964 expands the point) and then drains in RECOVERING.

## slab summary (partition id 3, 64 blocks)
16 zones × 4 blocks; block b of zone z at summary_origin + 4z + b; 2048 entries of 2 bytes per block; entry index = slab number.
Entry: byte0 tail_block_offset (slab journal: (last committed sequence + 1) % 224, i.e. `journal->summarized % size`, K/slab-depot.c:643-658); byte1 bits 0-5 fullness_hint, bit 6 load_ref_counts, bit 7 is_dirty (`slab_summary_entry`; `update_slab_summary_entry` K/slab-depot.c:361).
- hint: 0 if no free blocks, else free >> (log2(slab_size) - 6), minimum 1 (:215; `vdo_get_slab_summary_hint_shift`). Default slab: shift 13, empty slab 63.
- load_ref_counts is sticky (OR with previous). Set after journal head > 1, or after reference blocks were written.
- is_dirty: 1 after a slab journal commit (:636 update_tail_block_location), 0 after reference blocks are flushed.
- Initial: {0, 63, 0, 0}, all 16×8192 entries (:4178). On load for NEW or rebuild, the in-memory values replace the disk (not read); otherwise read, combined by the old zone count (entry n from zone n % old_zones), copied to all 16 zones and written back (`combine_summaries`, `finish_loading_summary` :4601).
- Each update writes one 4 KiB block with REQ_PREFLUSH in the zone's own region (:316 launch_write).

## block map pages and trees (root partition id 0, 60 blocks)
Page 4.1 (`vdo_format_block_map_page` K/encodings.c:387): version u32 4, u32 1 @0; nonce @8; pbn (own physical block) @16; 8 unused @24; initialized u8 @32; 3 unused @33; 812 × 5-byte entries @36..4095.
Entry: byte0 = mapping_state (bits 0-3) | pbn high nibble (bits 4-7); bytes 1..4 pbn low u32. State 0 unmapped, 1 uncompressed, 2..15 compressed slot 0..13. pbn 0 state 1 = zero block.

Addressing (K/block-map.c:2237 vdo_find_block_map_slot, :2965-2972): leaf page number = lbn / 812; tree = page number % 60; index within the tree = page number / 60; leaf slot = lbn % 812; each level up: slot = index % 812, index /= 812.
- Height: 5. On disk: root page at root_origin + tree (in the root partition), three interior levels and the leaf in slab data blocks. The fifth level is an in-memory pseudo-root whose entry 0 points at the root (pbn VDO_INVALID_PBN, never written; `make_segment` :2354).
- A fresh volume has 60 zeroed root blocks and no tree pages.
- Allocation on the first write that needs a page (not for discard or read, :2206): take a data block, journal entry with operation 1 (slot = parent's slot, mapping {new pbn, 1}), slab journal increment (refcount 254), then set the parent entry (:2083 finish_block_map_allocation). A new child page is formatted initialized=false in memory.
- Interior (tree) page write (:1666 write_page): the first write of a never-initialized page is followed by a second write of the same page with initialized=1 (torn-write protection): after a crash between them the on-disk page has initialized=0 and counts as empty. Where write_page sets the flag before the first submit, the copy in the vio was taken earlier, so the first image carries 0.
- Leaf pages (page cache): initialized is set to 1 before the write (:1067). A BAD/INVALID page read is reformatted in memory (:729), written only if later dirtied.
- Flush: dirty pages age out by era, `block_map_maximum_age` journal blocks (table parameter "block map era length", K/dm-vdo-target.c:908), and at cache pressure and drain; the recovery journal block stays locked until the page is written (`vdo_update_block_map_page` :3211).
- Block map state in the super block never changes (`vdo_record_block_map` :2934).
- Repair rewrites leaf pages from the journal and, on rebuild, unmaps invalid entries (K/repair.c:389, :1083), then flushes the block map before loading the depot (:902).

## packer and compressed blocks
- Compression: `LZ4_compress_default` into at most 4059 bytes (K/data-vio.c:1764; accepted if 0 < size < 4060). Otherwise written uncompressed. Table `compression` off: never.
- Packing (K/packer.c:562 vdo_attempt_packing, :498): 16 bins by default; a bin is written when the next fragment does not fit, when it has 14 fragments or is full, or on flush/suspend (:627). A bin with one fragment is abandoned and written uncompressed (`write_bin` :423).
- Block (`compressed_block_header`): version 1.0 (u32 1, u32 0) @0; sizes u16[14] @8; fragments packed back to back from offset 36 (4060 bytes, `VDO_COMPRESSED_BLOCK_DATA_SIZE`). Slot 0 is the writer's (agent) fragment already at offset 36; others appended in order (`pack_fragment` :389). Unused slots have size 0. Bytes after the last fragment are stale buffer content (not cleared).
- Each fragment's mapping = {pbn of the compressed block, state 2 + slot}. Written once with REQ_OP_WRITE; never rewritten in place.

## recovery and rebuild: what gets written
Order (K/repair.c): journal read -> block map pages updated -> block map flush (:902) -> depot load (LOADING_FOR_RECOVERY or FOR_REBUILD, :886) -> (rebuild: recount from the block map, :420 process_slot, :625) -> block map flush (:351) -> depot drain (:324, RECOVERING or REBUILDING) -> finish_repair (:252): complete_recoveries++ (not for upgrade), journal re-initialized -> super block saved DIRTY by MAKE_DIRTY. Then, for recovery, scrubbing replays each dirty slab journal into reference counts (K/slab-depot.c:2859 apply_block_entries) while the volume is RECOVERING.

## grow logical
- Prepare builds a new forest in memory (`vdo_prepare_to_grow_block_map` K/block-map.c:3039). `grow_logical_callback` (K/dm-vdo-target.c:2555) saves the super block with the new logical_blocks **first**, then swaps forests. No block map page is written by the grow itself.
- A table whose logical size is larger than the stored one is accepted at load and stored (:1383 decode_from_super_block). A shrink is refused. Read-only volumes refuse growth.

## grow physical
- Prepare (:1849, :1793 grow_layout): new layout with the same start and block map/journal/summary sizes; journal and summary move to the new end. Needs old + summary + journal <= new size (VDO_INCREMENT_TOO_SMALL) and at least one more whole slab (`vdo_prepare_to_grow_slab_depot`); not in recovery or read-only mode.
- Commit (:2705 grow_physical_callback): copy recovery journal, copy slab summary (kcopyd) -> super block with new layout, physical_blocks, depot last_block -> use new slabs -> summary_origin moves. Crash before the super block write leaves the old layout intact. The old journal and summary blocks become slab space and are not erased. The depot first_block and slab config never change.

## slab depot growth and zone limits
- `MAX_VDO_PHYSICAL_ZONES` 16 and `MAX_VDO_SLABS` 8192 size the summary partition: 64 blocks regardless of the zone count. `vdo_update_slab_depot_size` sets last_block = new_last_block.

## Base layout (kernel-formatted default)
Block 0 geometry; blocks 1..D-1 index; block D super block; [D+1, D+61) block map roots; slab depot from D+61; recovery journal ends at P-64; summary [P-64, P) with P = physical_blocks; unused gap after the last whole slab (K/encodings.c:921 vdo_initialize_layout, :876 make_partition; partition offsets are physical block numbers).

## Sites covered (functions that only read: one line)
- `decode_*` (`decode_layout`, `decode_block_map_state_2_0`, `decode_recovery_journal_state_7_0`, `decode_slab_depot_state_2_0`, `vdo_decode_component_states`, `vdo_decode_super_block`, `decode_u32_le`, `vdo_decode_slab_journal_entry`): readers, no write; see reader-vdo (layout order effect above).
- `page_is_loaded` (block-map.c): reader; its in-memory reformat is noted under block map.
- `find_recovery_journal_head_and_tail`, `parse_journal_for_recovery`, `get_entry`, `validate_heads`, `validate_recovery_journal_entry`, `vdo_is_valid_recovery_journal_sector`, `is_valid_journal_point`, `apply_journal_entries`, `finish_loading_journal`: readers (reader-vdo).
- `get_load_type`, `replaying`/`VDO_REPLAYING`, `LOAD_PHASE_LOAD_DEPOT`, `requires_repair`, `vdo_describe_state`: load dispatch, readers; writers of the states are in the state table.
- Constants and types (`constants.h`, `encodings.h` structures, `RS_SHARED`, `VDO_ZERO_BLOCK`, `VDO_MAPPING_STATE_*`, `VDO_METADATA_*`, state enum values, `packed_vdo_config`): laid out in the sections above. `vdo_compute_index_blocks`: geometry. `full_slab_journal_entries`, `slab_journal_payload`: slab journals. `murmurhash3_128`: write path. `thread_count_config`: table only, nothing stored except zone_count in the depot state. `initialize_vdo`: format trigger. `vdo_is_mapped_location`, `vdo_is_state_compressed`: entry predicates, no write.

## Corrections to other traces
- reader-vdo and lvm2-vdo say "CRC32" for geometry and super block: it is `vdo_crc32` (seed 0, final inversion), not zlib CRC32 (K/encodings.h:1285).
- lvm2-vdo "Journal blocks of a fresh volume: unobserved" and "what the formatter writes to the root blocks is unobserved": both partitions are zeroed by `vdo_clear_layout` (K/vdo.c:971); slab journals and reference blocks are not written at format.
- lvm2-vdo "slab journals and ref counts are zeroed/initialized by vdo_load_slab_depot (was_new)": only the summary is written in FORMATTING (K/slab-depot.c:4630); journals are zeroed only by read-only rebuild (:3514).
- lvm2-vdo "partitions ... made in order" describes physical placement; the encoded order is different and alternates (above).

## Unobserved
- Bytes of the super and geometry blocks beyond the encoded structure.
- UDS index region (out of this unit).
- What `vdoforcerebuild` and userspace `vdoformat` write (vdo userspace, not traced here).
- Exact era/flush timing of block map and slab journal writes under load.
