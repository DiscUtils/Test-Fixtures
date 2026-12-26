# Trace: lvm2 metadata areas (lvm2 v2_03_44)

Source `lvm2` at tag v2_03_44. Paths are inside that tree. Sector = 512 bytes. "mda" = metadata area. Page size 4096 is assumed where it matters (`lvm_getpagesize()`); other page sizes are noted where the code branches. Struct layouts: `lib/format_text/layout.h:36-110` (pv_header, raw_locn, mda_header), `lib/label/label.h:37` (label_header). Hand arithmetic in examples is marked; Phase 2 reads real values with `pvck --dump headers`.

## base: pvcreate defaults + vgcreate, one PV, 100 MiB file (204800 sectors)

`pvcreate <dev>` then `vgcreate vg <dev>`; no lvm.conf overrides; page size 4096; a plain file or loop device with no topology hints (minimum and optimal io size 0 or 1).

Parameters:
- label_sector 1: `lib/metadata/metadata.c:1447 pvcreate_params_set_defaults`, `lib/config/defaults.h:207 DEFAULT_LABELSECTOR`.
- pe_align 2048 sectors (1 MiB): `metadata.c:181 set_pe_align`. pe_align_offset 0. pe_start 2048 sectors = 1048576 bytes: `lib/format_text/format-text.c:1966 _text_pv_initialise` (pe_start calculated, no bootloader area), recomputed to the same value in `_text_pv_add_metadata_area`.
- pvmetadatacopies 1: `defaults.h:205`. pvmetadatasize 2040 sectors for a 4096 page: `metadata.c:106 get_default_pvmetadatasize_sectors` (2032 for 8192, 2016 for 16384, 1920 for 65536 and any other page size).
- mda0: start 4096 (LABEL_SCAN_SIZE 2048 rounded up to the page size), size 2040*512 = 1044480 bytes, end 1048576 = pe_start. `format-text.c:2354-2420 _text_pv_add_metadata_area`.
- One mda only; no mda at the end of the device.

Layout after `pvcreate` (orphan PV):

| structure | offset | size | notes |
|---|---|---|---|
| zeroed start | 0 | 2048 | `dev_write_zeros(dev, 0, 2048)` when `--zero y` (default): `tools/toollib.c:6268` |
| label_header | 512 (sector 1) | 32 | id "LABELONE", sector_xl 1, crc_xl over bytes from offset_xl to the end of the sector, offset_xl 32, type "LVM2 001": `lib/label/label.c:179-234 label_write` |
| pv_header | 544 | | pv_uuid 32 bytes, device_size_xl 8 bytes (device size in bytes), then disk_areas_xl from 584: `lib/format_text/text_label.c:104 _text_write` |
| data-area list | 584 | 16 per entry | {offset 1048576, size: unobserved, set by lvmcache da setup, not read}, then {0,0} |
| metadata-area list | 616 | 16 per entry | {offset 4096, size 1044480}, then {0,0} |
| pv_header_extension | 648 | 8 + 16 per entry | version 2 (`layout.h:29 PV_HEADER_EXTENSION_VSN`), flags 0 for an orphan (PV_EXT_USED clear: `format-text.c:1696 _set_ext_flags`), bootloader-area list ended by {0,0} |
| mda zero wipe | 4096 | 4096 | `wipe_size = 8 << SECTOR_SHIFT` written before the header: `format-text.c:2456-2466` |
| mda_header | 4096 | 512 (MDA_HEADER_SIZE) | checksum_xl (crc32 of bytes 4..511), magic `FMTT_MAGIC` (`layout.h:111`), version 1, start 4096, size 1044480, raw_locns[0] and [1] zero (flags 0 unless the mda is ignored): `format-text.c:1662 _write_single_mda`, `:295 _raw_write_mda_header` |
| circular buffer | 4608 | 1043968 | empty |
| data area | 1048576 | to end of file | PE area, opaque |

File length = device size; pvcreate never extends a file (104857600 here; no write extends it in the traced path).

Write order in `pvcreate_each_device`: `label_remove`, zero 2048 bytes, `pv_write` -> `_text_pv_write` -> `_write_single_mda` for each mda, then `label_write` (`toollib.c:6258-6277`, `format-text.c:1810-1816`). The mda header is written before the label.

After `vgcreate`: `vg_write` puts the text at mda offset 512 (absolute 4608), then precommit and commit (see `## commit sequence`). The PV label and header are rewritten with PV_EXT_USED set. `_write_single_mda` keeps a valid existing mda header when the PV is not an orphan (`format-text.c:1675-1689`), so raw_locns survive that rewrite. After vgcreate: raw_locns[0] = {offset 512, size = text length, checksum = crc32 of the text, flags 0}, raw_locns[1] = all zero. The text length is not fixed (VG name, UUIDs, time, host): unobserved until Phase 2 dumps it.

## base: pvcreate + vgcreate, two mdas (--pvmetadatacopies 2), 100 MiB file

Same as the one-mda base plus mda1 at the end of the device: `format-text.c:2421-2476` (branch mda_index != 0).
- With pe_start unlocked: limit = mda0 end (`:2441-2447`); with a bootloader area limit += ba_size.
- mda_start = disk_size - mda_size. If `disk_size - mda_size < limit` the size shrinks to `disk_size - limit` (`:2464-2468`). Otherwise, with alignment set and `mda_start % alignment != 0`, mda_size grows by that remainder so the start falls on an alignment boundary, if the start stays at or above limit (`:2470-2476`).
- Hand arithmetic for this base: 104857600 - 1044480 = 103813120; 103813120 % 1048576 = 4096; so mda1 size 1048576, start 103809024 (99 MiB). Hypothesis; Phase 2 confirms.
- Zero wipe of 4096 bytes at the mda1 start, then header written as for mda0 (`:2456-2466`).
- `_text_pv_setup` subtracts the mda1 size from the usable size when computing pe_count (`:2111-2114`, `:2127-2132`).
- The pv_header lists mda0 first, then mda1 (index order; `text_label.c:66 _mda_setup`).

## pvcreate --pvmetadatacopies (and metadata/pvmetadatacopies)

- The option key at this tag is `--pvmetadatacopies` (`tools/args.h:656`). `--metadatacopies` does not exist in `tools/args.h` at v2_03_44; the older spelling is `unobserved` (older eras).
- Parse: `tools/toollib.c:5104-5106 pvcreate_params_from_args`: `arg_int_value(..., -1)`; if negative, config `metadata/pvmetadatacopies` (default 1: `lib/config/config_settings.h:1858`, `defaults.h:205`). Accepted values per the config text: 0, 1, 2 (`config_settings.h:1858-1871`); the exact value list in `pvmetadatacopies_VAL` (`tools/vals.h`) was not read: unobserved.
- Guard: `--pvmetadatacopies 0` with `--metadataignore y` is refused, "metadataignore only applies to metadatacopies > 0" (`toollib.c:5044-5049`).
- Effect: `pv_create` loops `mda_index < pvmetadatacopies` calling `pv_add_metadata_area` (`metadata.c:1564-1573`). Copies 0: no mda; the pv_header holds an empty mda list; pe_start stays at `pe_align + pe_align_offset` (`format-text.c:1966`) because the mda code never recomputes it. Copies 2: mda1 at the end of the device.
- `vgcreate` applies the same parameters to devices it initialises: `pvcreate_params_from_args` has a branch for `cmd->name == vgcreate` (`toollib.c:5110`).

## pvcreate --metadatasize (and metadata/pvmetadatasize)

- Parse (`toollib.c:5087-5101`): `--metadatasize` is `sizemb_VAL` (`tools/args.h:494`, "Size[m|UNIT]", default unit MiB); negative is refused ("Metadata size may not be negative"). The value reaches `_text_pv_add_metadata_area` as sectors (`format-text.c:2347`, `mda_size << SECTOR_SHIFT`). The conversion factor in `tools/lvmcmdline.c:606 _size_arg` was not read: unobserved.
- If 0 or absent: config `metadata/pvmetadatasize` (sectors, default undefined: `config_settings.h:1884`); if also 0: `get_default_pvmetadatasize_sectors()`.
- With `--restorefile` and no `--metadatasize`: pvmetadatasize = pe_start (sectors), a maximum that is cut to fit (`tools/pvcreate.c:128-132`).
- Placement for mda0 with pe_start unlocked (`format-text.c:2354-2420`): mda_start = 2048, raised to the next page boundary (4096) when `limit - mda_start >= 8 * page_size`; if alignment is set and `(mda_start + mda_size) % alignment != 0`, size grows to the next alignment boundary when it still fits under limit (`:2363-2369`); if alignment_offset is non-zero and the end is aligned, size grows by the offset when it fits (`:2371-2376`). The data area starts at `mda_start + mda_size`; this becomes pe_start (`:2411-2418`).
  - Example, hand arithmetic: `--metadatasize 10m`: end 4096 + 10485760 = 10489856; remainder 4096 against 1 MiB; size grows to 11530240; pe_start 11 MiB (22528 sectors). Hypothesis.
- Guard: if `mda_start + mda_size > limit` (`:2380-2400`): with unlocked pe_start, alignment set and `limit - mda_start > 2*alignment`, size = `limit - mda_start - 2*alignment` aligned up, and if still too big "Not enough space available for metadata area" (`bad:` `:2478`); otherwise size = `limit - mda_start`.
- Guard: `mda_size < 8 * page_size` (32768 bytes) -> "Metadata area size too small" (`:2454-2459`).

## pvcreate --dataalignment and --dataalignmentoffset (and devices/data_alignment, devices/default_data_alignment)

- Parse (`toollib.c:5053-5085`): both `sizekb_VAL` (`tools/args.h:200,207`); negative refused; above UINT32_MAX refused. They arrive as sectors in `_text_pv_initialise` (`format-text.c:1901-1902`); the KiB conversion factor was not read: unobserved.
- With a restored pe_start and a non-zero `data_alignment + offset`: if `pe_start % data_alignment != data_alignment_offset` the alignment is dropped with a warning (`toollib.c:5075-5085`).
- `_text_pv_initialise` (`format-text.c:1900-2000`): alignment 0 -> `devices/data_alignment` KiB times 2 (default 0: `config_settings.h:486`) (`:1913-1918`). `set_pe_align` (`metadata.c:150`): a given alignment wins; else `devices/default_data_alignment` MiB times 2048 sectors (default 1: `config_settings.h:466`); floor of one page; then `devices/md_chunk_alignment` and, with `devices/data_alignment_detection`, the device minimum and optimal io size replace the base when it is not a multiple (`metadata.c:193-247`). `set_pe_align_offset` (`:251`): a given offset wins; else the device alignment_offset with `devices/data_alignment_offset_detection` (default on) (`:273-282`).
- Guards: `pe_align < pe_align_offset` -> error (`format-text.c:1925`); `pv->size < pe_align + pe_align_offset` -> "Data alignment must not exceed device size" (`:1934`, also `metadata.c:1540`); `pv->size < final_alignment + ba_size` -> bootloader error (`:1940`).
- Result: initial pe_start = `pe_align + pe_align_offset` sectors (`:1966`); mda0's end is aligned as under `--metadatasize`; `_text_pv_add_metadata_area` then sets `pe_start = mda_start + mda_size` (`:2411-2418`), which can be above the initial value.
  - Example, hand arithmetic: `--dataalignment 4096k` (8192 sectors), default size: mda end 1048576 not a multiple of 4 MiB; size grows to 4190208; pe_start 4 MiB. Hypothesis.
- These options change only the mda size and pe_start; the mda header itself has no field for them.

## pvcreate --bootloaderareasize

- `tools/args.h:109`, `sizemb_VAL`; negative refused (`toollib.c:5092`); stored in `pva.ba_size` (`:5108`).
- `_text_pv_initialise` with pe_start calculated: ba_start = `pe_align + pe_align_offset`, ba_size rounded up to a multiple of pe_align, cut to `size - ba_start`, pe_start = ba_start + ba_size (`format-text.c:1953-1967`). With a locked pe_start: the area must fit between the final alignment and pe_start, else "Bootloader area would overlap data area" (`:1984-1991`).
- mda0 limit is lowered by ba_size (`:2347-2351`); after sizing, `ba_start = mda end` and `pe_start = ba_start + ba_size` (`:2412-2415`). Layout: label sector, mda0 from 4096, bootloader area, data area.
- Written as a disk_locn list in the pv_header extension (`text_label.c:159-163`, `_ba_setup` `:61`; read at `:621`). Exact offset and size bytes: unobserved (Phase 2 dumps). Whether pvcreate zeroes the bootloader area: no write found in the traced path (unobserved).

## pvcreate --labelsector

- `--labelsector` (`tools/args.h:393`, number). Must be below LABEL_SCAN_SECTORS = 4, else "labelsector must be less than 4" (`toollib.c:5029-5034`, `lib/label/label.h:28`). Default 1.
- `_text_pv_initialise` copies it to `pv->label_sector` when not -1 (`format-text.c:1998`). `label_write` writes the 512 bytes at `label_sector * 512` and refuses a label beyond the scan area (`label.c:191-195`); `sector_xl` in the label_header holds the number.
- mda0 start does not move: 4096 for any label sector (`mda_start = LABEL_SCAN_SIZE`).
- The 2048-byte zero covers sectors 0 to 3, every possible label sector.

## pvcreate --metadataignore (and metadata/pvmetadataignore)

- Parse: `--metadataignore y|n` or config `metadata/pvmetadataignore` (default 0): `toollib.c:5038-5042`, `config_settings.h:1898`. Refused with `--pvmetadatacopies 0` (above).
- `pv_create` passes it to each `pv_add_metadata_area` -> `_add_metadata_area_to_pv` -> `mda_set_ignored` (`format-text.c:2306`, `metadata.c:4224`).
- On disk: `_write_single_mda` calls `rlocn_set_ignored(mdah->raw_locns, ignored)`, which sets RAW_LOCN_IGNORED (0x1, `layout.h:57`) in `raw_locns[0].flags` (`format-text.c:1692`). Only slot 0 carries the flag. `_xlate_mdah` ends the list at the first entry with offset 0 (`:162-186`), so an empty slot 0 with the flag set still reads as the list end; `rlocn_is_ignored` was not read: unobserved.

## pvchange --metadataignore

- `tools/pvchange.c:136-147`: for a PV in a VG whose `vg_mda_copies` is not unmanaged, it asks to override unless `-f` or `-y`; then `pv_change_metadataignore` (`metadata.c:4242`).
- Guards (`:4246-4262`): ignoring when none is in use -> "already ignored"; un-ignoring when all are in use -> "already marked as in-use"; PV with no mda -> "has no metadata areas". `pv_mda_set_ignored` (`lib/metadata/pv.c:368`) for a non-orphan PV refuses "Cannot disable all metadata areas in volume group" when this PV holds all the VG's used mdas (`:391-395`).
- For a non-orphan PV with managed copies, `vg_set_mda_copies(vg, vg_mda_used_count)` follows (`metadata.c:4279-4284`) and a warning is printed.
- On disk, the flag lands through a normal VG write, `_vg_write_raw`, precommit, commit: `_vg_commit_raw_rlocn` sets the flag on slot 0 and writes the header (`format-text.c:1160-1176`). When slot 0 is ignored or empty both slots are zeroed first (`:1090-1098`). `_vg_write_raw` treats an ignored slot 0 as "no old copy", so new text restarts at offset 512 (`:765-775`). `_vg_commit_mdas` commits ignored mdas first (`metadata.c:3122-3133`).
- Whether the VG text records `metadata_copies`: not read (unobserved).

## vgchange --vgmetadatacopies (and metadata/vgmetadatacopies, vgcreate --vgmetadatacopies)

- `tools/args.h:1119`. The value type accepts a number or `all` (VGMETADATACOPIES_ALL); exact list in `tools/vals.h` not read: unobserved. Config `metadata/vgmetadatacopies`, default 0 = unmanaged (`defaults.h:206`, `config_settings.h:1873`).
- vgcreate: option or config (`toollib.c:571-575`), `vg_set_mda_copies` (`tools/vgcreate.c:122`). vgchange: `_vgchange_metadata_copies` (`tools/vgchange.c:576-592`): equal to the current value -> message and no change; else `vg_set_mda_copies`.
- Effect at write time: `_vg_adjust_ignored_mdas` (`metadata.c:1318-1356`): unmanaged keeps at least one mda in use; `all` or a value >= mda count clears every ignore bit and the policy becomes unmanaged (value 0, "never written to disk"); fewer in use than asked: un-ignore some; more: ignore some. The choice of which mdas is random (`_bitset_with_random_bits`, `:1200-1230`): Phase 2 must observe it, not predict it.
- The ignore flags reach the headers at the next commit.

## pvcreate --restorefile and --uuid

- `tools/pvcreate.c:20-60`: `--restorefile` requires `--uuid`; `--uuid` without `--restorefile` is refused when `devices/require_restorefile_with_uuid` is on unless `--norestorefile` (`config_settings.h:529`); `--uuid` only with one device.
- `--uuid` sets `pva.idp`, which `pv_create` copies as the PV id instead of `id_create` (`metadata.c:1507-1511`).
- `--restorefile` (`pvcreate.c:75-94`): reads the backup VG, finds the PV by UUID, takes ba_start, ba_size, pe_start, extent size and extent count. pe_start is then locked (`pva->pe_start != PV_PE_START_CALC`): mda0 limit = pe_start (`format-text.c:2352-2355`) and pe_start is not recomputed. pvmetadatasize = pe_start sectors unless `--metadatasize` is given (`pvcreate.c:128-132`), cut to `limit - mda_start` by the limit rule.
- With `--pvmetadatacopies 2` and a locked pe_start, mda1's limit is pe_start, or pe_end when the extent count is known (`format-text.c:2411-2415`).
- `vgcfgrestore` reaches the same code with `do_pvcreate` via `backup_restore_vg` (`lib/format_text/archiver.c:377-495`); details beyond the call sites: unobserved.

## pvresize

- `_pv_resize` and `pv_resize_single` (`lib/metadata/pv_manip.c:548,615`) call `_text_pv_resize` (`format-text.c:2589-2640`): the new size is stored, pe_count reset; an mda at index 1 is removed and added again at the new end with the same size and ignore flag and pe_start locked (`:2619-2627`). mda0 is not moved. The old mda1 area is not wiped by this code (unobserved elsewhere). The data area shrinks by pe_start plus the mda1 size (`:2629-2640`). The PV header is rewritten with the new device size and mda1 location.

## pvck --repair, vgck --updatemetadata

- `vgck --updatemetadata`: `_update_metadata_single` (`tools/vgck.c:24-72`) runs `vg_write` and `vg_commit` with the text buffer preserved, then `vg_write_commit_bad_mdas` writes the same text into mdas that could not be read (`metadata.c:4430`). Per the comment at `vgck.c:32-38` it also fixes old-seqno copies, the pv_header used flag and version, historical LVs.
- `pvck --repair` has `_repair_label_header` (`tools/pvck.c:1942`), `_repair_pv_header` (`:2259`) and `_repair_metadata` (`:2632`). Which fields each rewrites was not read: unobserved. The pvck dump functions Phase 2 uses to read mda values: `_dump_headers` (`:1425`), `_dump_mda_header` (`:1294`), `_dump_raw_locn` (`:796`).
- `vgcfgrestore`: `backup_restore` (`archiver.c:562`), PVs created with the restored values, then `vg_write` and `vg_commit`.

## vgconvert --metadatacopies / --metadatasize

No code at this tag: `tools/` has no vgconvert source and `tools/args.h` has no `--metadatacopies`. Format1-to-lvm2 conversion is out of scope (run-facts: LVM1 out).

## commit sequence (vg_write, precommit slot 1, commit slot 0, ring wrap)

Order (`metadata.c:2937 vg_write`, precommit call `:3101`, `:3156 vg_commit`): for each mda in `metadata_areas_in_use`: (1) `vg_write` calls `_vg_write_raw` (`:3068`), which writes the text into the ring and keeps the new raw_locn in memory only; (2) after all mdas are written, `_vg_precommit_raw` writes the new raw_locn into slot 1; (3) `vg_commit` -> `_vg_commit_mdas` -> `_vg_commit_raw` writes it into slot 0 and zeroes slot 1. Ignored mdas are committed first, so active copies are committed last. `_vg_revert_raw` sets the in-memory size to 0 and calls the commit function, which clears slot 1 only (`format-text.c:1203-1225`). `vg_remove` zeroes both slots and leaves the ring (`:1228-1260`).

`_vg_write_raw` (`format-text.c:596-1050`):
- Skips an mda whose device is not in the VG (`:628-635`).
- Reads the header with the read checks (`raw_parse_mda_header`, below); a failure aborts the write to that mda.
- Exports the text, parses it back (error "Error parsing metadata"), `checksum = crc32(INITIAL_CRC, text, new_size)` (`:693-707`).
- Guard: `max_size = (mdah->size - 512)/2 - 512`; `new_size > max_size` -> "exceeds maximum metadata size" (`:722-733`). For the default mda (1044480): 521472 bytes.
- Old location = slot 0; no old copy when slot 0 is ignored or `offset == 0 && size == 0` (`:765-775`). `old_last = old_start + old_size - 1`, or `(old_start + old_size - mdah->size) + 511` when wrapped.
- New start by `_next_rlocn_offset` (`:366-416`): no old copy -> 512; `mdah->size - old_last < 512` -> 512; else `old_last + 1` rounded up to a multiple of 512; if that start exceeds `mdah->size - 512` -> 512. Offsets are relative to the mda start, so the first text is at mda_start + 512.
- Wrap: `new_start + new_size > mdah->size` -> `new_wrap = new_start + new_size - mdah->size`; the first part goes to the end of the area, the rest to `mda_start + 512` (`:800-815`, `:887-915`). The raw_locn keeps the full size, so `offset + size > mda size` marks a wrapped copy.
- Overlap of old and new (both wrapped, or ranges crossing) -> "too large for circular buffer" (`:836-880`).
- The write is extended with zeros to the next 512 boundary (`write1_over`, `write2_over`, `:947-985`), so the gap after each copy is zeroed and the next copy starts aligned. Writes use `dev_write_bytes`; `rlocn_new->checksum` is set after the write (`:1031`).
- It does not touch the mda header.

`_vg_commit_raw_rlocn` (`format-text.c:1054-1186`): re-reads the header; if slot 0 is ignored or empty both slots are zeroed; with `mdac->rlocn.size == 0` (revert) slot 1 is zeroed; precommit: slot 1 = {offset, size, checksum} of the new copy (the flags word is not copied: the code assigns three fields); commit: slot 0 = new, slot 1 = 0. The ignored flag is set on slot 0 from the mda status (`rlocn_set_ignored`, `:1164`, `:1176`) and the header is written with `_raw_write_mda_header`.

Reader side the writer relies on: `_read_metadata_location_vg` takes slot 0; it takes slot 1 only when precommitted data is asked for and slot 1 has a size and a different offset (`format-text.c:328-352`).

States a crash can leave (Phase 2 builds these by stopping between steps; no switch in the code): after step 1: new text in the ring, slots unchanged; after step 2: slot 1 = new, slot 0 = old; after step 3: slot 0 = new, slot 1 = 0.

## mda_header write and read checks

- Write: `_raw_write_mda_header` (`format-text.c:295-325`): magic = FMTT_MAGIC, version 1, start = mda start byte, size unchanged, crc over bytes 4..511, one 512-byte write at the mda start.
- `_xlate_mdah` (`:162-186`): the raw_locns list ends at the first entry with offset 0; a list not ended within the sector is BAD_MDA_HEADER.
- Read: `raw_parse_mda_header` (`:206-257`) flags each failure in `bad_fields`: checksum (BAD_MDA_CHECKSUM), list not ended (BAD_MDA_HEADER), magic (BAD_MDA_MAGIC), version != 1 (BAD_MDA_VERSION), `start != area start` (BAD_MDA_START), `size < 512` (BAD_MDA_HEADER); read failure BAD_MDA_READ (`:259-273`). A non-zero `bad_fields` after `ignore_bad_fields` makes the header fail.
- A comparison of the header size with the pv_header's mda size: unobserved.

## lvm.conf: metadata/pvmetadatacopies, metadata/pvmetadatasize, metadata/vgmetadatacopies

Covered above: pvmetadatacopies is used when `--pvmetadatacopies` is absent (`toollib.c:5104-5106`); pvmetadatasize when `--metadatasize` is 0 or absent (`:5097-5101`, `config_settings.h:1884`); vgmetadatacopies when `--vgmetadatacopies` is absent at vgcreate (`:575`). Other settings read on the same paths: metadata/pvmetadataignore, devices/default_data_alignment, devices/data_alignment, devices/md_chunk_alignment, devices/data_alignment_detection, devices/data_alignment_offset_detection, devices/require_restorefile_with_uuid, and devices/pv_min_size (default 2048 KiB = 4096 sectors: `lib/commands/toolcontext.c:838-845`; `pv_create` refuses a smaller device, `metadata.c:1529`).

## recipe: mda area end adjusted to alignment

See `## pvcreate --metadatasize` and `## pvcreate --dataalignment and --dataalignmentoffset`: the growth rules at `format-text.c:2363-2376` and the shrink rules at `:2380-2400`.

## recipe: pvck --repair, vgck --updatemetadata and vgcfgrestore rebuild a bad mda_header and raw_locn

See `## pvck --repair, vgck --updatemetadata`. The pvck repair detail is unobserved.

## recipe: pvchange --metadataignore and vgchange --vgmetadatacopies set and clear the ignored flag

See `## pvchange --metadataignore` and `## vgchange --vgmetadatacopies`.

## recipe: pvresize and pvcreate --restorefile move, add or remove an mda

See `## pvresize` and `## pvcreate --restorefile and --uuid`. No command adds an mda to an existing PV except through pvresize (moves mda1), restorefile and vgcfgrestore; call sites of `pv_add_metadata_area` beyond those were not searched: unobserved.
