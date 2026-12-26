# Trace: kernel-vdo-index (linux v7.3, dm-vdo indexer "UDS")
Source `linux`. `I:` = drivers/md/dm-vdo/indexer/, `V:` = drivers/md/dm-vdo/. All integers little-endian except where noted. `unobserved` = not settled by the code read in this unit. Write side only; the load checks are in `reader-vdo` (`## check: UDS index region`); geometry block and vdoformat are in `lvm2-vdo`.

## base: index of an lvm2-default VDO volume (dense, 256 MB, dedup on)
- lvm2 defaults: deduplication 1, sparse index 0, index memory = minimum 256 MB (lvm2:lib/config/defaults.h:166,171,174). Parameters handed to UDS: offset = (index region start - bio_offset)*4096, size = index region blocks*4096, memory_size and sparse from the geometry, nonce = geometry nonce; no zone_count and no read_threads (V:dedupe.c:2191-2199 vdo_make_hash_zones at :2410).
- Zone count = online CPUs / 2, clamped 1..16 (I:config.c:282 normalize_zone_count). So the save-slot layout and volume-index split depend on the writing host's CPU count.
- Geometry (I:config.c:228, I:geometry.c:56): bytes_per_page 32768, record_pages_per_chapter 64, chapters_per_volume 1024, sparse 0, records_per_page 1024, records_per_chapter 65536, delta lists per chapter 1024 (10 bits), chapter address bits 22, payload bits 6, index_pages_per_chapter 6, pages_per_chapter 70, bytes_per_volume 2348843008 (71680 pages + 1 header page). Config values: cache_chapters 7, volume_index_mean_delta 4096, sparse_sample_rate 0 (I:config.h:20-22).
- Index in 4096-byte blocks, relative to its first block (I:index-layout.c:221 compute_sizes; arithmetic reproduced here, not observed on an image): layout header 0; config 1; volume 2..573449 (573448 blocks); save slot 0 at 573450, slot 1 at 626288 (52838 blocks each); seal 679126; total 679127 blocks (2781704192 bytes). Inside a slot: header +0, index page map +1 (3 blocks), volume index zones from +4 (floor(52321 / zones) each), open chapter (513 blocks) after them, remainder free.
- Region start_block values on disk are device blocks: with the index at block 1 of the data device (as `reader-vdo` and the invariants locate it), header 1, config 2, volume 3, saves 573451 and 626289, seal 679127 (I:index-layout.c:428 initialize_layout: next_block = offset / 4096).

## index creation (kernel, table load of a new volume or `index-create`)
- Path: V:dedupe.c:2992 vdo_start_dedupe_index -> :2062 open_index -> uds_open_index(UDS_CREATE) -> I:index.c:1149 uds_make_index (new) -> I:index-layout.c:1688 uds_make_index_layout -> :798 create_index_layout. Messages: index-close, index-create, index-disable, index-enable (V:dedupe.c:2969-2980).
- Guards: device smaller than offset+size, or size smaller than total_size -> -ENOSPC (I:index-layout.c:1663, :1709).
- Write order (create_index_layout): (1) both save headers, type UNSAVED (:638 discard_index_state_data); (2) config block (:748); (3) layout header/super block (:775 save_layout). Each writer is synced and flushed on free (I:io-factory.c uds_free_buffered_writer). The super block is last.
- Not written: the volume region (old chapter pages of a previous index stay, rejected by their nonce), the volume header page, the seal block (declared in the region table only), save-slot bodies.
- No save is made at creation: until the first save both slots are UNSAVED.

## structure: layout header block (region table + super block), and SUPER_VERSION_CURRENT
- Writer I:index-layout.c:709 write_layout_header; once at creation; never updated by the kernel. Clean stop and crash leave it unchanged. Rest of the 4096-byte block is zero-filled (I:io-factory.c flush_previous_buffer).
- Region header (24 bytes, :520 encode_region_table): magic u64@0 = 0x416c6252676e3031 (bytes "10ngRblA"), region_blocks u64@8 = total index blocks, type u16@16 = 1 (SUPER), version u16@18 = 1, region_count u16@20 = 7, payload u16@22 = 104 (120 for version 7).
- 7 regions x 24 bytes from @24: start_block u64, block_count u64, u32 = 0, kind u16, instance u16 (65535 = sole). Order (:659 make_layout_region_table): header (kind 1), config (100), index (101, instance 0), volume (201), save (202, 0), save (202, 1), seal (102).
- Super data from @192: magic_label 32 bytes "*ALBIREO*SINGLE*FILE*LAYOUT*001*"; nonce_info 32 @224; nonce u64 @256; version u32 @264 = 3; block_size u32 @268 = 4096; index_count u16 @272 = 1; max_saves u16 @274 = 2; u32 0 @276; open_chapter_blocks u64 @280; page_map_blocks u64 @288; version 7 only: volume_offset u64 @296, start_offset u64 @304.
- nonce_info (:279 create_unique_nonce_data): T (realtime ns, 8), R (random u32), then T, R, first 8 bytes of T. nonce = bytes 4..11 (LE u64) of murmurhash3_128(nonce_info, seed from 0xa1b1e0fc) (:298 hash_stuff: seed = s ^ (s >> 27)).
- Sub-index ("volume") nonce, not stored in the layout: hash_stuff(nonce+1, 16-byte buffer {u64 sub_index start_block, u16 0, zeros}), retried with ~nonce+1 if 0 (:371 define_sub_index_nonce). It is the nonce in chapter index pages and volume index headers.
- Variants: the kernel creates only version 3 (SUPER_VERSION_CURRENT = 3, :97). Version 7 (volume reduced by one chapter) is accepted and used for offsets but not produced by this driver; accepted set 3 and 7 (:1239, read_super_block_data, read side only).

## structure: index config block (INDEX_CONFIG_MAGIC)
- Writer I:config.c:174 uds_write_config_contents, via I:index-layout.c:748; written once at creation at index block 1; never updated by the kernel.
- @0 "ALBIC" (5), @5 version (5): "06.02" if super version < 4, else "08.02". @10 record_pages_per_chapter u32 = 64; @14 chapters_per_volume = 1024; @18 sparse_chapters = 0; @22 cache_chapters = 7; @26 unused = 0; @30 volume_index_mean_delta = 4096; @34 bytes_per_page = 32768; @38 sparse_sample_rate = 0 (32 if sparse); @42 nonce u64 = geometry nonce. 06.02 ends at 50; 08.02 adds remapped_virtual u64 @50 and remapped_physical u64 @58. Rest of block zero.
- A kernel-created index is always 06.02; 08.02 goes only with super version 7 (converted volumes).

## structure: index save slot header (write_index_save_layout)
- Writer I:index-layout.c:574 write_index_save_layout -> :540 write_index_save_header. One 4096-byte block at the slot start, rest zero.
- UNSAVED form (creation; invalidation before a new save): region header magic, region_blocks = slot size, type 4, version 1, region_count 3, payload 24; regions: header (kind 1), index page map (301), free space (kind 0) = all the rest (:598 reset_index_save_layout). Payload: timestamp 0, nonce 0, version 0, u32 0.
- SAVE form: type 2, region_count = 3 + zones (+1 if free blocks > 0), payload 64. Regions: header, page map, volume index zones (kind 302, instance = zone), open chapter (303), free (0) (:459 make_index_save_region_table, :978 instantiate_index_save_layout).
- Payload after the regions: timestamp u64 (realtime, milliseconds), nonce u64, version u32 = 1, u32 0, state signature s32 = -1, version_id s32 = 301, newest_chapter u64, oldest_chapter u64, last_save u64, 8 zero bytes.
- Save nonce (:824 generate_index_save_nonce) = hash_stuff(volume nonce + 1, {u64 timestamp, u64 0, u32 version, u32 0, u64 slot start_block}).

## write_index_save_layout: save sequence, clean stop, crash, create_index_layout
- When: I:index.c:1305 uds_save_index, only if need_to_save. It is set by any index request (:627), or at open when nothing was loaded (need_to_save = !loaded). Callers: suspend with save (I:index-session.c:412) and close of a not-suspended session (:545).
- dm-vdo: a normal (flushing) suspend, including the one before table removal, is VDO_ADMIN_STATE_SAVING -> save (V:dm-vdo-target.c:2084; V:dedupe.c:2489 initiate_suspend_index). A noflush suspend only flushes the session: no save. index-close saves. A crash saves nothing.
- last_save = newest_virtual_chapter - 1, or U64_MAX (NO_LAST_SAVE) if newest is 0.
- Sequence (:1068 uds_save_index_state): pick the slot with the smallest valid timestamp, invalid = 0, first wins (:958), so a new index writes slot 0 then alternates; overwrite its header with the UNSAVED form and sync (:631); write open chapter; volume index zones; index page map; then the SAVE header last (commit point).
- Crash states: before the invalidate, both old saves intact; during the body, that slot is UNSAVED with partly new data and the other slot is the newest valid save; after the header, the new save. A failed write cancels in memory only (:1061), leaving UNSAVED on disk.

## find_latest_uds_index_save_slot
- Read-only selection (I:index-layout.c:855): valid = zone_count > 0, timestamp != 0, matching save nonce; newest wins, else UDS_INDEX_NOT_SAVED_CLEANLY. Used by load (reader trace) and by the discard below.

## structure: discarded open chapter (state left after use of a loaded or saved index)
- has_saved_open_chapter is set on a successful load or save. The first chapter close afterwards writes 4096 zero bytes over the first block of the latest save's open-chapter region, before writing the chapter (I:index.c:672 close_chapters; I:index-layout.c:882 uds_discard_open_chapter). The slot header stays SAVE; load then fails at the "ALBOC" magic and rebuilds (no fallback to the older slot).
- A crash before any chapter close leaves the older save fully loadable although records were added in memory; the volume is unchanged, so the state is consistent.
- Replay/rebuild (I:index.c:1070 rebuild_index, :1022 replay_volume) writes nothing; the next save does.

## structure: index page map save (PAGE_MAP_MAGIC)
- Writer I:index-page-map.c uds_write_index_page_map: "ALBIPM02" (8), last_update u64 @8, then u16 entries @16, count = chapters_per_volume * (index_pages_per_chapter - 1) (1024*5 = 5120; 10256 bytes, 3 blocks), indexed by physical chapter * 5 + page; entry = highest delta list on that page (the last page's is not stored).
- Updated only in memory, at each chapter write (I:volume.c:1097 write_index_pages -> uds_update_index_page_map) and at rebuild; last_update = virtual chapter of the latest update. New index: all zero until the first chapter closes. On disk only at save; a crash leaves the previous save's map. Bytes past the last block written are whatever an earlier save left.

## structure: open chapter save (OPEN_CHAPTER_MAGIC)
- Writer I:open-chapter.c:290 uds_save_open_chapter: "ALBOC" (5), "02.00" (5), record_count u32 @10 = sum of size - deletions, then 32-byte records @14, interleaved by zone (record 1 of each zone, then record 2), deleted records skipped. Max size 14 + 65536*32 = 2097166 bytes (513 blocks). Remainder of the last block zero; later blocks keep older content.
- New index saved with no records: count 0. Updated only at save.

## structure: index record and record name (UDS_RECORD_NAME_SIZE, BYTES_PER_RECORD)
- Record = name 16 + data 16 = 32 bytes (I:indexer.h:92-94, I:geometry.h:65). Name = murmurhash3_128(4096-byte block, seed 0x62ea60be) (V:data-vio.c:1833).
- Data written by dm-vdo (V:dedupe.c:2884-2888): version u8 = 2 (UDS_ADVICE_VERSION), mapping state u8, PBN u64 LE (10 bytes). The content of bytes 10..15: unobserved.

## structure: name byte split and chapter delta list (VOLUME_INDEX_BYTES_OFFSET, uds_hash_to_chapter_delta_list)
- I:hash-utils.h: volume index bytes 0..7 (big-endian u64), chapter index bytes 8..13 (big-endian 48-bit), sample bytes 14..15 (big-endian).
- Chapter delta list = (chapter bytes >> address_bits) & (2^list_bits - 1); address = low address_bits (22 and 10 by default).
- Volume index: address = vi bytes & (2^address_bits - 1); list = (vi bytes >> address_bits) % list_count (I:volume-index.c:127-137). Sample (sparse only): sample bytes % 32 == 0.
- Open chapter hash slot = chapter bytes % slot_count (in memory only).

## structure: record page (chapter close, uds_close_open_chapter)
- Path: zone full -> I:index.c:672 close_chapters -> I:open-chapter.c:273 uds_close_open_chapter -> :201 fill_delta_chapter_index -> I:volume.c:1246 uds_write_chapter.
- Collation: record i (0..records_per_chapter-1) from zone i % zones, slot 1 + i / zones, page i / 1024. A missing or deleted slot is replaced by a copy of the last record of a full zone, which is not added to the chapter index; record pages therefore hold no empty slot and can hold duplicates. Zone capacity = records_per_chapter / zones.
- Each page (I:volume.c:1182 encode_record_page, :1158 encode_tree): 1024 records sorted by name bytes, stored as an implicit binary search tree (node k, children 2k+1 and 2k+2, filled in order). Fills all 32768 bytes; no header, checksum or nonce.

## structure: volume pages and chapter placement (uds_init_index_geometry, uds_map_to_physical_chapter, uds_chapters_to_expire)
- Volume region: page 0 (32768 bytes) is the header page; this driver never writes it (only write_index_pages and write_record_pages create volume buffers). Chapter c (physical), page p is at byte 32768 * (1 + 70c + p): index pages p 0..5, record pages 6..69.
- Physical chapter = virtual % chapters_per_volume (I:geometry.c:103). Reduced geometry (odd chapter count, converted volume) remaps one virtual chapter; kernel writes into such an index follow the same function.
- Write order per chapter (I:volume.c:1246): all index pages, then all record pages, then one sync+flush. No ordering among pages and no commit marker: a crash can leave a chapter with a mix of old and new pages (rebuild detects this through per-page nonce and vcn, I:volume.c:1269 probe_chapter).
- Expiry is in memory only (I:geometry.c:150: 0 while newest < chapters_per_volume, else 1; 0 or 2 around a remapped chapter); uds_forget_chapter drops cache, the old pages stay on disk until overwritten (I:volume.c:1049). oldest/newest reach disk only through a save header.

## structure: chapter index page (uds_pack_open_chapter_index_page, POST_FIELD_GUARD_BYTES)
- Writer I:volume.c:1097 write_index_pages -> I:chapter-index.c:122 -> I:delta-index.c:704 uds_pack_delta_index_page.
- Header 20 bytes packed: nonce u64 @0 (sub-index nonce), virtual_chapter_number u64 @8, first_list u16 @16, list_count u16 @18.
- Offset table from bit 160: list_count+1 fields of 19 bits (LSB-first bit fields), each a bit offset from the page start; entry 0 = 160 + 19*(list_count+1). Lists follow, bit-packed. Last 7 bytes all ones (POST_FIELD_GUARD_BYTES = 7).
- Bytes between the last list and the guard are not initialised by the writer (dm_bufio_new buffer): content is unspecified.
- Entry: value (record page number, 6 bits), then delta from the previous key, then a 16-byte name if it is a collision (delta 0 and not first). Delta code with mean 65536: min_bits 16, min_keys 20110, incr_keys 45426; delta < min_keys is stored in 16 bits, else 16 bits of ((d - min_keys) % incr) + min_keys, then (d - min_keys) / incr zero bits and a 1 (I:delta-index.c:280, :1655, :1305).
- Overflow: a list that does not fit a page, or lists left after the last page, lose all entries of one list at a time until the rest fit; warning only (I:chapter-index.c:122-226). A chapter index page can have list_count 0 (page still written).

## structure: volume index save (DELTA_LIST_SIZE, MI5-0005 / MI6-0001, DI-00002)
- Parameters (I:volume-index.c:197-275, DELTA_LIST_SIZE = 256), default dense: list_count 262144, address_bits 20, chapter_bits 10, mean_delta 4080 (min_bits 12, incr 2828, min_keys 1268). Tags: 'm' dense, 'd' non-hook, 's' hook (I:volume-index.c:1231-1270).
- Writer I:volume-index.c uds_save_volume_index, one region per zone. Dense stream: sub-index header (40 bytes): "MI5-0005", volume nonce u64 @8, virtual_chapter_low u64 @16, high u64 @24, first_list u32 @32, list_count u32 @36; then list_count u64 flush chapters; then delta header (40 bytes): "DI-00002", zone_number u32, zone_count u32, first_list u32, list_count u32, record_count u64, collision_count u64; then list_count u16 list sizes in bits (I:delta-index.c:1116); then, per non-empty list, 8-byte save info {tag u8, bit_offset u8 (start % 8), byte_count u16, list index u32} + byte_count bytes (:1086); then an 8-byte guard: 'z' followed by 7 zeros (:1187).
- Sparse: "MI6-0001" (8) + sparse_sample_rate u32, then non-hook headers+flush+sizes, hook headers+flush+sizes, then non-hook list data, hook list data, guard.
- Zones split lists as ceil(list_count / zones) each, last one the remainder (I:delta-index.c:345).
- Bits before bit_offset and after the list in the first and last data byte are neighbouring memory: unspecified.
- Values: new index saved: flush chapters 0, chapter low/high 0, counts and sizes 0. high = open chapter, low = high - chapters_per_volume + 1 (0 until full), raised further by early expiry when a zone exceeds its bit budget (I:volume-index.c:619). flush chapter values are set on lazy flush of a list (:492-506). Entry value = virtual chapter & 1023.
- Updated on disk only at save.

## Items that only read
- read_super_block_data (I:index-layout.c:1193): load only; see reader-vdo.
- find_latest_uds_index_save_slot: selection only (section above).

## Variants and lvm2 selection
- Index memory 256/512/768 MB: 64/128/192 record pages per chapter; N GB: 256 record pages and 1024*N chapters (I:config.c:228). Sparse: chapters x10, sparse = 19/2 x base, sample rate 32. Reduced configurations: one chapter fewer. lvm2 defaults: 256 MB, dense, not reduced, super 3, config 06.02.
- Older forms (super version 1, config 06.01) are not written by linux v7.3 (userspace releases; see catalog cases, not traced here).

## Corrections to other traces
- None found.
