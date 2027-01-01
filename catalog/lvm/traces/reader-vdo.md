# Reader trace: vdo (kernel dm-vdo load and recovery, lvm2 vdo segment import, vdo user tools)

Tags: linux v7.3 (`linux:` = `drivers/md/dm-vdo/`), lvm2 v2_03_44 (`lvm2:`), vdo 8.3.2.1 (`vdo:`, user tools in `utils/vdo`).
"Refuse" = the table load / activation fails. "Ignore" = no check in the code read. Where a stub disagrees with the code, the code is stated.
`VDO_ASSERT` failures log and return an error code (the load fails); they do not oops.
Not traced: LZ4 payload, UDS volume/chapter pages, dm table line parsing beyond what stubs name: `unobserved`.

## kernel: open path, geometry block and format-on-zero
- `linux:dm-vdo-target.c:1608` -> `linux:vdo.c:507 initialize_vdo` reads physical block 0 (`VDO_GEOMETRY_BLOCK_LOCATION`) at `vdo.c:535`.
- Block 0 all zero (`vdo.c:542 mem_is_zero`, 4096 bytes): `vdo.c:447 vdo_format` builds a fresh geometry and states and sets `needs_formatting` (`vdo.c:494`); written in PRE_LOAD_PHASE_FORMAT_* (`dm-vdo-target.c:1500-1520`: clear layout, save super block, save geometry). So a zeroed `_vdata` is kernel-formatted at first load (lvm2 `use_kernel_format`).
- Any non-zero byte: `vdo.c:547 vdo_parse_geometry_block`; failure fails the table load, never a format.
- vdo_format: nonce = `current_time_us()` (`vdo.c:451`), uuid random (`vdo.c:467`), slab_journal_blocks = DEFAULT_VDO_SLAB_JOURNAL_SIZE, recovery_journal_size = DEFAULT_VDO_RECOVERY_JOURNAL_SIZE, slab_size = table slab_blocks (`vdo.c:459-465`). `VDO_NO_SPACE` logs "Minimum required size" = 1 + data_region_start + 60 roots + journal + VDO_SLAB_SUMMARY_BLOCKS + slab_blocks (`vdo.c:475-488`). Geometry written: version 5, bio_offset 0, index region start 1, data region start 1 + index_blocks (`encodings.c:1657-1689`).

## check: geometry block magic
- `linux:encodings.c:355 vdo_parse_geometry_block`: first 8 bytes != "dmvdo001" (`encodings.c:303`) -> `VDO_BAD_MAGIC`, load refused. First check.

## check: geometry header id, version and size
- `encodings.c:359-366`: header major <= 4 validated against `GEOMETRY_BLOCK_HEADER_4_0` (`encodings.c:38`), otherwise `GEOMETRY_BLOCK_HEADER_5_0` (`encodings.c:25`), both `exact_size = true`.
- `encodings.c:170 vdo_validate_header`: id != VDO_GEOMETRY_BLOCK -> `VDO_INCORRECT_COMPONENT`; version differs (`validate_version` `encodings.c:131`, exact major and minor) -> `VDO_UNSUPPORTED_VERSION`; size smaller or larger -> `VDO_UNSUPPORTED_VERSION`. So major 1..4 is judged as 4.0 (3.0 fails), major >= 5 as 5.0 (6.0 fails), minor must be 0.
- header.size = sizeof(geometry_block) + sizeof(volume_geometry[_4_0]) (includes magic, header, CRC; `encodings.c:25-45`). The stub numbers 101 / 93 are `unobserved` (struct sizes not recomputed).
- After decode `VDO_ASSERT(header.size == offset + 4)` (`encodings.c:370`).

## check: geometry CRC32
- `encodings.c:372-376`: `vdo_crc32(block, offset)` (seed 0, final inversion; not zlib CRC32, `encodings.h:1285`) over all bytes before the stored little-endian u32; mismatch -> `VDO_CHECKSUM_MISMATCH`. It is the last check. Stub offsets 97 (v5) and 89 (v4) follow from the encode order (`encodings.c:305-345`: magic, packed header, unused u32, nonce u64, uuid 16, [bio_offset u64 v5], 2 x {u32,u64}, mem u32, u32 0, sparse byte); exact byte sums `unobserved`.

## check: geometry decoded fields (regions, bio_offset, index_config)
- `encodings.c:244 decode_volume_geometry`: unused u32 (ignored), nonce, uuid, bio_offset only if major > 4 (else 0), two regions {u32 id, u64 start_block}, mem u32, a skipped u32, sparse byte.
- Region ids and start blocks are NOT validated at parse: no id comparison, no overlap, order or device-bound check. `vdo_get_data_region_start` (`encodings.h:82`) is used as the super block location (`vdo.c:845`) and layout start + 1 (`encodings.c:1374`); a bad data start shows up as a super block header error or a layout/config error, not a geometry error.
- bio_offset: used at `dm-vdo-target.c:2670` (data partition pbn = partition->offset - bio_offset, growth path); other uses `unobserved`.
- index_config: mem and sparse only feed `vdo_compute_index_blocks` (`encodings.c:1630`) and the UDS parameters (`dedupe.c`); no range check at parse.

## check: super block location, header and size
- `vdo.c:841 vdo_load_super_block` reads one block at the data region start (`vdo.c:845`); decode in `vdo.c:812` -> `encodings.c:1504 vdo_decode_super_block`.
- `encodings.c:1513`: `vdo_validate_header(SUPER_BLOCK_HEADER_12_0, exact_size=false)`: id != 0 -> `VDO_INCORRECT_COMPONENT`; version != 12.0 -> `VDO_UNSUPPORTED_VERSION`; size < minimum (`encodings.c:117`) -> `VDO_UNSUPPORTED_VERSION`.
- `encodings.c:1517`: header.size > VDO_COMPONENT_DATA_SIZE + 4 -> `VDO_UNSUPPORTED_VERSION` "super block contents too large". The 418 / 419 edge assumes VDO_COMPONENT_DATA_SIZE = 414: `unobserved`.
- There is no magic in the super block; an all-zero block has id 0 and fails at version (0.0 != 12.0) -> `VDO_UNSUPPORTED_VERSION`.

## check: super block CRC32
- `encodings.c:1528-1538`: `vdo_crc32` (seed 0, final inversion; not zlib CRC32, `encodings.h:1285`) over `VDO_SUPER_BLOCK_FIXED_SIZE - 4 + VDO_COMPONENT_DATA_SIZE` bytes (always the full component size, not header.size), compared with the u32 after it; mismatch -> `VDO_CHECKSUM_MISMATCH`. Runs after the size check. Offset 434 per stub: `unobserved` arithmetic.
- Failure at PRE_LOAD_PHASE_LOAD_SUPER (`dm-vdo-target.c:1526`) refuses the table load; read-only mode is not entered.

## check: super block component states
- `encodings.c:1405 vdo_decode_component_states` (from `dm-vdo-target.c:1374`): volume_version != 67.0 -> `VDO_UNSUPPORTED_VERSION` (`encodings.c:1415`); then `decode_components` (`encodings.c:1366`) in order: vdo component (`encodings.c:1230`: version != 41.0 -> `VDO_UNSUPPORTED_VERSION`), layout (`encodings.c:1060`), recovery journal 7.0 (`encodings.c:550`, exact header), slab depot 2.0 (`encodings.c:641`, exact), block map 2.0 (`encodings.c:418`, exact). First failure wins.
- Block map state: `VDO_ASSERT(flat_page_origin == 1)` and `(flat_page_count == 0)` (`encodings.c:436-445`) -> assertion error, load refused; root_origin and root_count are not validated here.
- The vdo state u32 is copied unbounded (`encodings.c:1215`).

## check: layout partitions
- `encodings.c:1060 decode_layout`: header against `VDO_LAYOUT_HEADER_3_0` (id 1, version 3.0, `exact_size = false`, so a larger size passes; `encodings.c:1074`). Layout start = data region start + 1, size = config.physical_blocks (`encodings.c:1374`).
- `num_partitions > VDO_PARTITION_COUNT (4)` -> `VDO_UNKNOWN_PARTITION` "layout has extra partitions" (`encodings.c:1099`); fewer than 4 passes this step.
- `allocate_partition` (`encodings.c:846`) copies id, offset, count with no check against first_free/last_free, overlap, order or duplicate ids (`vdo_get_partition` returns the first match, `encodings.c:995`).
- Then each of the 4 REQUIRED_PARTITIONS must exist else `VDO_UNKNOWN_PARTITION` "layout is missing required partition %u" (`encodings.c:1121-1127`); an id outside 0..3 leaves one missing and is refused.
- Offset/count consistency with the journal, depot and block map: in `vdo_decode_recovery_journal`, `vdo_decode_slab_depot`, `vdo_decode_block_map` (`dm-vdo-target.c:1450-1470`), `unobserved` inside.

## check: vdo config validation
- `encodings.c:1438 vdo_validate_component_states` -> `vdo_validate_config` (`encodings.c:1257-1341`). Order; each `VDO_ASSERT` failure returns the assertion error unless noted:
  1. slab_size > 0; 2. power of two; 3. <= MAX_VDO_SLAB_BLOCKS (2^23); 4. slab_journal_blocks <= slab_size;
  5. `vdo_configure_slab` (`encodings.c:761`): `slab_journal_blocks >= slab_size` or meta_blocks `>= slab_size` -> `VDO_BAD_CONFIGURATION`; thresholds clamped (`encodings.c:798-802`);
  6. data_blocks >= 1; 7. physical_blocks > 0; 8. physical_blocks <= MAXIMUM_VDO_PHYSICAL_BLOCKS (2^36) else `VDO_OUT_OF_RANGE` (`encodings.c:1298-1303`);
  9. table physical size != config.physical_blocks -> `VDO_PARAMETER_MISMATCH` (`encodings.c:1305`);
  10. table logical size > 0: config.logical_blocks must be > 0 and equal else `VDO_PARAMETER_MISMATCH` (`encodings.c:1312-1323`);
  11. logical_blocks <= MAXIMUM_VDO_LOGICAL_BLOCKS (2^40); 12. recovery_journal_size > 0; 13. power of two.
- MIN_VDO_SLAB_BLOCKS (8192, `constants.h:67`) is not enforced in `vdo_validate_config`; a smaller power of two passes if metadata fits.
- Slab count limit (`vdo_configure_slab_depot`, `encodings.c:727-732`): 0 slabs -> `VDO_NO_SPACE`, > MAX_VDO_SLABS -> `VDO_TOO_MANY_SLABS`, on the format path only; at load the depot first/last come from the super block (`encodings.c:680-696`).
- The slab_config is stored in the depot state and used as decoded; `vdo_validate_config` does not compare it with `vdo_configure_slab` output. A rule since removed (slab_config "differs from computed -> refused"): `unobserved`.

## check: nonce match
- `encodings.c:1442`: geometry nonce != super block vdo.nonce -> `VDO_BAD_NONCE`, load refused; first check of `vdo_validate_component_states`, before the config.

## check: logical size against the table
- `dm-vdo-target.c:1386-1391`: super block logical_blocks < table logical_blocks: warning "Growing logical size" and the in-memory value is set to the table's; growth on resume `dm-vdo-target.c:2635-2657` (needs `next_entry_count == new size` else `VDO_PARAMETER_MISMATCH`; read-only -> `VDO_READ_ONLY`, `:1771`).
- Table smaller than config: `VDO_PARAMETER_MISMATCH` (step 10). Equal: passes.

## check: decode_vdo post-checks
- `dm-vdo-target.c:1414 decode_vdo`: block_map_maximum_age (table) > journal_length / 2 or == 0 -> `VDO_BAD_CONFIGURATION` (`:1426-1437`); then `vdo_decode_recovery_journal`, `vdo_decode_slab_depot`, `vdo_decode_block_map`, zones. Failure refuses the table load.

## kernel: vdo state dispatch at load
- `decode_from_super_block` sets `load_state = states.vdo.state` (`dm-vdo-target.c:1380`).
- Helpers (`types.h:99,110`): rebuild states = {FORCE_REBUILD, REBUILD_FOR_UPGRADE}; recovery states = {DIRTY, REPLAYING, RECOVERING}. `requires_repair` (`dm-vdo-target.c:2270`) = DIRTY, FORCE_REBUILD, REPLAYING, REBUILD_FOR_UPGRADE (not RECOVERING). `get_load_type` (`:2290`): rebuild states -> REBUILD_LOAD, recovery states -> RECOVERY_LOAD, else NORMAL_LOAD.
- `load_callback` LOAD_PHASE_LOAD_DEPOT (`:2326`): thread read-only (`vdo.c:1421`) -> result `VDO_READ_ONLY`, depot not loaded; else `requires_repair` -> `vdo_repair` (`repair.c:1691`); else `vdo_load_slab_depot` with FORMATTING if `was_new` (`:2259`), else LOADING (`:2342-2345`).
- LOAD_PHASE_MAKE_DIRTY (`:2348`): state set DIRTY and saved. Suspend: DIRTY or NEW -> CLEAN and saved (`:2096-2100`). Resume: CLEAN or NEW -> DIRTY and saved (`:2449-2454`).
- LOAD_PHASE_SCRUB_SLABS: recovery states -> `vdo_enter_recovery_mode` (`:2360-2362`).
- `handle_load_error` (`:2409`): rebuild state failing in MAKE_DIRTY -> drain journal and abort; `VDO_UNSUPPORTED_VERSION` in MAKE_DIRTY -> abort, no read-only; any other error -> "Entering read-only mode due to load error": `vdo_enter_read_only_mode`, result `VDO_READ_ONLY`.

## kernel: state VDO_DIRTY (0)
- `requires_repair` true: `vdo_repair` warns "Device was dirty, rebuilding reference counts" (`repair.c:1714`), reads the whole recovery journal (`repair.c:1729-1756`) and parses it for recovery (see check: recovery journal parse); depot RECOVERY_LOAD; `vdo_enter_recovery_mode` at scrub.

## kernel: state VDO_NEW (1)
- Written by format (`encodings.c:1618`). On load `was_new`: depot loaded with FORMATTING (slabs empty, no replay); not in `requires_repair`. DIRTY at MAKE_DIRTY, CLEAN at suspend.

## kernel: state VDO_CLEAN (2)
- No repair, NORMAL_LOAD. MAKE_DIRTY sets DIRTY; resume CLEAN -> DIRTY (`:2449-2454`).

## kernel: state VDO_READ_ONLY_MODE (3)
- LOAD_PHASE_LOAD_DEPOT returns `VDO_READ_ONLY` without loading slabs (`:2326-2335`); user I/O gets `VDO_READ_ONLY` (`data-vio.c:263`). Not in `requires_repair`. Suspend and resume leave it (`:2103`, `:2457`). Exit via `vdoforcerebuild` (state 4).
- Whether the table load itself reports success with the device read-only: `unobserved`.

## kernel: state VDO_FORCE_REBUILD (4)
- `requires_repair` true; rebuild state: `vdo_repair` warns "Rebuilding reference counts to clear read-only mode" and `read_only_recoveries++` (`repair.c:1708-1710`); journal parsed with `parse_journal_for_rebuild` (`repair.c:1400`); depot REBUILD_LOAD; reference counts rebuilt from the block map (`repair.c:420 process_slot`). Failure in MAKE_DIRTY aborts (`dm-vdo-target.c:2417`).

## kernel: state VDO_RECOVERING (5)
- Not in `requires_repair` (`:2270`) but in `vdo_state_requires_recovery` (`types.h:110`): normal load path with RECOVERY_LOAD and `vdo_enter_recovery_mode` at scrub (`:2360`): slabs scrubbed from slab journals, recovery journal not replayed by `vdo_repair`. Suspend and resume leave it (`:2105`, `:2459`). The stub text "load repeats the journal replay" does not match the code.

## kernel: state VDO_REPLAYING (6)
- `requires_repair` true (`:2275`); recovery state. Suspend and resume return `UDS_BAD_STATE` (`:2109-2112`, `:2465-2467`).

## kernel: state VDO_REBUILD_FOR_UPGRADE (7)
- `requires_repair` true; rebuild state; warns "Rebuilding reference counts for upgrade" (`repair.c:1711`); no `read_only_recoveries` increment.

## kernel: state values at or above VDO_STATE_COUNT
- Not rejected at decode (`encodings.c:1215`); falls to the normal load path (not repair, not recovery); suspend and resume `default:` -> `UDS_BAD_STATE` (`dm-vdo-target.c:2110`, `:2466`). VDO_STATE_COUNT = 8 per stub pointer `types.h:89` (not re-read). An earlier draft of LVM-INV-VDO-009 said "refused at load": `unobserved` as a refusal.

## kernel: complete_recoveries and read_only_recoveries
- Stored in the vdo component (`encodings.c:1215-1216`), not validated. `complete_recoveries` goes to `vdo_decode_recovery_journal` (`dm-vdo-target.c:1457`) as the journal recovery_count (blocks must carry it, see below). `read_only_recoveries` is incremented by FORCE_REBUILD (`repair.c:1710`); statistics `vdo.c:1660`.

## check: recovery journal parse (head and tail)
- `repair.c:1222 find_recovery_journal_head_and_tail`: for every block: header must pass `is_valid_recovery_journal_block(.., old_ok = true)` (`repair.c:1183`: nonce == journal nonce and recovery_count == journal recovery_count; type RECOVERY_JOURNAL_2 -> entry_count <= entries_per_block; type RECOVERY_JOURNAL (old) -> entry_count <= RECOVERY_JOURNAL_1_ENTRIES_PER_BLOCK; other types invalid) and block index == sequence mod size (`repair.c:1243`); otherwise skipped, no error. highest_tail = max sequence; block_map_head and slab_journal_head = max of headers.
- `repair.c:1550 parse_journal_for_recovery`: from min(heads) to highest_tail each block must be `is_exact_recovery_journal_block` (sequence == i); the first failing block ends the walk (`:1574-1576`, not an error). A block whose metadata_type differs from the head block's -> `VDO_CORRUPT_JOURNAL` + `vdo_enter_read_only_mode` (`:1577-1582`). Sectors 1..7 need `vdo_is_valid_recovery_journal_sector` (`encodings.h:944`: check_byte and recovery_count equal the header's, entry_count within the per-sector limit; old type: last sector has its own limit); an invalid sector ends the block (`repair.c:1596`); the walk continues only after a full block (`:1614`).
- No entries found: only `validate_heads` (`repair.c:1618`), nothing replayed (empty-journal dirty volume).
- Entries found and format is old type 1: `VDO_UNSUPPORTED_VERSION` "Recovery journal is in the old format" (`repair.c:1620-1624`); the rebuild path reads old format (`repair.c:1412`).
- `validate_heads` (`repair.c:1430`): block_map_head or slab_journal_head > tail -> `VDO_CORRUPT_JOURNAL` "Journal tail too early".
- `extract_new_mappings` (`repair.c:1452`) calls `validate_recovery_journal_entry` (`repair.c:751`): slot.pbn >= physical_blocks, slot.slot >= 812, invalid mapping or unmapping location, mapping or unmapping pbn not a physical data block -> `VDO_CORRUPT_JOURNAL`; BLOCK_MAP_REMAPPING with compressed state, zero pbn, or unmapping not (unmapped, zero) -> `VDO_CORRUPT_JOURNAL`; the volume goes read-only and the load fails (`repair.c:1475-1477`).
- Journal read error: `repair.c:1669 handle_journal_load_error`.

## check: recovery journal block formats and entry
- Super block journal state 7.0: `encodings.c:550` (journal_start, logical_blocks_used, block_map_data_blocks; no value checks here).
- Current type RECOVERY_JOURNAL_2 (stub: type 3, 16-byte entries, 217 per block, 31 per sector) vs old type 1 (11-byte entries, 311 per block, 46 per sector): `encodings.h:267-378`, numbers `unobserved`. Entry operation 0 DATA_REMAPPING, 1 BLOCK_MAP_REMAPPING (`types.h:119`); values 2..3 are not rejected; `vdo_get_journal_operation_name` returns "unknown journal operation" (`encodings.c:600`), and `validate_recovery_journal_entry` treats any operation other than BLOCK_MAP_REMAPPING as data (`repair.c:769`).

## check: recovery rebuild from the block map
- `repair.c:420 process_slot`: invalid location -> entry unmapped (`unmap_entry`, `:427-430`); unmapped -> ignored; zero-block pbn -> counted, no refcount (`:437`); pbn not a physical data block -> unmapped (`:440-446`); `vdo_adjust_reference_count_for_rebuild` failure -> unmapped (`:449+`, detail `unobserved`).

## check: block map page
- `encodings.c:401 vdo_validate_block_map_page(page, nonce, pbn)`: version != 4.1, `initialized == 0`, or header nonce != volume nonce -> `VDO_BLOCK_MAP_PAGE_INVALID`; else header pbn != block read -> `VDO_BLOCK_MAP_PAGE_BAD`; else VALID.
- `block-map.c:705 page_is_loaded`: BAD -> `VDO_BAD_PAGE` "Expected page %llu but got page %llu instead" returned to the I/O (`:717-725`); INVALID -> reformatted in memory as an empty page (`vdo_format_block_map_page`, `:728-729`), reads see unmapped. An earlier draft of LVM-INV-VDO-019's "VDO_BLOCK_MAP_PAGE_BAD and read-only" is not the code: the I/O error is `VDO_BAD_PAGE`; whether a data I/O error then puts the volume in read-only (`data-vio.c:1326-1351`: only when result is `VDO_READ_ONLY` or no user bio) is `unobserved`.
- Tree pages (`block-map.c:1409-1416`): same validity logic.

## check: block map entries
- Interior: `block-map.c:1776 is_invalid_tree_entry`: invalid location, compressed state, or mapped zero pbn -> invalid; below the leaf height also pbn must be a physical data block. Invalid -> `VDO_BAD_MAPPING` `abort_load` (`:1804-1810`, `:2282-2288`); the I/O fails, no read-only.
- Leaf: `block-map.c:3135`: valid location -> `vdo_get_physical_zone` (pbn out of range -> `VDO_OUT_OF_RANGE`, treated like bad); an invalid or out-of-range entry logs `VDO_BAD_MAPPING` "PBN %llu with state %u read from the block map was invalid"; reads return `VDO_BAD_MAPPING`, writes treat it as unmapped and continue (`:3163-3172`). Zero pbn with uncompressed mapped state is a valid zero mapping (`encodings.h:852-857`).
- Entry encoding: state 0 unmapped, 1 uncompressed, 2..15 compressed slot 0..13 (`types.h:152-153`); pbn = high4 << 32 | low32 (`encodings.h:841`).

## check: compressed block fragment read
- `linux:packer.c:46 vdo_get_compressed_block_fragment`: state not compressed, block header version != 1.0, slot >= VDO_MAX_COMPRESSION_SLOTS (14), cumulative offset of earlier slots >= 4060 (VDO_COMPRESSED_BLOCK_DATA_SIZE), or offset + size > 4060 -> `VDO_INVALID_FRAGMENT` (`packer.c:56-75`). A zero-size slot is not rejected here; `data-vio.c:1423 uncompress_data_vio` then fails `LZ4_decompress_safe` != 4096 -> `VDO_INVALID_FRAGMENT` (`data-vio.c:1437-1441`). The read I/O fails; no read-only.
- 4059 = VDO_MAX_COMPRESSED_FRAGMENT_SIZE per stub (`packer.h:32` not re-read).

## check: slab depot state decode
- `encodings.c:641 decode_slab_depot_state_2_0`: header exact; seven u64 slab_config fields, first_block, last_block, zone_count; size assertion. No partition consistency here; zone_count range (1..16) in `vdo_decode_slab_depot`: `unobserved`.

## check: slab reference blocks and slab journal on load
- `slab-depot.c:2272 unpack_reference_block`: sector commit_points differing -> warning "Torn write detected" only (`:2290-2297`); no refusal.
- `slab-depot.c:2492 finish_loading_journal`: tail block accepted only if metadata_type == SLAB_JOURNAL and nonce == allocator nonce, else the journal is taken as empty; head = summary is_dirty ? header.head : tail (`:2503-2514`).
- Scrub `slab-depot.c:2905 apply_journal_entries`: each block head..tail needs nonce match, type SLAB_JOURNAL, sequence == expected, entry_count <= entries_per_block, and with `has_block_map_increments` entry_count <= full_entries_per_block; else `VDO_CORRUPT_JOURNAL` "vdo_slab journal block for slab %u was invalid" -> `abort_scrubbing` (`:2936-2946`) -> read-only (`:2833`). `apply_block_entries` (`:2860`): entry.sbn > slab end - start -> `VDO_CORRUPT_JOURNAL`; a failed refcount change (`VDO_REF_COUNT_INVALID`, `:1446-1567`) is returned and aborts scrubbing. Entries already covered by the reference sector commit_point are skipped (`:1997`).
- Slab journal entry decode `encodings.c:823`: increment type from the tail bitmap only if `has_block_map_increments`. Slab summary states (`slab-depot.c:2556-2584`): `unobserved` in detail. Refcount values 0, 1..254, 255 provisional (`encodings.h:411-423`).

## check: UDS index region
- `dedupe.c:2992 vdo_start_dedupe_index(zones, create_flag)` is called from `dm-vdo-target.c:2374` only when table deduplication is on, with create = `was_new`. `open_index` (`dedupe.c:2062-2113`): `uds_open_index(UDS_CREATE or UDS_LOAD)`; error logged "Error opening index"; a LOAD failing with `-ENOENT` (`dedupe.c:2087`) sets create_flag and retries as a create; any other error sets index state/target closed and `error_flag` ("Setting UDS index target state to error"). An index failure never fails the VDO load nor sets read-only; dedupe stays off.
- Layout read `indexer/index-layout.c:1145-1162`: region table magic != REGION_MAGIC -> `UDS_NO_INDEX` (an all-zero region); version != 1 -> `UDS_UNSUPPORTED_VERSION`; unreadable regions -> `UDS_CORRUPT_DATA`. Super data (`:1235-1262`): magic_label != LAYOUT_MAGIC -> `UDS_CORRUPT_DATA`; version -> `UDS_UNSUPPORTED_VERSION`; sizes -> `UDS_CORRUPT_DATA`; `verify_region` (`:1269`) -> `UDS_CORRUPT_DATA`; save data size (`:1419`) -> `UDS_CORRUPT_DATA`; save version > 1 (`:1434`) or state version != 301 (`:1443`) -> `UDS_UNSUPPORTED_VERSION`. The stub pointer `index-layout.c:709` is the write path.
- Config (`indexer/config.c:95-164`): magic "ALBIC" must match; version "6.02" or "8.02" else `UDS_CORRUPT_DATA`; a saved config not matching the supplied one -> warning "Supplied configuration does not match save" and `UDS_NO_INDEX`. How `UDS_NO_INDEX` maps onto the `-ENOENT` retry branch: `unobserved`. Volume, chapter and open-chapter pages: `unobserved`.

## check: lvm2 vdo-pool segment import
- `lvm2:lib/vdo/vdo.c:208 _vdo_pool_text_import`. Required keys, each missing or malformed -> "Couldn't read '%s' for VDO segment." (`_bad_field` `vdo.c:33`), import fails, VG metadata unreadable: `data` (a name not found -> "Unknown logical volume"), `header_size`, `virtual_extents`, `minimum_io_size`, `block_map_cache_size_mb`, `block_map_era_length`, `index_memory_size_mb`, `max_discard`, `slab_size_mb`, `ack_threads`, `bio_threads`, `bio_rotation`, `cpu_threads`, `hash_zone_threads`, `logical_threads`, `physical_threads` (`vdo.c:215-288`).
- Optional: `use_compression`, `use_deduplication`, `use_metadata_hints`, `use_sparse_index`, `use_kernel_format` (`_import_bool` `vdo.c:39-56`: absent -> 0; present and not a uint -> `_bad_field`; nonzero -> 1); `write_policy` (absent -> auto; present but not accepted by `set_vdo_write_policy` -> `_bad_field`, `vdo.c:290-295`).
- `minimum_io_size` bytes >> 9 -> sectors on import (`vdo.c:246`). Pool gets `LV_VDO_POOL`, the data LV `LV_VDO_POOL_DATA` and hidden (`vdo.c:297-301`).
- No range validation of any value on import (threads, sizes, slab size, index memory); that is at lvcreate and activation (`lvm2:lib/metadata/vdo_manip.c`, `unobserved` beyond the stubs).

## check: lvm2 vdo-pool export
- `lvm2:lib/vdo/vdo.c:306-340 _vdo_pool_text_export`: always `data`, `header_size`, `virtual_extents`, `minimum_io_size` (sectors << 9), `block_map_cache_size_mb`, `block_map_era_length`, `index_memory_size_mb`, `max_discard`; only when set: `use_compression = 1` (`:318`), `use_deduplication = 1` (`:320`), `use_metadata_hints = 1` (`:322`), `use_sparse_index = 1` (`:331`), `use_kernel_format = 1` (`:333`).
- Export of `slab_size_mb`, the seven thread keys and `write_policy` lies past line 340: `unobserved`. `get_vdo_write_policy_name` (`lvm2:lib/metadata/vdo_manip.c:96-111`): sync, async, async-unsafe, auto; unknown value -> "auto" with a debug message. Whether `write_policy` is written when auto: `unobserved`.

## check: lvm2 vdo (virtual) segment import
- `lvm2:lib/vdo/vdo.c:77 _vdo_text_import`: `vdo_pool` missing or not a string -> `_bad_field`; `find_lv` fails -> "Unknown VDO pool logical volume %s."; `vdo_offset` not a uint32 -> `_bad_field` (offset 0 valid; no range check). Area 0 = pool LV at that offset, status `LV_VDO` (`vdo.c:95-98`). Export: `vdo_pool = "<name>"`, `vdo_offset = <extents>` (`vdo.c:111-112`).
- Activation: linear target onto the pool LV at `header_size + extent_size * vdo_offset` sectors (`vdo.c:123-145`). Virtual size = `virtual_extents * extent_size + 2 * header_size` (`lvm2:lib/metadata/vdo_manip.c:117-121`).

## check: lvm2 vdo status flags
- VG text flags `VDO`, `VDO_POOL`, `VDO_POOL_DATA` (`lvm2:lib/format_text/flags.c:107-109`) and `VDOFORMAT` (`flags.c:80`); `LV_VDOFORMAT` handled in `lib/metadata/vdo_manip.c:428,616` (set until the pool is formatted at first activation; `use_kernel_format` skips userspace `vdoformat`). Import consequences beyond the name mapping: `unobserved`.

## check: lvm2 header_size and virtual size arithmetic
- Import/export only stores the numbers; the sizing and rounding at creation (`vdo_manip.c:495`, `:590`, `:637`) are lvcreate behavior, `unobserved` here.

## check: vdo user tools
- `vdo:utils/vdo/vdoaudit.c`: `vdoAudit [--summary|--verbose] filename` sums block map references, compares them with slab reference counts and checks the slab summary against stored logical_blocks_used (help text `:76-90`); prints "audit summary for VDO volume '%s':" and "<n> reference count error(s)" (`:246-249`); per entry warnings "refers to previously referenced tree page" and "overflows reference count" (`:414-430`); "Reference mismatch for pbn" (`:473`); provisional count 255 accepted for tree pages. Exit codes and remaining messages: `unobserved`.
- `vdo:utils/vdo/vdoforcerebuild.c`: opens the file layer and calls `forceRebuild` (state -> FORCE_REBUILD in the super block); errors "makeFileLayer failed on '%s'", "forceRebuild failed on '%s'" (`:107-114`).
- Other tools (vdodumpmetadata, vdolistmetadata, vdodumpblockmap, vdoreadonly, vdoformat, vdocalculatesize): present, `unobserved`. Difference of the user-space `utils/vdo/encodings.c` from the kernel file: `unobserved`.

## kernel: read-only mode
- `linux:vdo.c:1375 vdo_enter_read_only_mode(error)`: per-thread flag, first error recorded in the notifier, `make_thread_read_only` launched on all threads (the super block write of state READ_ONLY_MODE by the notifier: `unobserved`). Then `vdo_is_read_only` true (`vdo.c:1421`); data I/O returns `VDO_READ_ONLY` (`data-vio.c:263-264`); logical growth refused (`dm-vdo-target.c:1771`); depot load skipped (`:2328`). Reads of mapped blocks in read-only mode: `unobserved`.
- Triggers seen: journal corruption in recovery (`repair.c:1581`, `:1476`), slab scrub abort (`slab-depot.c:2833`), any VDO load error (`dm-vdo-target.c:2433-2438`), suspend flush failure (`:2172-2174`).

## kernel: dm status values
- `vdo.c:1621 get_vdo_statistics` (operating mode from `vdo_get_state`, `vdo.c:1640`); index state strings ("closed", "closing", "error", "offline", "online", "opening") come from `dedupe.c` (`:173 OFFLINE`), compression state and the lvm2 parse of the status line: `unobserved`.

## kernel: table-only parameters (threads, cache, write policy)
- Thread counts, block_map_cache_size, block_map_era_length, max_discard, write_policy, index memory and sparse are dm table arguments; the only ones recorded on disk are index mem and sparse (geometry). Limits MAX_VDO_LOGICAL_ZONES 60, MAX_VDO_PHYSICAL_ZONES 16, MAXIMUM_VDO_THREADS 100 (`types.h:198`) are enforced in table parse: `unobserved`. The slab summary partition size is the constant VDO_SLAB_SUMMARY_BLOCKS (`encodings.c:1577`), independent of zone_count.
