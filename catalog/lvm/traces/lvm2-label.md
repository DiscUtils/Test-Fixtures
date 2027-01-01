# Trace: lvm2 label and PV header writers (lvm2 v2_03_44)

Source `lvm2` at tag v2_03_44; paths are inside that tree. Sector = 512 bytes. Companion traces: `lvm2-mda` (mda sizing, pe_start, commit) and `reader-label` (reader checks). Structs: `lib/label/label.h:37 label_header`, `lib/format_text/layout.h:36-110 pv_header, pv_header_extension, disk_locn`. `unobserved` = not settled by the code read.

## base: pvcreate defaults, one orphan PV, 100 MiB file

Command `pvcreate <dev>`, no lvm.conf overrides, page size 4096. Layout (the mda part: `lvm2-mda` base):

| structure | offset | size | content and pointer |
|---|---|---|---|
| zeroed start | 0 | 2048 | `dev_write_zeros(dev,0,2048)` when `pp->zero` (default yes): `tools/toollib.c:6268` |
| label_header | 512 (sector 1) | 32 | id `LABELONE` (8), sector_xl (8) = label sector, crc_xl (4), offset_xl (4) = 32, type `LVM2 001` (8): `lib/label/label.c:199-215 label_write`; type set in `lib/format_text/text_label.c:104-110 _text_write` |
| pv_header | 544 | 40 + areas | pv_uuid (32 bytes, no terminator), device_size_xl (8, bytes, from `lvmcache_device_size`), disk_areas_xl from byte 40 of the header (absolute 584): `text_label.c:112-122 _text_write` |
| data-area list | 584 | 16 per entry | one entry {offset = pe_start bytes, size}, then {0,0}: `text_label.c:132-135 lvmcache_foreach_da`, `_dl_null_termination`; da size value: unobserved |
| metadata-area list | after the da terminator (616) | 16 per entry | {mda start, mda size} per mda on this dev, then {0,0}: `text_label.c:139 lvmcache_foreach_mda`, `_mda_setup :70-85` |
| pv_header_extension | after the mda terminator (648 with one mda) | 8 + 16 per ba | version (4) = 2 (`PV_HEADER_EXTENSION_VSN`), flags (4) = `lvmcache_ext_flags`; bootloader_areas_xl then {0,0}: `text_label.c:147-160 _text_write`, `_ba_setup :61` |
| rest of the sector | | | zero (`memset(buf,0,LABEL_SIZE)`: `label.c:199`) |
| crc_xl | 528 | 4 | `calc_crc(INITIAL_CRC, &offset_xl .. end of the 512 bytes)`: `label.c:206-207` |

File length = device size (pvcreate does not extend it). Orphan: PV_EXT_USED clear (`format-text.c:1703-1713 _set_ext_flags`).

Guards inside the write (each fails the write): `text_label.c:70-76` mda entry does not fit before `label_end` ("does not fit in PV label"); `:89-95` no space for a list terminator; `:141-146` no space for the extension ("no space for PV header extension in label"). The bound is the label's 512 bytes; the exact maximum area count: unobserved.

Write order in `pvcreate_each_device` (`toollib.c:6240-6277`): `pv_create` (memory only) -> `device_id_add` -> `label_remove` -> zero 2048 -> `pv_write` -> `_text_pv_write` -> `_write_single_mda` per mda, `_set_ext_flags`, `label_write` (`format-text.c:1801-1816`). The label is the last write of pvcreate.

## pvcreate (entry, refusals, wipe of an existing label)

- `pvcreate_each_device` refuses a device that already is a PV in a VG without `-ff` ("Can't initialize physical volume ... without -ff", `toollib.c:5210-5232` prompt code); with `-ff` and `--yes` it proceeds, interactively it asks "Really INITIALIZE". An orphan PV or unlabelled device needs no prompt (`:5412-5415`).
- `wipe_known_signatures(... TYPE_LVM1_MEMBER | TYPE_LVM2_MEMBER ...)` (`toollib.c:6157`) wipes other signatures; which types it handles: unobserved.
- `label_remove` runs next (`:6259`), see `## pvremove`: every old label in sectors 0-3 is zeroed before the new one is written. The 2048-byte zero (`--zero y`) covers sectors 0-3 too; with `--zero n` only the labels `label_remove` finds are zeroed.
- Option rules: see the option sections below.

## pvcreate --labelsector

- `tools/args.h:393`; check in `pvcreate_params_from_args` (`toollib.c:5029-5034`): value >= `LABEL_SCAN_SECTORS` (4, `lib/label/label.h:28`) -> error "labelsector must be less than 4"; default `DEFAULT_LABELSECTOR` 1 (`lib/config/defaults.h:207`, `metadata.c:1447 pvcreate_params_set_defaults`).
- `_text_pv_initialise` stores it in `pv->label_sector` when not -1 (`format-text.c:1998`).
- `label_write` second guard: `LABEL_SIZE + sector*512 > LABEL_SCAN_SIZE` (2048) -> "Label sector N beyond range", return 0 (`label.c:191-195`). Sector 3 passes (512 + 1536 = 2048), 4 fails. `toollib.c:5029` refuses first, so the `label.c` guard is reached only by callers that bypass it: unobserved which.
- label_header.sector_xl = the sector (`label.c:200`); offset_xl 32 (`:201`); mda0 start stays 4096 for every sector (`lvm2-mda ## pvcreate --labelsector`).
- Write position `label->sector << SECTOR_SHIFT` (`label.c:225`); behaviour on a 4096-byte logical sector device: unobserved.

## pvcreate --dataalignment and --dataalignmentoffset (and devices/data_alignment, devices/default_data_alignment)

Parse, `set_pe_align`, guards and results: `lvm2-mda ## pvcreate --dataalignment and --dataalignmentoffset`. Label side: the data-area entry of the pv_header holds pe_start; `--dataalignment N` makes pe_start the first multiple of N at or above the end of mda0 (`format-text.c:1919 set_pe_align`, `:1931 final_alignment_sectors`, `:1966`, then `_text_pv_add_metadata_area :2411-2418`). `devices/default_data_alignment` (MiB, default 1) applies when neither `--dataalignment` nor `devices/data_alignment` is set (`metadata.c:172`, `format-text.c:1974`). Label and pv_header positions do not move; only `disk_areas_xl[0].offset` and the mda size change. Data-area size field (`_da_setup`, `text_label.c:55-58`): unobserved for a fresh PV.

## pvcreate --bootloaderareasize

Parse and placement: `lvm2-mda ## pvcreate --bootloaderareasize`. Label side: the extension's bootloader_areas_xl list {ba_start bytes, ba_size bytes} then {0,0} (`text_label.c:152-160`, `_ba_setup :61`); without it only {0,0}. Guard `pv->size < final_alignment + ba_size` -> error (`format-text.c:1940`).

## pvcreate --uuid and --restorefile

- Rules: `--restorefile` needs `--uuid`; `--uuid` alone refused when `devices/require_restorefile_with_uuid` unless `--norestorefile`; one device only (`tools/pvcreate.c:20-60`).
- `--uuid` sets `pva.idp`; `pv_create` copies it instead of `id_create` (`metadata.c:1507-1511`). `_text_write` copies it to pv_header.pv_uuid (`text_label.c:112-114`) as 32 raw bytes.
- `--restorefile`: pe_start, ba and extent data from the backup (`pvcreate.c:75-94`); pe_start locked; device_size_xl is the real device size from the cache, not the backup's.
- Duplicate-UUID refusal for `pvcreate --uuid`: unobserved (only `pvck` repair has one, `pvck.c:2438-2445`).

## pvcreate --setphysicalvolumesize

- `tools/pvcreate.c:55-59`: negative refused, stored in `pva.size`. `pv_create` (`metadata.c:1498-1527`): real size from `dev_get_size`; a non-zero `size` replaces `pv->size` ("Pretending size is N sectors"), warning "Overriding real size" when larger than the device (`:1520-1524`).
- Prompt: size differs from the device -> `PROMPT_PVCREATE_DEV_SIZE`; `--yes` warns "Faking size of PV" and proceeds; interactive asks; "no" fails that PV (`toollib.c:5397-5405`, `:5239-5255`).
- Guards: `pv->size < pv_min_size()` (`DEFAULT_PV_MIN_SIZE_KB` 2048 KiB: `defaults.h:56`) -> "Size must exceed minimum" (`metadata.c:1529`); `pv->size < data_alignment + offset` -> "Data alignment must not exceed device size" (`:1536`).
- On disk: device_size_xl comes from `lvmcache_device_size(info)` (`text_label.c:112`); whether that is the faked or the real size: unobserved (cache fill not read).

## pvremove

- `pvremove` goes through `pvcreate_each_device` with the `arg_remove` list (`tools/pvremove.c:61`). A PV in a VG is refused unless `-ff` ("PV %s is used by VG %s so please use vgreduce first." and "(If you are certain you need pvremove, then confirm by using --force twice.)"); `-ff --yes` warns and proceeds; interactive asks "Really WIPE LABELS" (`toollib.c:5257-5275`).
- `label_remove` (`lib/label/label.c:115-170`): opens the device exclusively (failure "Failed to open device"); for sectors 0..3 reads 512 bytes (read failure: error, sector skipped); if id == `LABELONE` it wipes only when `sector_xl == sector`; if the id differs, it wipes when a labeller's `can_handle` accepts (type == `LVM2 001`, `text_label.c:27`). Wipe = `dev_write_zeros(dev, sector*512, 512)`.
- So a stale label with right id but wrong sector_xl stays; a sector with another id but type `LVM2 001` is wiped.
- Nothing else is written: mda header at 4096, VG text and data area stay (FIXME `label.c:114`). `device_id_pvremove` changes the devices file, not the device (`toollib.c:6302`).
- Result: the label sector is 512 zero bytes; the device is no longer a PV.

## pvchange

- `pvchange_single` (`tools/pvchange.c`). Options that reach the label: `--uuid`; `-x`, `--addtag`, `--deltag` go to the VG text only; `--metadataignore` is an mda flag (`lvm2-mda`).
- `--uuid`: new random id by `id_create` (`pvchange.c:151`); PV in a VG: `pv_write(cmd, pv, 1)` rewrites the label with the new uuid, then `vg_write`/`vg_commit` store the text (`:163-181`); orphan: `pv_write(cmd, pv, 0)` (`:185`). `pv_write` with flag 0 on a non-orphan PV is an assertion failure (`metadata.c:3636`).
- Label rewrite = `_text_pv_write` path (`format-text.c:1801-1816`): same sector, crc recomputed, device_size_xl from the cache, ext flags per orphan state.
- Other guards of `pvchange_single` before this point: unobserved.

## vgextend (new PV) and vgreduce (removed PV)

- `vgextend` of an unlabelled device or orphan: `pp->preserve_existing = 1`, `pp->force = PROMPT` (`tools/vgextend.c:164-167`), then `pvcreate_each_device` (`:183`): the same wipe, zero and `pv_write` as pvcreate, so the label is first written as orphan. A PV in another VG: refused "Physical volume '%s' is already in volume group '%s'" (`toollib.c:5262-5265`). The pvcreate options are parsed (`pvcreate_params_from_args`, `vgextend.c:158`).
- At VG commit, `vg_write` writes the label of each PV in `pv_write_list` (`metadata.c:3030-3031` `pv_write(vg->cmd, pvl->pv, 1)`) and adds any PV whose `pv_needs_rewrite` asks for it (`:3011-3026`, warning "Updating PV header on %s for VG %s"). `_set_ext_flags` sets PV_EXT_USED because the PV is no longer orphan (`format-text.c:1703-1713`). Same sector, crc recomputed.
- `vgreduce`: `_remove_pv` refuses the last PV ("Volume Groups must always contain at least one PV") and a PV with allocated extents ("LVs still present on PV with UUID ... Can't remove from VG") (`tools/vgreduce.c:24-48`). In `vg_remove_direct` (`metadata.c:658-695`) the removed PV gets `vg_name = orphan`, `dev_get_size`, then `pv_write(vg->cmd, pv, 0)`: label and pv_header rewritten as orphan, PV_EXT_USED cleared. FIXME at `metadata.c:689` "Write to same sector label was read from": whether `pv->label_sector` survives: unobserved.
- A missing PV is skipped (`is_missing_pv`, `metadata.c:675`): no label write.

## pvresize

Mda movement: `lvm2-mda ## pvresize`. Label side: `pv_resize` (`lib/metadata/pv_manip.c:559`) updates size and pe_count, `_text_pv_resize` (`format-text.c:2589-2640`) moves mda1 and the data area; the PV is written through the same `_text_pv_write` path: same sector, device_size_xl = new size in bytes, da size and mda list updated, crc recomputed. pe_start unchanged (`pv_manip.c:177`). `--setphysicalvolumesize` on pvresize: `tools/pvresize.c:69-75` (negative refused). Shrink guard against allocated extents: unobserved.

## lvm.conf settings that reach the label

- `devices/data_alignment`, `default_data_alignment`, `data_alignment_offset_detection`, `md_chunk_alignment`, `data_alignment_detection`: pe_start (`lvm2-mda`).
- `metadata/pvmetadatacopies`, `pvmetadatasize`, `pvmetadataignore`: mda list entries (`lvm2-mda`).
- `devices/require_restorefile_with_uuid`: the `--uuid` guard (`lib/config/config_settings.h:529`).
- No lvm.conf setting changes the label sector: `DEFAULT_LABELSECTOR` is compiled (`defaults.h:207`); only `--labelsector` sets it.

## pvck --repairtype label_header

`_repair_label_header` (`tools/pvck.c:1942-2010`): dumps the current label (`_dump_label_and_pv_header`); none found: warns "No LVM label found" and asks to write unless `--yes`; reads the 512 bytes at `labelsector*512`; sets id `LABELONE`, type `LVM2 001`, sector_xl = labelsector, offset_xl = 32; recomputes crc over offset_xl to the end of the 512 bytes; `--test` does not write; asks "Write new LVM header" unless `--yes`; writes the 512 bytes back (`dev_write_bytes`). Bytes from 32 (pv_header) are unchanged. Default of pvck's labelsector (`pvck.c:3069`): unobserved.

## pvck --repairtype pv_header

`_repair_pv_header` (`pvck.c:2259`): takes PV uuid and pe_start from a metadata backup file or the VG text on the device (`_get_pv_info_from_metadata`); device size from `dev_get_size`; a PV uuid that exists on another device: error "Cannot use PV UUID %s which exists on %s" (`:2438-2445`). Writes (`:2452-2500`): label_header id, type, sector_xl, offset_xl 32; pv_uuid; device_size_xl = device bytes; disk_areas_xl[0] = {pe_start bytes, size 0}, [1] = {0,0}; mda1 = {4096, pe_start bytes - 4096} if mda_count > 0; mda2 = {mda2_offset, mda2_size} if > 1; terminator; extension version 2, flags = PV_EXT_USED always (even for an orphan), bootloader_areas_xl[0] = {0,0}; crc recomputed (`:2501-2505`); 512 bytes written (`:2530`). The mda headers are not written by this repair. Mda detection when no location is listed: `_check_for_mda1`, `_check_for_mda2` (details unobserved).

## pvck --dump headers

`_dump_label_and_pv_header` (`pvck.c:1054`) is the checker view of label_header, pv_header uuid and size, each disk_areas_xl entry by index, the extension; entry `_dump_headers` `:1425`. Exact output text: unobserved here (see `reader-label ## pvck: --dump headers entry and exit`).

## recipe: label rewritten after pvresize, vgextend, vgreduce, pvchange

All reach `label_write` only through `_text_pv_write` (`format-text.c:1810-1816`) or the pvck repair writers. The sector is `label->sector` (as read, or `--labelsector` for a new PV); id, sector_xl, offset_xl 32 and type fixed; crc recomputed; device_size_xl, da, mda and ba lists from the cache; PV_EXT_USED set for a PV in a VG, cleared for an orphan.

## unobserved summary

- da size field for a fresh PV; device_size_xl source with a faked size.
- maximum area count that fits in the label; signatures `wipe_known_signatures` removes.
- 4096-byte logical sector device behaviour of the label write.
- `pvcreate --uuid` duplicate refusal; `pvchange --uuid` guards; `pvresize` shrink guard; which callers bypass the `labelsector < 4` check.
- older eras: not traced, no stub names one.
