# Reader trace: lvm2 v2_03_44 mda reading and pvck (reader-mda)

Pointers are `lvm2:<path>:<line> <symbol>` at tag v2_03_44. `lvmcache.c` is NOT in the source cache for this tag (lib/ has no `cache` dir), so what lvmcache decides (`lvmcache_update_vgname_and_id`, `lvmcache_lookup_mda`, `lvmcache_save_bad_mda`, `lvmcache_del_save_bad_mda`) is `unobserved` except at the call sites. Some stub pointer line numbers are approximate; the lines below are the ones read. Bad-field bits: lvm2:lib/metadata/metadata.h:179-187 BAD_MDA_INTERNAL 0x1, READ 0x2, HEADER 0x4, TEXT 0x8, CHECKSUM 0x10, MAGIC 0x20, VERSION 0x40, START 0x80, MISMATCH 0x100.

## check: label scan finds the PV label
- Scan loop over LABEL_SCAN_SECTORS (4) sectors of LABEL_SIZE 512: lvm2:lib/label/label.c:285 _find_lvm_header; lvm2:lib/label/label.h:27-28.
- A sector with id "LABELONE" whose `sector_xl` differs from its position: warning, skipped: lvm2:lib/label/label.c:298-304.
- Label CRC (over offset_xl to sector end) wrong: "Label checksum incorrect ... ignoring", skipped: lvm2:lib/label/label.c:305-309.
- A second valid label in the 4 sectors: "Ignoring additional label", the first is kept: lvm2:lib/label/label.c:294,318-322.
- No label: device is not a PV (`is_lvm_device=0`, no error, cached pvid cleared): lvm2:lib/label/label.c:393-414 _process_block. The code cannot tell a damaged lvm device from a non-lvm one (FIXME at :398).
- Label found: `labeller->ops->read` = `_text_read`: lvm2:lib/label/label.c:429. A failing read keeps the PV in lvmcache with only its good mdas, so no good mda behaves like a PV without mdas: lvm2:lib/label/label.c:431-453.
- Filters are re-checked on the scanned data: lvm2:lib/label/label.c:368. `unobserved`: `_text_can_handle` (type/pv_header checks).

## check: pv_header mda list to mda structs
- `label_check_pv_layout` validates bounds first: lvm2:lib/format_text/text_label.c:448. Then the da list and the mda list are read until offset 0: lvm2:lib/format_text/text_label.c:574-599. First mda gets mda_num 1, second mda_num 2; later ones are added to the list but neither numbered nor scanned: lvm2:lib/format_text/text_label.c:591-598,646,697.
- MDA_PRIMARY only if no earlier mda on the same dev: lvm2:lib/format_text/text_label.c:314-322 (numbering follows list order, not offset; a PV whose only listed mda is at the device end is primary).
- No mda: "found no mdas", success: lvm2:lib/format_text/text_label.c:628-631.

## check: mda_header read and parse
- Read 512 bytes at area.start; failure -> BAD_MDA_READ, return 0: lvm2:lib/format_text/format-text.c:265-269 _raw_read_mda_header.
- `raw_parse_mda_header` runs ALL checks (no early exit), ORs the bits, removes `ignore_bad_fields`, returns 0 if any bit is left: lvm2:lib/format_text/format-text.c:206-254 raw_parse_mda_header.
  - checksum_xl != crc32(INITIAL_CRC) over bytes 4..511: BAD_MDA_CHECKSUM (:209-216).
  - `_xlate_mdah` fails (raw_locn list not terminated in the sector): BAD_MDA_HEADER (:218-222).
  - magic != FMTT_MAGIC (16 bytes): BAD_MDA_MAGIC (:224-228); FMTT_MAGIC/FMTT_VERSION: lvm2:lib/format_text/layout.h:111-112.
  - version != 1: BAD_MDA_VERSION (:230-235).
  - mdah->start != dev_area->start (the pv_header disk_locn offset): BAD_MDA_START (:237-242).
  - mdah->size < 512: BAD_MDA_HEADER (:244-249). No test that size equals the pv_header disk_locn size and no upper bound in the lvm2 reader; pvck does test the size (see pvck sections).
- All-zero area (LVM-INV-MDA-004): the zero checksum field will not equal the crc of 508 zero bytes (crc value `unobserved`, not computed), magic, version, start and size<512 all flagged; `_xlate_mdah` returns 1 at the first zero offset.
- `_xlate_mdah`: converts version/start/size and each slot until a slot with offset 0; if after a non-zero slot the next slot would not fit in the 512-byte sector it returns 0: lvm2:lib/format_text/format-text.c:178-204. A slot with offset 0 is the terminator even if its size is non-zero; that slot and later slots are not converted (:190). Flags > 0xFF are byte-swapped (cross-endian guess): :195-196. The exact count of slots that fit is `unobserved` (derive from sizeof mda_header, lvm2:lib/format_text/layout.h:78).
- Slots 2 and later are parsed but never used; readers use raw_locns[0] and [1] only: lvm2:lib/format_text/format-text.c:336-337 _read_metadata_location_vg.
- Scan path on failure: `_read_mda_header_and_metadata` logs "Bad metadata header", adds BAD_MDA_HEADER, returns 0: lvm2:lib/format_text/text_label.c:364-371. The mda is then removed from the list in use, saved as a bad mda, bad_mda_count++, with "Repair VG metadata on %s with vgck --updatemetadata": lvm2:lib/format_text/text_label.c:680-694 (mda1), :730-744 (mda2). The PV stays in lvmcache.
- Scan result: 1 if any mda is good; 0 if there are bad mdas and no good one; 1 if the mdas hold no metadata: lvm2:lib/format_text/text_label.c:747-754. All mdas bad: label_scan warns "Scan failed to get metadata summary" and keeps the PV (no usable metadata): lvm2:lib/label/label.c:453.
- vg_read re-reads the header with `ignore_bad_fields` 0 and fails the area with "Failed to read vg %s from %s": lvm2:lib/format_text/format-text.c:444-447 _vg_read_raw_area. Writers pass `mda->ignore_bad_fields`: lvm2:lib/format_text/format-text.c:1087; lvm2:lib/metadata/metadata.c:4483-4499 (comment on suppressed header errors). `unobserved`: who sets ignore_bad_fields.

## check: ignore flag
- `rlocn_is_ignored` = flags & RAW_LOCN_IGNORED (0x1), looked at on raw_locns[0] only: lvm2:lib/format_text/format-text.c:74-77; lvm2:lib/format_text/layout.h:57. Other bits are not interpreted.
- Scan: `mda_set_ignored(mda, rlocn_is_ignored(mdah->raw_locns))`; if ignored, `vgsummary->mda_ignored = 1` and return 1 without reading text: lvm2:lib/format_text/text_label.c:375-383. Scan then skips `lvmcache_update_vgname_and_id`: lvm2:lib/format_text/text_label.c:655,706. vg_read sorts ignored mdas into `metadata_areas_ignored`, not read: lvm2:lib/metadata/metadata.c:4054.
- Flag only in slot 1: not ignored (slot 0 only): lvm2:lib/format_text/text_label.c:375.
- Flag on an empty mda (offset 0, size 0): the ignore test comes first, so mda_ignored=1 and the zero_offset branch is not reached: lvm2:lib/format_text/text_label.c:377-383.
- Writer: commit zeroes both slots when slot 0 is ignored or empty: lvm2:lib/format_text/format-text.c:1097-1104; sets the flag on slot 0 from mda state: :1152,1171. `vg_write` refuses with no used mda: lvm2:lib/metadata/metadata.c:2991-2994. Ignored mdas are committed first: lvm2:lib/metadata/metadata.c:3128-3138.
- Policy (vgmetadatacopies, `_vg_ignore_mdas`, `_vg_adjust_ignored_mdas`): lvm2:lib/metadata/metadata.c:1236-1330, :2988; which mdas get flagged by a given count is `unobserved` (only the names were read).

## check: raw_locn selection (committed and precommitted)
- `_read_metadata_location_vg`: slot 0 is committed; slot 1 is used only if the caller asked for precommitted AND slot1.size != 0 AND slot1.offset != slot0.offset; else `*precommitted = 0` and slot 0: lvm2:lib/format_text/format-text.c:340-345. The chosen slot with offset 0 AND size 0 returns NULL (no VG here): :347-349. Offset 0 with a non-zero size is not NULL here; the bounds test then applies.
- Scan path differs: only slot 0, and tests `!rlocn->offset` (size ignored): `zero_offset = 1`, returns 0, and `_read_mda_header_and_metadata` returns 1 for zero_offset: lvm2:lib/format_text/format-text.c:1519-1530; lvm2:lib/format_text/text_label.c:385-388. So slot 0 empty with slot 1 set (LVM-MDA-006) gives no VG in scan and in a normal vg_read; no bad-mda entry.
- Precommit read: `_vg_read_precommit_raw` calls `_vg_read_raw_area` with precommitted=1; the VG is flagged PRECOMMITTED: lvm2:lib/format_text/format-text.c:540,496-497.

## check: ring bounds, wrap and text read
- vg_read bounds: `offset >= mdah->size` OR `size > mdah->size - 512` OR `size > UINT32_MAX` -> error "Metadata location out of bounds", no VG from this area; this path does not save a bad mda: lvm2:lib/format_text/format-text.c:454-464 _vg_read_raw_area. An offset below 512 passes (only the upper end is tested).
- Scan has the same three tests but warns and returns 0: lvm2:lib/format_text/format-text.c:1551-1561. That counts as a text failure: one retry ("Retrying metadata scan", `dev_invalidate`, clean summary), then BAD_MDA_TEXT, mda saved bad: lvm2:lib/format_text/text_label.c:390-436; :680-694.
- Wrap: `wrap = offset+size-mdah->size` if positive; first part (size-wrap) at area.start+offset, second part `wrap` bytes at area.start+512: lvm2:lib/format_text/format-text.c:466-476. offset+size == size of area: no wrap; one more: wrap 1. A wrap running past the old text start is not checked by the reader; the checksum decides (LVM-INV-MDA-012).
- Text read: buffer size+size2+1, both parts read: lvm2:lib/config/config.c:532-565 config_file_read_fd. 
- On block devices the text must begin with a valid name before the first space or `{`, else "begins with invalid name" (checked after the checksum): lvm2:lib/config/config.c:570-586,601-602.
- Checksum: raw_locn.checksum against crc32 chained over part 1 then part 2; mismatch -> "Checksum error", read fails: lvm2:lib/config/config.c:594-599.
- Parse: lvm2:lib/config/config.c:604-616; version functions: lvm2:lib/format_text/import.c:180-193. Failure -> NULL vg.
- vg_read area failure (`!vg && !use_previous_vg`): warn "Failed to read metadata text", return NULL: lvm2:lib/format_text/format-text.c:478-487. `_vg_read_raw` then warns "Reading %s mda%d failed", saves the mda as bad (BAD_MDA_TEXT) with `lvmcache_del_save_bad_mda` and removes it from the fid: lvm2:lib/format_text/format-text.c:513-535.
- Scan-time summary: `text_read_metadata_summary`, with `checksum_only` when the vgname is already known from a mda with the same checksum and size: lvm2:lib/format_text/format-text.c:1602-1619; lvm2:lib/format_text/import.c:39-80. Invalid VG name in the summary: warn, return 0: lvm2:lib/format_text/format-text.c:1626-1632.
- Text of another VG than the PV header's (LVM-MDA-040): `_vg_read_raw_area` does not compare names (lvm2:lib/format_text/format-text.c:427-501); the effect is decided in lvmcache: `unobserved`.

## check: multiple copies, seqno choice and inconsistency
- Scan: each good mda calls `lvmcache_update_vgname_and_id`; failure with `vgsummary.mismatch` -> BAD_MDA_MISMATCH, mda removed and saved bad; otherwise BAD_MDA_INTERNAL: lvm2:lib/format_text/text_label.c:656-672,707-722. What makes a mismatch is decided in lvmcache: `unobserved`.
- vg_read loops over `metadata_areas_in_use`, reads each (`vg_read` or `vg_read_precommit`), skips a failed one with a warning: lvm2:lib/metadata/metadata.c:4788-4824. Choice: the first good copy is kept; equal seqno -> the later copy is released (text and checksum NOT compared); higher seqno replaces, lower is ignored, each with "Ignoring metadata seqno" and `found_old_metadata`: lvm2:lib/metadata/metadata.c:4826-4857.
- Equal seqno with different text (LVM-MDA-038): vg_read keeps the first read (:4839-4840); scan-time effect `unobserved`.
- After the loop, old metadata found and the command is not `vgck --updatemetadata`: "Inconsistent metadata found", "See vgck --updatemetadata": lvm2:lib/metadata/metadata.c:4860-4863. Nothing is repaired in the read. The next vg_write bumps seqno and writes all used mdas: lvm2:lib/metadata/metadata.c:3008,3062-3068. `vgck --updatemetadata` itself: `unobserved` (not read).
- No VG from any mda: `_vg_read` returns NULL, "Volume group not found": lvm2:lib/metadata/metadata.c:4872-4874,5021-5027.
- PV of the VG absent: "VG is missing PV": lvm2:lib/metadata/metadata.c:5062-5078; what write commands do with it after :5080 is `unobserved`.
- Commit and revert touch only mdas of PVs in the VG: lvm2:lib/format_text/format-text.c:1070-1078.

## check: writer states a reader meets
- Order: vg_write writes text into the ring and keeps rlocn in memory; vg_precommit writes slot 1; vg_commit writes slot 0 and zeroes slot 1; revert (size 0) zeroes slot 1: lvm2:lib/format_text/format-text.c:1119-1150 _vg_commit_raw_rlocn. Crash after vg_write: both slots old (LVM-MDA-028). Crash between precommit and commit: slot 0 old, slot 1 new (LVM-MDA-027). A normal reader reads slot 0.
- Ring offset: first write at 512; later at the next 512-aligned offset after the old end; restart at 512 if `mdah->size - old_last < 512` or `new_start > mdah->size - 512`: lvm2:lib/format_text/format-text.c:381-424 _next_rlocn_offset.
- Writer refuses text larger than ((mdah->size-512)/2)-512: lvm2:lib/format_text/format-text.c:726-734. Overlap rules (both wrap = overlap; four disjoint shapes): :851-885.
- vgremove: header read failing only warns; slot 0 offset/size/checksum zeroed with the ignored flag kept; slot 1 zeroed; header rewritten; old text stays in the ring: lvm2:lib/format_text/format-text.c:1252-1273 _vg_remove_raw.
- pvcreate area: minimum mda size 8 pages (:2327), first area at LABEL_SCAN_SIZE aligned up to a page when room (:2388-2398), too small `--metadatasize` refused (:2532-2535), all lvm2:lib/format_text/format-text.c. `_text_pv_resize` (:2590, LVM-INV-MDA-002): `unobserved` beyond its existence.
- The writer's size accounting (trailing NUL in raw_locn.size, LVM-MDA-041): `unobserved` (vg_write_raw body not read).

## pvck: entry points and exit codes
- `pvck()` returns `_pvck_mf`: ECMD_PROCESSED on success, ECMD_FAILED on failure: lvm2:tools/pvck.c:3270-3277.
- Mode: `--dump` values headers, metadata, metadata_all, metadata_area, metadata_search, backup_to_raw; an unknown value only logs "Unknown dump value." with `ret` 0, so ECMD_FAILED: lvm2:tools/pvck.c:3170-3196. `--repairtype` label_header, pv_header, metadata; `--repair` = pv_header then metadata, either failing -> ECMD_FAILED: lvm2:tools/pvck.c:3199-3239. Neither: classic check `_dump_found` per device; a device that cannot be used is logged and skipped, not counted as bad: lvm2:tools/pvck.c:3247-3267.
- Device must pass filters; failing to read the first 4096 bytes -> ECMD_FAILED: lvm2:tools/pvck.c:3147-3167.
- Exit status is processed (0) or failed (non-zero); CHECK lines are printed with log_print: lvm2:tools/pvck.c:746. The numeric ECMD_FAILED value is `unobserved` (tools/tools.h not read).

## pvck: classic check
- `_dump_found`: label and pv_header dump, then `_dump_mda_header` for mda1 and mda2 if the offset is non-zero; no label -> "Could not find LVM label" and failure; prints "Found text metadata area" only when the mda magic is good; any bad part -> failure: lvm2:tools/pvck.c:1527-1569.

## pvck: --dump headers, metadata, metadata_area
- `_dump_mda_header`: mda_num derived from the offset (<= 65536 is mda 1, else 2), not from list position: lvm2:tools/pvck.c:1311. A failing 512-byte read: "CHECK: failed to read mda_header", return 0: :1327-1329.
- `_check_mda_header` (prints CHECK lines, no early exit, returns 0 if any bad): checksum (bytes 4..511), magic, version != 1, `start` != pv_header disk_locn offset, `size` != pv_header disk_locn size (equality, unlike the lvm2 reader): lvm2:tools/pvck.c:735-783. Found-header needs only the magic: :777-779. A failure makes `bad++` -> return 0: :1343-1344.
- raw_locn[0] and raw_locn[1] (slot 1 at +24) through `_dump_raw_locn`: lvm2:tools/pvck.c:1358-1384. There: offset > mda_size (strictly greater) -> CHECK "offset larger than metadata area size", offset treated as 0; wrapped if offset+size > mda_size; slot 1 with non-zero offset -> CHECK "precommit not empty"; ignored flag -> early return 1 (no size check); size > mda_size-512 -> CHECK "size larger than metadata area size", size clamped: lvm2:tools/pvck.c:810-871. The function returns 1 in every path in this version, so these CHECK lines alone do not raise `bad` (and so do not by themselves give ECMD_FAILED); only header/text failures do.
- Slot 0 offset 0: nothing further checked: lvm2:tools/pvck.c:1386-1387. Else `_dump_current_text`: reads the text (two parts when wrapped; read failure -> CHECK, return 0), crc compared with raw_locn.checksum ("CHECK: metadata text at %llu crc does not match mda_header_%u.raw_locn[%u].checksum"), parse ("CHECK: failed to parse metadata text", "failed to parse seqno text"), prints "metadata text at <off> crc 0x.. # vgname X seqno N": lvm2:tools/pvck.c:917-1049.
- With print_fields: `mda_header_N.checksum/magic/version/start/size`, and `raw_locn[i]` offset/size/checksum/flags with `# commit`/`# precommit`/`wrapped`: lvm2:tools/pvck.c:1334-1341,824-839.
- `--dump metadata`: `_dump_metadata(PRINT_CURRENT)`; mda chosen from settings or `--pvmetadatacopies`, default 1; no mda in the pv_header -> "zero metadata copies", return 1; mda 2 with offset 0 -> "CHECK: second mda not found", failure; any bad -> "Found bad header or metadata values." -> ECMD_FAILED: lvm2:tools/pvck.c:1467-1522. Existing output file -> "File already exists": :1482-1485.
- `--dump metadata_all` (PRINT_ALL): also reads the whole area and `_dump_all_text` lists every text copy in the ring: lvm2:tools/pvck.c:1400-1413. `metadata_search` (`_dump_search`, lvm2:tools/pvck.c:1580): searches common locations without headers; details `unobserved`. `metadata_area` dumps raw area bytes (`_dump_meta_area`, lvm2:tools/pvck.c:874) after the header check: :1346-1349.
- Label and pv_header checks: `_check_label_header` (id, sector, crc, offset 32, type "LVM2 001") and `_check_pv_header` (uuid format): lvm2:tools/pvck.c:664-727.

## pvck: --repairtype metadata and --repair
- `_repair_metadata`: needs `--file`; label must be found (else error, "See --repairtype pv_header"); no mdas -> error ("No metadata areas on device to repair" and success when the settings say mda offset=0 size=0); the requested mda must have an offset in the pv_header: lvm2:tools/pvck.c:2632-2695.
- `_update_mda` per mda (both when mda_num unset): refuses text larger than mda_size (limit used is mda_size, message prints ((mda_size-512)/2)-512); reads the old 512-byte header, sets magic, version 1, start=mda_offset, size=mda_size, slot 0 flags 0, offset 512, size = text size, checksum = text crc; slot 1 all zero; recomputes the header crc; unless `--test` (skip) or prompt answered no (fail), writes the text at mda_offset+512 then the header: lvm2:tools/pvck.c:2542-2619. Other bytes of the old sector (slots 2+) are kept and covered by the new crc.
- `--repairtype pv_header` (`_repair_pv_header`, lvm2:tools/pvck.c:2259) and `label_header` (`_repair_label_header`, :1942): details `unobserved`.
- `vgck --updatemetadata`: `unobserved` (tools/vgck.c not read).
