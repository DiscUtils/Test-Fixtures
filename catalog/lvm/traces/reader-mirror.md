# Reader trace: mirror segment and dm-log disk log (reader-mirror)

Tags: lvm2 v2_03_44 (`lvm2:`), linux v7.3 (`linux:`). Reader = lvm2 text import of the `mirror` segment type (`lib/mirror/mirrored.c`), `vg_validate` (vgck), activation (`_mirrored_add_target_line` builds the table), and the kernel `dm-raid1` constructor and `dm-log` disk log. Outcomes: refuse (import fails, VG not read), error (vg_validate fails, vgck fails), kernel refuses the table, warn, ignore. Line numbers are those of the tags above (the stubs' linux line numbers differ by a few lines; these are the ones read).

## check: mirror segment import (_mirrored_text_import)
Order of the reads, per segment of type `mirror`: `mirror_count` (area count hook, before the segment is allocated), then in `text_import`: `extents_moved`, `region_size`, `mirror_log`, the region-size-with-log test, `mirrors`, `text_import_areas`. lvm2:lib/mirror/mirrored.c:77-128 _mirrored_text_import
- `mirror_count` missing (or not an unsigned integer): refuse "Couldn't read 'mirror_count' for segment". lvm2:lib/mirror/mirrored.c:66-72 _mirrored_text_import_area_count. Value 0: `text_import_areas` refuses "Zero areas not allowed for segment" (reached only if the `mirrors` key exists). lvm2:lib/format_text/import_vsn1.c:511-515 text_import_areas
- `extents_moved` present: must be a uint32, else refuse "Couldn't read 'extents_moved'"; when read, `seg->status |= PVMOVE` (the key itself makes the segment a pvmove mirror segment). lvm2:lib/mirror/mirrored.c:81-91
- `region_size` present: must be a uint32, else refuse "Couldn't read 'region_size'". Absent: stays 0 (accepted). No range or power-of-two test at import. lvm2:lib/mirror/mirrored.c:93-100
- `mirror_log` present (string): `find_lv(vg, name)`; not found: refuse "Unrecognised mirror log in segment". Found: the log LV gets `status |= MIRROR_LOG` and `vg->fixup_imported_mirrors = 1`. lvm2:lib/mirror/mirrored.c:103-112
- `mirror_log` present and `region_size` 0 (absent or 0): refuse "Missing region size for mirror log". lvm2:lib/mirror/mirrored.c:113-118
- `mirror_log` absent: core log; `seg->log_lv` stays NULL; `region_size` absent with no log is accepted at import (but see vg_validate). lvm2:lib/mirror/mirrored.c:93-118
- `mirrors` array missing: refuse "Couldn't find mirrors array". lvm2:lib/mirror/mirrored.c:120-125
- Whether `dm_config_get_str` fails on a key of the wrong type (`mirror_log = 3`) and whether `dm_config_get_uint32` rejects a negative or oversized value is `unobserved` (libdm not read).

## check: mirrors array (text_import_areas, status MIRROR_IMAGE)
Same function as the striped areas; the status argument MIRROR_IMAGE is passed to `set_lv_segment_area_lv`. lvm2:lib/mirror/mirrored.c:127 text_import_areas; lvm2:lib/format_text/import_vsn1.c:505-577
- `area_count == 0`: refuse "Zero areas not allowed". Per element: name not a string: "Bad volume name"; no following offset: "Missing offset"; offset not an int: "Bad offset"; offset < 0 or > UINT32_MAX: "Out-of-range offset". All refuse the import. lvm2:lib/format_text/import_vsn1.c:511-533
- The name is looked up first as a PV of the VG (`find_pv_by_pv_name`), then as an LV (`find_lv`) with `set_lv_segment_area_lv(seg, s, lv1, offset, MIRROR_IMAGE)`; neither found: refuse "Couldn't find volume ... for segment". An image LV must already have been read ("FIXME Cope if LV not yet read in"). lvm2:lib/format_text/import_vsn1.c:536-554
- Entry count differing from `mirror_count`, more (`cv` left over) or fewer (`s < area_count`): refuse "Incorrect number of areas in area array". lvm2:lib/format_text/import_vsn1.c:564-572
- An entry naming a PV (AREA_PV) is accepted by import; `vg_validate` tests only AREA_LV entries for mirror image pointers. lvm2:lib/format_text/import_vsn1.c:536-539
- Effect of `set_lv_segment_area_lv` with MIRROR_IMAGE: sets the status on the image LV (body `unobserved`). MIRROR_IMAGE is never in a status line: flags.c row has a NULL name. lvm2:lib/format_text/flags.c:89 MIRROR_IMAGE

## check: mirror_count and the mirrors array disagree
Either direction refuses at import with "Incorrect number of areas in area array for segment". `mirror_count` is the area count used to allocate the segment before the array is read. lvm2:lib/mirror/mirrored.c:66-72; lvm2:lib/format_text/import_vsn1.c:564-572 text_import_areas

## check: mirror_log shared or naming a mirror image
- Import does not check that the log LV is unused or not an image: it sets MIRROR_LOG on whatever LV is named and sets `fixup_imported_mirrors`. lvm2:lib/mirror/mirrored.c:103-112
- `fixup_imported_mirrors` (after all LVs are read) calls `add_seg_to_segs_using_this_lv(log_lv, seg)` for each mirror segment with a log; whether a second owner is refused there is `unobserved` (body not read). lvm2:lib/metadata/mirror.c:1588-1604 fixup_imported_mirrors
- `vg_validate`, for a segment with a log: the log LV must be MIRROR_LOG ("log LV is not a mirror log") and `find_mirror_seg(first_seg(log_lv))` must be this segment, else "log LV does not point back to mirror segment". A log shared by two mirror segments, or a log that is an image of another mirror, is expected to fail the second test; `find_mirror_seg` body `unobserved`. Each is a seg_error: `check_lv_segments` fails, vgck fails. lvm2:lib/metadata/merge.c:449-457 _check_lv_segment

## check: vg_validate on a mirror segment
`_check_lv_segment` for `seg_is_mirrored`, plus the per-area loop in `check_lv_segments_incomplete_vg`. Failure: "LV segments corrupted", vgck ECMD_FAILED (see reader-seg). lvm2:lib/metadata/merge.c:449-475, 664-690
- log LV tests: above.
- Type `mirror` only: `region_size == 0`: error "region size is zero" (a core-log mirror with `region_size` absent is accepted by import and fails here); else if the LV name does not contain `_mlog` and `region_size > seg->lv->size` (sectors): "region size is bigger than LV itself"; else `region_size` not a power of two: "region size is non power of 2". An if/else chain: one error per segment. lvm2:lib/metadata/merge.c:458-466
- Per AREA_LV area whose LV is MIRROR_IMAGE: `find_seg_by_le(image, seg_le)` missing or `find_mirror_seg(it) != seg`: error "mirror image N missing mirror ptr". lvm2:lib/metadata/merge.c:668-678
- Per AREA_LV area of a mirrored non-raid segment: `image->le_count != seg->area_len`: error "mirrored image N has wrong size". An image with several segments passes if its total LE count equals `area_len`. lvm2:lib/metadata/merge.c:680-688
- A MIRROR_IMAGE LV whose segment is not found in a mirrored segment: error "mirror image is not mirrored". lvm2:lib/metadata/merge.c:373-376
- Partial VG (a PV under an image missing): `vgck` fails on "missing N physical volumes" (reader-seg); the mirror-specific outcome beyond that is `unobserved`.

## check: LV flags MIRROR_IMAGE, MIRROR_LOG, MIRRORED, NOTSYNCED
flags.c: MIRROR_IMAGE, MIRROR_LOG, MIRRORED have a NULL name and class 0: never written to or read from a `status = [...]` list. MIRROR_IMAGE and MIRROR_LOG are set during import (areas, `mirror_log` key). Where MIRRORED is set on import is `unobserved`. NOTSYNCED is `{LV_NOTSYNCED, "NOTSYNCED", STATUS_FLAG}`: read and written as a word in the LV `status` list. lvm2:lib/format_text/flags.c:65, 89-91
- `is_temporary_mirror_layer` / `find_temporary_mirror`: names only read; the condition is `unobserved`. lvm2:lib/metadata/mirror.c:43, 55

## check: extents_moved and pvmove mirror
- `extents_moved` is read as a uint32 (above) and written as `extents_moved = N` (an extent count) only when `seg->status & PVMOVE`, with a size comment. lvm2:lib/mirror/mirrored.c:130-141 _mirrored_text_export
- Activation per pvmove segment (`_mirrored_add_target_line`): `extents_copied == area_len`: MIRR_COMPLETED, start_area 1 (linear mapping of the second area); otherwise the first such segment (`(*pvmove_mirror_count)++` is 0) is MIRR_RUNNING (a `mirror` target); each later one is MIRR_DISABLED, area_count 1, linear mapping of the first area. Non-RUNNING segments get `add_linear_area_to_dtree`. For a RUNNING pvmove segment the region size comes from `adjusted_mirror_region_size` (the stored `region_size` is not used). lvm2:lib/mirror/mirrored.c:313-375
- `seg->area_count == 1` (conversion under way): MIRR_DISABLED, linear mapping of the single area. lvm2:lib/mirror/mirrored.c:337-338
- Non-pvmove RUNNING mirror with `region_size` 0: activation refuses "Missing region size for mirror segment." lvm2:lib/mirror/mirrored.c:363-368
- pvmove mirror log: none (`mirror_log` absent), core log with the pvmove UUID. lvm2:lib/mirror/mirrored.c:277-292 _add_log

## check: region_size at lvm2 (adjusted_mirror_region_size)
- Writer-side clamp, not a reader check: when `extents*extent_size < UINT32_MAX` and `region_size >` that length (sectors), region_size becomes the largest power of two not above the length (`1 << (31 - clz(len or 1))`). The text import takes region_size as stored. lvm2:lib/metadata/mirror.c:131-147
- A length that is a power of two gives region_size == length (one region). lvm2:lib/metadata/mirror.c:136-139
- The default region size (1024 sectors = 512 KiB) is from `get_default_region_size`: `unobserved` (config code not read); 1024 is from the stub text.
- lvm2 does not limit the region count at import; the kernel does (below).

## check: dm-raid1 constructor (mirror_ctr)
Table: `log_type #log_params <log_params> #mirrors [dev offset]{2,} [#features <features>]`. Any refusal sets `ti->error` and the table load fails (the LV cannot be activated). linux:drivers/md/dm-raid1.c:1070-1182 mirror_ctr
- Log: `argc < 2`: "Insufficient mirror log arguments"; param count not an unsigned number: "Invalid mirror log argument count"; more params than args left: "Insufficient mirror log arguments"; `dm_dirty_log_create` NULL (unknown type name, or the log constructor refuses): "Error creating mirror dirty log". linux:drivers/md/dm-raid1.c:986-1019 create_dirty_log; linux:drivers/md/dm-log.c:148-174 dm_dirty_log_create
- Core log takes 1 or 2 arguments, disk log 2 or 3; other counts: DMWARN "wrong number of arguments", constructor fails, so "Error creating mirror dirty log". linux:drivers/md/dm-log.c:381-384, 559-562
- `#mirrors` missing, non-numeric, `< 2` or `> MAX_NR_MIRRORS`: "Invalid number of mirrors". MAX_NR_MIRRORS = DM_KCOPYD_MAX_REGIONS + 1; the stubs say 9; `include/linux/dm-kcopyd.h` is not in the source cache, so the value of DM_KCOPYD_MAX_REGIONS (8) is `unobserved`. linux:drivers/md/dm-raid1.c:29, 1097-1102
- Fewer than `2 * nr_mirrors` remaining args: "Too few mirror arguments". Per mirror: offset not an unsigned number: "Invalid offset"; device lookup failure: "Device lookup failure". linux:drivers/md/dm-raid1.c:1106-1110, 955-980 get_mirror
- Features: count must parse ("Invalid number of features") and not exceed the remaining args ("Not enough arguments to support feature count"); only `handle_errors` and `keep_log`, else "Unrecognised feature requested"; `keep_log` without `handle_errors`: "keep_log feature requires the handle_errors feature". linux:drivers/md/dm-raid1.c:1021-1067 parse_features
- Args left after features: "Too many mirror arguments". linux:drivers/md/dm-raid1.c:1167-1171
- lvm2 emits `handle_errors` (older `block_on_error`) only when `_block_on_error_available`, the mirror is not pvmove and dmeventd monitoring is on; whether lvm2 ever emits `keep_log` is `unobserved`. lvm2:lib/mirror/mirrored.c:297-309 _add_log, 411-430
- Leg sizes against `ti->len` are not checked in the constructor lines read (`unobserved`; only `dm_set_target_max_io_len` at linux:drivers/md/dm-raid1.c:1131).

## check: kernel region_size and region count (create_log_context)
Core and disk logs alike (the disk log passes the arguments after the device). linux:drivers/md/dm-log.c:368-523 create_log_context
- Optional last argument: `sync` -> FORCESYNC, `nosync` -> NOSYNC, anything else: DMWARN "unrecognised sync argument", constructor fails. linux:drivers/md/dm-log.c:386-395
- region_size parse `%u` with nothing after it, else "invalid region size". `_check_region_size`: `region_size < 2` or `> ti->len` (sectors): refuse; not a power of two: refuse. So region_size == target length (one region) is the last valid value, `ti->len + 1` the first invalid; 1, 3, 1000 invalid; 2 valid. linux:drivers/md/dm-log.c:349-358, 397-401
- region_count = ceil(ti->len / region_size); `> UINT_MAX`: refuse "region count exceeds limit". linux:drivers/md/dm-log.c:403-407
- bitset_size = round_up(region_count, BITS_PER_LONG) / 8 bytes (64-bit long: multiples of 8; the reference kernel's long size is `unobserved`, assume 64-bit). linux:drivers/md/dm-log.c:426-432
- Disk log: `buf_size = round_up(LOG_OFFSET*512 + bitset_size, logical block size of the log device)`; `buf_size > bdev_nr_bytes(log device)`: DMWARN "log device too small", refuse. A device exactly buf_size bytes is accepted. linux:drivers/md/dm-log.c:455-464
- Bitmap placement: `clean_bits = disk_header + LOG_OFFSET*512`, byte 1024 of the log device; header at byte 0 (16 bytes); the whole buffer is written back. linux:drivers/md/dm-log.c:201, 466, 487-488
- `clean_bits` is set all-ones before the header is read; `sync_bits` all-ones for NOSYNC else zero; `sync_count = region_count` for NOSYNC else 0. linux:drivers/md/dm-log.c:491, 504-505
- Core log (`core_ctr`): no device, no header; whole mirror out of sync at every start unless NOSYNC. linux:drivers/md/dm-log.c:525-529, 504-505

## check: log_header_disk (read_header)
Layout, little-endian, packed, 16 bytes at byte 0 of the log device: `magic` u32 at 0, `version` u32 at 4, `nr_regions` u64 at 8. MIRROR_MAGIC 0x4D695272 ("MiRr" as a number; bytes on disk 72 52 69 4D), MIRROR_DISK_VERSION 2, LOG_OFFSET 2 sectors. linux:drivers/md/dm-log.c:195-212 log_header_disk; 285-297 header_to_disk, header_from_disk
- The whole buffer (header and bitmap) is read in one I/O at resume; I/O error: DMWARN "Failed to read header", `fail_log_device` (log_dev_failed = 1, a table event), `nr_regions` forced to 0, all regions out of sync. linux:drivers/md/dm-log.c:596-617 disk_resume; 299-304 rw_header
- "New log required": `sync != DEFAULTSYNC` (sync or nosync given) OR `magic != MIRROR_MAGIC`: the on-disk header is ignored: magic and version set to current, `nr_regions = 0`. The on-disk bitmap is then overwritten for bits `0..region_count-1` by the grow loop (all clear, or all set for NOSYNC). A zeroed `_mlog` reads as new, all out of sync. linux:drivers/md/dm-log.c:329-334 read_header; 619-627 disk_resume
- Version, little-endian host: version 1 is promoted to 2 silently; any other version than 2 with magic MiRr and DEFAULTSYNC (0, 3, ...): DMWARN "incompatible disk log version", `read_header` returns -EINVAL, which `disk_resume` treats as the read failure above (log device failed, nr_regions 0, all out of sync). The constructor does not refuse; the target still runs with the log failed. Big-endian hosts do not promote 1 (reference host assumed little-endian, `unobserved`). linux:drivers/md/dm-log.c:336-344
- `nr_regions < region_count` (grown): bits `nr_regions .. region_count-1` are set (NOSYNC) or cleared (otherwise); bits below `nr_regions` keep their on-disk values. linux:drivers/md/dm-log.c:619-627
- `nr_regions > region_count` (shrunk): only bits from `region_count` to the next multiple of BITS_PER_LONG are cleared; bits beyond are outside the bitset and never read. linux:drivers/md/dm-log.c:629-631
- lvm2's own header, `nr_regions = 0xFFFFFFFFFFFFFFFF`: not below `region_count`, so no bit is cleared by the grow loop and the on-disk bitmap is used as written; lvm2 wipes the log LV first to 0x00 (out of sync) or 0xFF (`in_sync`), so the first activation resyncs everything or nothing. The shrink loop clears the bits above `region_count` to the long boundary. linux:drivers/md/dm-log.c:620-631; lvm2:lib/metadata/mirror.c:204-212, 283-297
- End of resume: `sync_bits` = copy of `clean_bits`; `sync_count = memweight(clean_bits)`; `sync_search = 0`; `header.nr_regions = region_count`; the whole buffer is written, then flushed; write failure: DMWARN, `fail_log_device`, resume returns the error. linux:drivers/md/dm-log.c:633-657
- After the first activation the header holds magic 0x4D695272, version 2, `nr_regions = region_count`; the bitmap is at byte 1024. lvm2 alone writes only 16 header bytes (`dev_write_bytes(dev, 0, 16)`) with `nr_regions = (uint64)-1`, after wiping the LV to 0 or 0xFF. lvm2:lib/metadata/mirror.c:204-248 _write_log_header; 283-297 _init_mirror_log
- lvm2 never parses an existing log's header or bitmap; it reads sync state only from the dm status line (`dm_get_status_mirror`). A corrupt log has a kernel outcome only, no lvm2 or vgck one. lvm2:lib/mirror/mirrored.c:164-186 _mirrored_target_percent

## check: log bitmap and region bits
- Bit order: `test_bit_le` / `__set_bit_le`: region r is bit `r % 8` of byte `1024 + r/8` (within 32-bit little-endian words, so the same as bytes). Bit set in `clean_bits` = region clean (in sync), clear = dirty. linux:drivers/md/dm-log.c:261-278
- Word thresholds (64-bit): bitset is a multiple of 8 bytes; region_count 1..64: 8 bytes; 65..128: 16 bytes; bits past `region_count` up to the long boundary are cleared at resume; the buffer is rounded up to the log device's logical block size. linux:drivers/md/dm-log.c:426-430, 455-457, 629-631
- At resume `sync_bits` = `clean_bits`; clear bits are resynced by `core_get_resync_work` (next clear sync bit not already recovering). All set: nothing to resync; all clear: full resync; mixed: only the clear regions. linux:drivers/md/dm-log.c:633-637, 750-770
- During operation: `core_mark_region` clears the clean bit (dirty) and `core_clear_region` sets it (not once `flush_failed`); `disk_flush` writes the buffer only when touched. After an unclean stop the on-disk bits of in-flight regions are clear. linux:drivers/md/dm-log.c:735-748, 695-733
- `disk_flush`: when bits were cleaned and the flush callback fails, all clean bits are cleared and `flush_failed = 1`; the all-dirty bitmap is written. linux:drivers/md/dm-log.c:704-715, 746
- Region hash states (clean, dirty, nosync, recovering) are in memory in `dm-region-hash.c`, built from the log: the file was not read; `unobserved`.

## check: log device size at lvm2 (_mirror_log_extents)
- lvm2 sizes the `_mlog` LV: `region_count = ceil(area_len*pe / region_size)`, `bitset = round_up(region_count, 32) / 8` bytes (32-bit granularity), `log_size = round_up(1024 + bitset, 512) / 512` sectors, divided up to extents. The kernel needs `round_up(1024 + bitset (long-rounded), logical block size)` bytes. Whether an lvm2-sized log can fall short of the kernel's size for some region counts or 4096-byte logical blocks is `unobserved` (not computed). lvm2:lib/metadata/lv_manip.c:1945-1967 _mirror_log_extents; linux:drivers/md/dm-log.c:455-464
- Allocation uses the same function; a bitmap needing more than one extent gets more extents. lvm2:lib/metadata/lv_manip.c:3794-3795

## check: log kind enumeration
MIRROR_LOG_CORE 0, MIRROR_LOG_DISK 1, MIRROR_LOG_MIRRORED 2: lvm2's log count when creating or converting (`set_mirror_log_count`); not stored on disk. The text shows the kind only by `mirror_log` absent (core), a plain LV (disk) or an LV that is itself a `mirror` segment (mirrored log). lvm2:lib/metadata/mirror.c:2209 set_mirror_log_count (name only); lvm2:lib/mirror/mirrored.c:103-112
- Mirrored log: the `mirror_log` LV has its own `mirror` segment of two `_mimage` LVs; its validation applies, with the `_mlog` exemption from the region-size-versus-LV-size test. lvm2:lib/metadata/merge.c:458-466. `_set_up_mirror_log` body `unobserved`. lvm2:lib/metadata/mirror.c:1823

## check: log kind in the activation table
- Disk log: UUID of `seg->log_lv`; core log: the mirror LV's own UUID with `DM_CORELOG`. `DM_NOSYNC` is added when `mirror_in_sync()` is true and the segment is not pvmove. A core log without `nosync` resyncs at every activation. lvm2:lib/mirror/mirrored.c:273-297 _add_log
- NOTSYNCED is the stored form of `--nosync`; `mirror_in_sync()` is a command-state flag set in the create path (lvm2:lib/metadata/lv_manip.c:5833, not read). Whether activating an existing LV with NOTSYNCED passes `nosync` is `unobserved`.

## check: split, remove, add and resync (writer-side actions)
No reader branch; recipe stubs name them.
- `lvchange --resync` (an unknown case): lvm2 side `unobserved`; kernel effect is the `sync` argument (FORCESYNC): header and bitmap discarded at resume (see log_header_disk).
- `lvconvert -m1` / `-m0`, `splitmirrors` (trackchanges: a case since removed), remove an image, add or remove a log: lvm2:lib/metadata/mirror.c:176 _shift_mirror_images (moves the removed leg to the end, keeping the order of the rest), :695 _split_mirror_images, :981 _remove_mirror_images, :1231 lv_remove_mirrors, :1668 remove_mirror_log, :1896 add_mirror_log, :2125 lv_split_mirror_images: names only; bodies `unobserved`.
- Temporary layers (`_mimagetmp_N`): a MIRROR_IMAGE LV that is itself mirrored; import accepts the nesting (an AREA_LV that is a mirror LV) if `vg_validate` holds. lvm2:lib/metadata/mirror.c:43, 55 (names only)

## check: items without mirror-specific reader code
- Striped mirror images (LVM-MIRROR-053), an image with more than one segment (LVM-MIRROR-025), a mirror under a snapshot origin or thin-pool data (LVM-MIRROR-062), log on the same PV as an image (LVM-MIRROR-027, allocation policy only), fully or partially synced mirror (LVM-MIRROR-051, LVM-MIRROR-052), region-hash states (LVM-MIRROR-052): no mirror reader branch; the text is the `mirrors` array naming LVs and the generic checks of reader-seg apply. LVM-MIRROR-025: only `le_count == area_len` matters. lvm2:lib/metadata/merge.c:680-688
- Kernel: legs with different content are a sync state (the log bitmap), never a constructor error. linux:drivers/md/dm-raid1.c:1082-1182
