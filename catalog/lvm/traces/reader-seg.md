# Reader trace: segment list read and mapped (reader-seg)

Tags: lvm2 v2_03_44 (`lvm2:`), linux v7.3 (`linux:`). Reader = lvm2 text import plus `vg_validate` (vgck) plus activation (dev_manager table lines) plus the kernel target constructors. Outcomes: refuse (import fails, the VG is not read), error (check fails, vgck fails), warn, skip, ignore.

## check: segment import entry (_read_segments)
- Every subsection of an LV section with no value (`!sn->v`) is a segment, whatever its name; counted. lvm2:lib/format_text/import_vsn1.c:587 _read_segments
- A snapshot LV with more than one segment: refuse "Only one segment permitted for snapshot". lvm2:lib/format_text/import_vsn1.c:599
- `segment_count` missing: refuse "Couldn't read segment count". lvm2:lib/format_text/import_vsn1.c:605
- `segment_count` != counted segments: refuse "segment_count and actual number of segments disagree" (smaller and larger alike). lvm2:lib/format_text/import_vsn1.c:611
- Then `check_lv_segments_incomplete_vg(lv)` (refuse on error), then `lv_merge_segments(lv)` ("in case someones been editing things by hand"): adjacent mergeable segments are merged in memory, so an unmerged pair in the text is read as one and rewritten merged at the next write. lvm2:lib/format_text/import_vsn1.c:620-626
- Segment order in the text: `_insert_segment` puts the new segment before the first one with `le` greater than its own, else at the tail; `lv->le_count += seg->len` only on the tail path (an out-of-order segment inserted in the middle does not add to le_count; what the final LE-count check then does is `unobserved`, see "check: LE count"). lvm2:lib/format_text/import_vsn1.c:366-379 _insert_segment

## check: segment section keys (_read_segment)
- No child nodes: refuse "Empty segment section." lvm2:lib/format_text/import_vsn1.c:415
- `start_extent` missing or not an integer: refuse. lvm2:lib/format_text/import_vsn1.c:420
- `extent_count` missing: refuse. lvm2:lib/format_text/import_vsn1.c:426
- `reshape_count` missing: 0; `data_copies` missing: 1 (no error). Read for every type before the type is known. lvm2:lib/format_text/import_vsn1.c:432-436
- `type`: the variable is pre-set to "striped"; `dm_config_get_str` failing refuses "Segment type must be a string."; a segment with no `type` key is striped (whether get_str fails on an absent key is `unobserved`: libdm not read; the pre-set default implies it does not). lvm2:lib/format_text/import_vsn1.c:438-443
- Type name `name+flags`: if a `+` is present and `read_lvflags` accepts the text after it, the name is cut at the plus sign and the flags are or-ed into the LV status; if the flags are not recognised the whole string is looked up as the name (then an unknown type). lvm2:lib/format_text/import_vsn1.c:381-398 _read_segtype_and_lvflags
- Type lookup: first segtype of that exact name in `cmd->segtypes`; none: an unknown segtype is created and added, with the warning "WARNING: Unrecognised segment type <str>"; it never fails. lvm2:lib/metadata/segtype.c:20-36 get_segtype_from_string. `striped` and `linear` are two distinct segtype objects (lvm2:lib/striped/striped.c:283-292); `zero`, `error`, `free` each one (the registration list in lvm2:lib/commands/toolcontext.c is `unobserved`).
- The type's `text_import_area_count` hook (striped and linear only: read `stripe_count`; missing: refuse "Couldn't read 'stripe_count'"); zero, error, free, unknown have no hook, area_count stays 0. lvm2:lib/striped/striped.c:63-72; lvm2:lib/format_text/import_vsn1.c:451
- `alloc_lv_segment` with len = extent_count and area_len = extent_count (non-parity); then the type's `text_import` hook; then optional `tags` (a list; failure refuses). lvm2:lib/format_text/import_vsn1.c:461-480
- After insert: SEG_VIRTUAL types (`zero`, `error`, `free`) set the LV status VIRTUAL. lvm2:lib/format_text/import_vsn1.c:496; flags lvm2:lib/zero/zero.c:97, lvm2:lib/error/errseg.c:99, lvm2:lib/freeseg/freeseg.c:38
- `extent_count` 0 or 4294967295: read by `_read_int32`; no range check in the reader; extent_count 0 gives a segment of len 0 (whether anything else refuses is `unobserved`). lvm2:lib/format_text/import_vsn1.c:426
- `id`, `major`, `minor` keys: read at LV level, not in `_read_segment`: a copy inside a segment section is not read by the segment code. `unobserved`: the LV-level reader at lvm2:lib/format_text/import_vsn1.c:994 was not read.

## check: striped segment import (striped and linear types)
Both names use the same ops; they differ only in `segtype->name` and the target flag (SEG_STRIPED_TARGET / SEG_LINEAR_TARGET, both with SEG_CAN_SPLIT|SEG_AREAS_STRIPED). A segment of type `linear` still needs `stripe_count`; on export lvm2 names the segment by area_count (`_striped_name`: 1 -> "linear") and writes `type = "striped"` for it. lvm2:lib/striped/striped.c:33-36, 96-107, 253-292
- `stripe_count` (the area count): required. Value 0: passes the key read, then `text_import_areas` refuses "Zero areas not allowed for segment". lvm2:lib/format_text/import_vsn1.c:514
- `stripe_size`: read only when `area_count != 1`; missing: refuse "Couldn't read stripe_size". With area_count 1 the key is not read (any value ignored, stripe_size stays 0). Value 0 or a non power of two: no reader check. lvm2:lib/striped/striped.c:78-83
- `stripes` array missing: refuse "Couldn't find stripes array". lvm2:lib/striped/striped.c:85-89
- `area_len /= area_count`: integer division, truncating; extent_count not divisible by stripe_count is not refused by import; it then fails `check_lv_segments` (len != area_len and len != area_len*area_count). lvm2:lib/striped/striped.c:91; lvm2:lib/metadata/merge.c:779-787. With area_count 1, area_len == len.
- `text_import_areas`, per area, up to area_count entries: name not a string: refuse "Bad volume name"; no following element: refuse "Missing offset"; offset not an integer: refuse "Bad offset"; offset < 0 or > UINT32_MAX: refuse "Out-of-range offset"; name found as a PV of the VG -> AREA_PV with that start extent; else found as an LV of the VG -> AREA_LV; else refuse "Couldn't find volume ... for segment". PV is looked up first. lvm2:lib/format_text/import_vsn1.c:519-561
- Leftover elements (more than area_count) or fewer entries: refuse "Incorrect number of areas". lvm2:lib/format_text/import_vsn1.c:569-573
- An LV area must name an LV already read (FIXME comment): a forward reference fails the lookup. lvm2:lib/format_text/import_vsn1.c:547
- AREA_PV: `assign_peg_to_lvseg` splits the PV's pv_segment list at `pe` and `pe + area_len` and marks the piece allocated; no peg: refuse "Missing PV segment on <pv> at <pe>". Behaviour for an area at or past the PV's pe_count, and for overlapping areas, is `unobserved` (`_pv_split_segment` in lvm2:lib/metadata/pv_manip.c not read). lvm2:lib/metadata/lv_manip.c:1318-1334 set_lv_segment_area_pv; lvm2:lib/metadata/pv_manip.c:144-172 assign_peg_to_lvseg
- Offsets 0 and 4294967295 pass the range check. lvm2:lib/format_text/import_vsn1.c:542

## check: LE count
`check_lv_segments_incomplete_vg` (called at read, and again in `vg_validate`): per segment in list order, `le` starts at 0:
- seg->le != running le: error "segment N should begin at LE x (found y)" (first segment not at 0, a hole and an overlap alike). lvm2:lib/metadata/merge.c:772-777
- seg->len != area_len and len != area_len*(area_count - parity_devs): error "inconsistent area_len". lvm2:lib/metadata/merge.c:779-787
- AREA_UNASSIGNED: error; AREA_PV with a missing or mislinked pv_segment: error; AREA_LV that is NULL, in another VG, or the LV itself: error "inconsistent LV area" (rest skipped); an AREA_LV target that does not list the segment in `segs_using_this_lv`, or lists it twice: error. lvm2:lib/metadata/merge.c:798-855
- Sum of seg lengths != lv->le_count: error "inconsistent LE count". lvm2:lib/metadata/merge.c:860-864
- Zero total length: error "has no segment" unless the name matches `pvmove%u`. lvm2:lib/metadata/merge.c:866-873
- The reverse check (segs_using_this_lv entries really point at this LV) follows. lvm2:lib/metadata/merge.c:875-900
- Errors are counted; the loop gives up after 100; returns `!error_count`. lvm2:lib/metadata/merge.c:750-763, 946-948
- At import a failure refuses the VG read; in `vg_validate` it sets r = 0 with "LV segments corrupted in <lv>". lvm2:lib/metadata/metadata.c:2432-2436

## vgck: vg_validate
`vgck` (no --updatemetadata) reads each VG then `vgck_single`: `vg_validate(vg)` failure -> ECMD_FAILED; missing PV count != 0 -> error "The volume group is missing N physical volumes." -> ECMD_FAILED. `vg_validate` runs `check_lv_segments_incomplete_vg` on every LV. A VG that fails the import checks is never reached by vgck (the read fails first). lvm2:tools/vgck.c:84-108 vgck_single, vgck; lvm2:lib/metadata/metadata.c:2287, 2432
- `vgck --updatemetadata` rewrites the metadata with `vg_write`/`vg_commit` and sets handles_unknown_segments and handles_missing_pvs; not a segment check. lvm2:tools/vgck.c:24-82

## check: merge of adjacent segments (lv_merge_segments)
- Skipped (return 1) for a locked LV, a pvmove LV, and a mirror image of a locked or pvmove LV. lvm2:lib/metadata/merge.c:50-56
- Walk: `_merge(prev, current)`; on success `current` is removed from the list. lvm2:lib/metadata/merge.c:58-68
- `_merge` requires the same segtype OBJECT and a `merge_segments` hook: linear vs striped with count 1 never merge; unknown and free types have no hook and never merge. lvm2:lib/metadata/merge.c:31-38; lvm2:lib/unknown/unknown.c:55-59; lvm2:lib/freeseg/freeseg.c:25-27
- striped/linear `_striped_segments_compatible`: same area_count and stripe_size; every area AREA_PV on both sides (an AREA_LV never merges, FIXME in code); same PV; `pe(first) + first->area_len == pe(second)`; equal tag lists. Then len and area_len are summed and the pv_segments merged. lvm2:lib/striped/striped.c:112-161
- zero and error: merged unconditionally (same segtype object). lvm2:lib/zero/zero.c:21-27; lvm2:lib/error/errseg.c:21-27
- Splitting (`lv_split_segment`) is a write path (pvmove, lvreduce). Whether a split inside a striped segment must keep area_len whole per stripe is `unobserved` (body lvm2:lib/metadata/merge.c:954-1040 not read). lvm2:lib/metadata/merge.c:1043 lv_split_segment

## check: unknown segment type
- Created by `init_unknown_segtype(cmd, name)` with ops text_import/text_export/destroy only, no `text_import_area_count`: area_count 0, area_len = extent_count. lvm2:lib/unknown/unknown.c:55-70; lvm2:lib/format_text/import_vsn1.c:451-463
- `_unknown_text_import`: every sibling key of the segment section except `type`, `start_extent`, `tags`, `extent_count` is cloned (with children: subsections and arrays) into `segtype_private`, re-exported verbatim by `_unknown_text_export`. lvm2:lib/unknown/unknown.c:21-47. The `tags` key is skipped by the clone; whether the generic writer emits `tags` for the segment is `unobserved`.
- A VG with an unknown segment is readable. Which commands refuse to write it (handles_unknown_segments) is `unobserved` beyond vgck --updatemetadata, which sets it. lvm2:tools/vgck.c:78
- Activation of an LV with an unknown segment: the type has no `add_target_line` hook; the dev_manager outcome is `unobserved`.
- A known type of another area (thin, raid, cache) is registered in this build, so it is not unknown here; only a build lacking the type sees it as unknown. lvm2:lib/metadata/segtype.c:25-35

## check: zero, error, free segment import
- `zero` and `error` have no import hooks: area_count 0, keys `stripe_count`, `stripes` and any other are not read and not kept. lvm2:lib/zero/zero.c:78-86; lvm2:lib/error/errseg.c:80-88
- `free` has no hooks either; SEG_VIRTUAL, internal; lvm2 never writes it to the text. Read by name it resolves to the free segtype. Whether any check refuses a `free` segment in an LV is `unobserved`. lvm2:lib/freeseg/freeseg.c:25-43
- `check_lv_segments` accepts area_count 0 (the area loop is empty); len must equal area_len. lvm2:lib/metadata/merge.c:779-798

## check: allocation limits (write side, not checked on read)
- MAX_STRIPES is 128. `_validate_area_count` raises INTERNAL_ERROR "area_count %u exceeds maximum" above it; that the text import path reaches it (stripe_count 129 in text) is `unobserved` (hypothesis). lvm2:lib/metadata/metadata-exported.h:34; lvm2:lib/metadata/lv_manip.c:1028-1034; lvcreate --stripes outside 1..128 refused: lvm2:tools/toollib.c:1080-1082
- STRIPE_SIZE_MIN = 4096 >> 9 = 8 sectors; STRIPE_SIZE_MAX = 512 KiB = 1024 sectors. Command line only: `lvcreate` refuses a stripe_size below `segtype_stripe_size_min` (max of STRIPE_SIZE_MIN and the page size, the latter only for raid4/5/6/10) and above the maximum (stripes > 1). The text import has no stripe_size range check. lvm2:lib/metadata/metadata-exported.h:42-43; lvm2:lib/metadata/segtype.c:52-68; lvm2:lib/metadata/lv_manip.c:5030, 5755, 9508; lvm2:tools/toollib.c:1098-1106
- Divisibility messages of lvcreate/lvextend/lvreduce (area_multiple, `_lv_segment_reduce`, A_CAN_SPLIT loop) are `unobserved` (not read). lvm2:lib/metadata/lv_manip.c:59, 1400

## check: allocation maps (pv_map)
- `_create_maps` skips a PV that is not ALLOCATABLE_PV, or flagged PV_ALLOCATION_PROHIBITED (flag cleared), or missing. PV segments not owned by an LV become free alloc areas (before, between, after allocated ones); allocated ones are skipped. Not a read check. lvm2:lib/metadata/pv_map.c:90-150

## check: dm table line, one-area segment (linear)
- `_striped_add_target_line`: area_count 0 -> INTERNAL_ERROR, fail. area_count 1 -> `add_linear_area_to_dtree(len, extent_size, cmd->use_linear_target, ...)`. lvm2:lib/striped/striped.c:198-216
- `add_linear_area_to_dtree`: if `use_linear_target` is 0 and extent size >= page size (sectors): a STRIPED target with chunk = extent_size and one stripe; if 0 and extent size smaller: warn "Using linear target" and linear; if set: linear. The default of `activation/use_linear_target` is `unobserved`. lvm2:lib/activate/dev_manager.c:1337-1368
- `add_areas_line`: a bad PV area (`_bad_pv_area`) or an AREA_LV with no LV: unless `partial_activation` (or `degraded_activation` for raid/integrity LVs only) refuse "Aborting. LV %s is incomplete and --activationmode partial was not specified."; with partial an error area is added (`_add_error_area`). AREA_PV: device name and offset `pe_start + extent_size * pe` sectors. AREA_LV handling past line 3330 is `unobserved`. lvm2:lib/activate/dev_manager.c:3270-3303
- Table line `<start> <len> linear <dev> <pe_start + pe*extent_size>`; libdm emission (`dm_tree_node_add_linear_target`, libdm/libdm-deptree.c) not read.
- Kernel linear ctor: argc != 2 "Invalid argument count"; offset not a plain decimal (`%llu%c` != 1) "Invalid device sector"; device lookup failure "Device lookup failed". linux:drivers/md/dm-linear.c:30-59 linear_ctr

## check: dm table line, striped segment
- area_count > 1: `_striped_check_pmem`: when `stripe_size` < page size (sectors) and any PV area is a DAX (pmem) device: refuse "Stripe size ... is smaller than the page size ... on DAX device"; non-pmem devices allowed. Then `dm_tree_node_add_striped_target(len, stripe_size)` (emission `unobserved`). lvm2:lib/striped/striped.c:175-226
- Kernel stripe ctor: argc < 2 "Not enough arguments"; stripes not a number or 0 "Invalid stripe count"; chunk_size not a number or 0 "Invalid chunk_size"; `ti->len` not divisible by stripes "Target length not divisible by number of stripes"; `len/stripes` not divisible by chunk_size "Target length not divisible by chunk size"; `argc != 2 + 2*stripes` "Not enough destinations specified" (too many too); an offset not decimal or device lookup failure "Couldn't parse stripe destination". Chunk size need not be a power of two (shift -1, division path). linux:drivers/md/dm-stripe.c:64-188 get_stripe, stripe_ctr
- The kernel checks are the only guard on stripe_size dividing the per-stripe length: lvm2 reads and activates any stripe_size.

## check: dm table line, zero and error
- Zero: `dm_tree_node_add_zero_target(len)`, no areas. Kernel `zero_ctr`: argc != 0 -> "No arguments required". lvm2:lib/zero/zero.c:30-40; linux:drivers/md/dm-zero.c:19-24
- Error: `dm_tree_node_add_error_target(len)`. Kernel `io_err_ctr`: never refuses on argc (argc == 2 is read as a backing `<dev> <start>`; other counts ignored); target name "error". lvm2:lib/error/errseg.c:30-40; linux:drivers/md/dm-target.c:161-182, 263-277. Failures inside `io_err_get_args` `unobserved`.
- target_present checks are activation-only: zero needs `zero`, error needs `error` or the old name. lvm2:lib/zero/zero.c:42-58; lvm2:lib/error/errseg.c:42-60
- `replace_lv_with_error_segment` body `unobserved`. lvm2:lib/metadata/lv_manip.c:1718

## check: layered LV areas (AREA_LV)
- Read: an area name that is not a PV but is an LV of the VG becomes AREA_LV, then the checks above (same VG, not the LV itself, back pointer present). lvm2:lib/format_text/import_vsn1.c:551-555; lvm2:lib/metadata/merge.c:813-853
- A segment with a mix of PV and LV areas is read; it never merges (`_striped_segments_compatible` needs all areas AREA_PV). lvm2:lib/striped/striped.c:126-128
- pvmove and layer insertion are write paths (`insert_layer_for_lv`, lvm2:lib/metadata/lv_manip.c:8665-8674, body not read).

## unobserved (summary list)
dm_config_get_str on an absent key; segtype registration list; `_pv_split_segment` failure and overlap; use_linear_target default; libdm table emission; `_lv_split_segment` body; `alloc_lv_segment` area_count check; unknown segment activation; `replace_lv_with_error_segment`; `io_err_get_args`; LV-level id/major/minor reader.
