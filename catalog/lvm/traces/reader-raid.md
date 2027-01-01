# Reader trace: reader-raid (dm-raid reader, md bitmap load, lvm2 raid segment import)

Tags: lvm2 v2_03_44 (`lvm2:`), linux v7.3 (`linux:`). Files: `linux:drivers/md/dm-raid.c`, `linux:drivers/md/md-bitmap.c`, `linux:drivers/md/md-bitmap.h`, `lvm2:lib/raid/raid.c`.
Outcome words: refuse (importer returns 0 / ctr returns an error), warn+continue, repair (rewrite sb), fall back.
A raid LV is read in two layers. lvm2 imports the text segment; the kernel ctr then gets a table line `raid <type> <nparams> <chunk> [opts] <ndevs> <meta|-> <data|-> ...` and reads the dm-raid superblock block of each rmeta (offset 0) and the md bitmap superblock (offset 4096 bytes of the rmeta: `bitmap_info.offset = to_sector(4096)`, linux:drivers/md/dm-raid.c:2488 super_validate).

## check: lvm2 raid text import, area count
- `_raid_text_import_area_count` reads `device_count` and `stripe_count` with dm_config_get_uint32. lvm2:lib/raid/raid.c:45 _raid_text_import_area_count
- neither present: refuse, "Couldn't read 'device_count' or 'stripe_count'". lvm2:lib/raid/raid.c:54
- both present: refuse, "Only one of 'device_count' and 'stripe_count' allowed". lvm2:lib/raid/raid.c:60
- area_count = stripe_count + device_count (the absent one counts 0). lvm2:lib/raid/raid.c:66
- raid0 and raid0_meta write `stripe_count`; raid1/4/5/6/10 write `device_count`. lvm2:lib/raid/raid.c:192 _raid_text_export_raid0, lvm2:lib/raid/raid.c:202 _raid_text_export_raid. The importer does not tie the key to the segtype: either key is accepted for any raid segtype (no check in raid.c:45-69). unobserved: a caller outside raid.c that compares them.
- area_count 0 (`device_count = 0`): refuse at the areas import, "No areas found for segment". lvm2:lib/raid/raid.c:79 _raid_text_import_areas

## check: lvm2 raid text import, areas list (raids, raid0_lvs)
- list key: `raid0_lvs` when the segtype is plain raid0 (seg_is_raid0), else `raids` (raid0_meta too). Missing: refuse "Couldn't find RAID array for segment". lvm2:lib/raid/raid.c:171 _raid_text_import
- export writes the area list under `raid0_lv`-prefixed name for plain raid0 and `raid` otherwise (out_areas adds the plural). lvm2:lib/raid/raid.c:199 _raid_text_export_raid0
- per slot s < area_count: element not a string: refuse "Bad volume name in areas array". lvm2:lib/raid/raid.c:85
- name not found as an LV of the VG (find_lv): refuse "Couldn't find volume". lvm2:lib/raid/raid.c:91
- an LV whose name contains `_rmeta_` is set as the metadata area (`RAID_META`) and the list advances; the next string must exist, else refuse "Missing data device in areas array". lvm2:lib/raid/raid.c:97, lvm2:lib/raid/raid.c:103
- the data string: not a string / not found: refuse. lvm2:lib/raid/raid.c:108, lvm2:lib/raid/raid.c:114. It is set as `RAID_IMAGE`. lvm2:lib/raid/raid.c:119
- so a pair is `_rmeta_N, _rimage_N`; an entry without `_rmeta_` in its name is taken as an image with no meta area (plain raid0, or a data-only slot). The data LV's name is not checked for `_rimage_`.
- after the loop: leftover strings or fewer slots than area_count: refuse "Incorrect number of areas". An odd count fails as "Missing data device" or by this count check. lvm2:lib/raid/raid.c:126
- slot order is list order; sub-LVs are recognised by name only, whatever their flags.

## check: lvm2 raid text import, scalar attributes
- keys in this order, each read only if the node exists: region_size, stripe_size, data_copies, writebehind, min_recovery_rate, max_recovery_rate, data_offset. lvm2:lib/raid/raid.c:142 raid_attr_import, lvm2:lib/raid/raid.c:154
- unparsable value: `data_copies` and `data_offset` are set to 0 and import continues (tolerated); any other key: refuse "Couldn't read '<key>' for segment". lvm2:lib/raid/raid.c:155-164
- `data_offset = 0` is stored as internal 1 (present, zero); non-zero kept. lvm2:lib/raid/raid.c:166. Export writes 0 for the internal 1. lvm2:lib/raid/raid.c:221
- absent keys leave the field 0. region_size absent is accepted at import; the refusal comes at activation (see "check: lvm2 activation table").
- data_copies < 2 after the read (absent, 0, 1): replaced by `lv_raid_data_copies(segtype, area_count)`: raid10 family 2, mirrored (raid1) area_count, striped raid (4/5/6) parity_devs+1, else 1. lvm2:lib/raid/raid.c:183, lvm2:lib/metadata/raid_manip.c:1371 lv_raid_data_copies. A raid10 with `data_copies = 3` keeps 3; absent gives 2.
- raid0 and raid0_meta: `seg->area_len /= area_count`. Other types keep area_len. lvm2:lib/raid/raid.c:186
- export: data_copies only for raid10 with data_copies > 0; region_size and stripe_size when non-zero; writebehind only for raid1; min/max_recovery_rate when non-zero. lvm2:lib/raid/raid.c:206-221
- `reshape_count` is a segment key written when `seg->reshape_len` is non-zero (extents of reshape space at the start of each rimage); read by the generic importer, absent = 0. lvm2:lib/format_text/import_vsn1.c:432 (reshape_count), lvm2:lib/format_text/export.c:608. The generic importer reads `data_copies` (default 1) at lvm2:lib/format_text/import_vsn1.c:435 before the raid importer overrides it as above.
- segtype names registered in raid.c: raid0, raid0_meta, raid1, raid10, raid10_near, raid4, raid5, raid5_n, raid5_la, raid5_ls, raid5_ra, raid5_rs, raid6, raid6_n_6, raid6_nc, raid6_nr, raid6_zr, raid6_ls_6, raid6_rs_6 (the list I read ends there, lines 642-660). `raid` (generic), raid10_far, raid10_offset, raid6_la_6, raid6_ra_6: unobserved in lvm2 (the kernel names them, see the type table section). What the generic importer does with an unregistered `type`: unobserved here.

## check: lvm2 sub-LV status flags (RAID_IMAGE, RAID_META, REBUILD, WRITEMOSTLY, RESHAPE*)
- `RAID`, `RAID_META`, `RAID_IMAGE` have a NULL name in the flags table: never written or read as status strings; import derives META/IMAGE from the position in the list (set_lv_segment_area_lv ... RAID_META / RAID_IMAGE). lvm2:lib/format_text/flags.c:86-88, lvm2:lib/raid/raid.c:98, lvm2:lib/raid/raid.c:119
- status names: REBUILD, WRITEMOSTLY (STATUS_FLAG); RESHAPE, RESHAPE_DATA_OFFSET, RESHAPE_DELTA_DISKS_PLUS, RESHAPE_DELTA_DISKS_MINUS, REMOVE_AFTER_RESHAPE (SEGTYPE_FLAG). lvm2:lib/format_text/flags.c:66-72

## check: lvm2 activation table (what lvm2 sends to the kernel)
- raid4 needs RAID_FEATURE_RAID4 from the target, else refuse "RAID target does not support RAID4". lvm2:lib/raid/raid.c:324-331 _raid_add_target_line
- area_count 0: refuse (internal error). lvm2:lib/raid/raid.c:333
- area_count > DEFAULT_RAID_MAX_IMAGES (253): refuse "Unable to handle more than 253 devices". lvm2:lib/raid/raid.c:343
- not raid0 and region_size 0: refuse "Missing region size for raid volume". lvm2:lib/raid/raid.c:349-354
- per image status: REBUILD sets bit s in rebuilds; DELTA_DISKS_PLUS +1, DELTA_DISKS_MINUS -1 on delta_disks; PLUS and MINUS both present: refuse (internal error "Invalid request for delta disks minus and delta disks plus"); WRITEMOSTLY sets bit s in writemostly. lvm2:lib/raid/raid.c:356-377
- data_offset = seg->data_offset (internal 1 stays 1); `mirror_in_sync()` set: flags DM_NOSYNC. lvm2:lib/raid/raid.c:379-382
- table type = lvseg_name(seg). parity types: stripes = area_count - parity_devs, mirrors 1; raid0: stripes = area_count; raid10: data_copies, stripes = area_count; raid1: mirrors = data_copies, stripes 1, writebehind, writemostly bitmap. lvm2:lib/raid/raid.c:385-403
- not raid0: region_size, rebuilds, min/max recovery rate, delta_disks, data_offset passed. stripe_size always. lvm2:lib/raid/raid.c:405-416
- availability of a partial LV: raid1 can miss area_count-1 legs; raid0/4/5/6 up to parity_devs (raid0 none); raid10 needs one live leg per group of 2 (copies fixed at 2). lvm2:lib/raid/raid.c:245-300 _raid10_is_available, raid_is_available. Only `first_seg(lv)` is considered. lvm2:lib/raid/raid.c:283

## check: kernel raid type table (name, level, algorithm, minimal devices)
Table `raid_types[]` looked up by name case-insensitively (`get_raid_type`). linux:drivers/md/dm-raid.c:286 raid_types, linux:drivers/md/dm-raid.c:657 get_raid_type
- raid0 level 0 min 2; raid1 level 1 min 2; raid10_far/raid10_offset/raid10_near/raid10 level 10 min 2, algorithm FAR 3 / OFFSET 2 / NEAR 1 / DEFAULT 0. linux:drivers/md/dm-raid.c:294-299, linux:drivers/md/dm-raid.c:280-283
- raid4 is md level 5 with algorithm ALGORITHM_PARITY_0 (the table comment says "raid4 layout = raid5_0"), parity 1, min 2; raid5_n PARITY_N; raid5_ls LEFT_SYMMETRIC; raid5_rs; raid5_la; raid5_ra: all level 5. linux:drivers/md/dm-raid.c:300-305. The stub anchors say superblock `level` is 4 for raid4: this table says level 5 with layout PARITY_0. md does not rewrite it to 4 (stubs saying `level` 4 apply only to the linux v4.8 past form, LVM-VAL-RAID-049).
- raid6_zr, raid6_nr, raid6_nc, raid6_n_6, raid6_ls_6, raid6_rs_6, raid6_la_6, raid6_ra_6: level 6, parity 2, min 4. linux:drivers/md/dm-raid.c:306-313. There is no `raid5`, `raid6` or `raid` name in the kernel table; those aliases exist only in lvm2.
- numeric ALGORITHM_* values (0 LA, 1 RA, 2 LS, 3 RS, 5 PARITY_N, ...) come from md headers outside dm-raid.c: unobserved here (raid5.h not read).
- unknown type in ctr: refuse "Unrecognised raid_type". linux:drivers/md/dm-raid.c:3033-3037 raid_ctr
- (level, layout) in a superblock to type: `get_raid_type_by_ll`: level equal and (raid10 layout flags match or algorithm == layout); none: NULL, and callers refuse. linux:drivers/md/dm-raid.c:669

## check: kernel ctr table line
- no args: refuse "No arguments". num_raid_params then num_raid_devs (1..(argc-1)/2); device count outside 1..253: refuse "Invalid number of supplied raid devices". linux:drivers/md/dm-raid.c:3027-3053 raid_ctr
- then parse_raid_params, parse_dev_params, size setting, analyse_superblocks, size/mode decisions, rs_adjust_data_offsets, md_run ("Failed to run raid array"), md_start ("Failed to start raid array"). linux:drivers/md/dm-raid.c:3059-3273
- target version 1.15.1. linux:drivers/md/dm-raid.c:4152

## check: kernel chunk size (stripe_sectors in the table, stripe_size in lvm2)
- first param, an integer, else refuse "Bad numerical argument given for chunk_size". linux:drivers/md/dm-raid.c:1145
- raid1: non-zero value ignored (message) and set to 0. linux:drivers/md/dm-raid.c:1154-1157
- all other types: not a power of two: refuse "Chunk size must be a power of 2"; < 8 sectors: refuse "Chunk size value is too small". linux:drivers/md/dm-raid.c:1158-1164 parse_raid_params. The smallest accepted is 8 sectors (4 KiB); no page-size test. raid0 included.

## check: kernel option keys and which types allow them
Keys (case-insensitive): sync, nosync, raid10_use_near_sets (no argument); raid10_format, journal_dev, journal_mode, rebuild, write_mostly, max_write_behind, daemon_sleep, data_offset, delta_disks, stripe_cache, min_recovery_rate, max_recovery_rate, region_size, raid10_copies (one argument). linux:drivers/md/dm-raid.c:323-344 __arg_name_flags, linux:drivers/md/dm-raid.c:1193-1462 parse_raid_params
- repeated key: refuse "Only one '<key>' argument allowed" for all but `rebuild` (distinct indexes) and `write_mostly`.
- missing argument: refuse "Wrong number of raid parameters given"; too few: "Not enough raid parameters given". linux:drivers/md/dm-raid.c:1196, 1225
- non-numeric value for numeric keys: refuse "Bad numerical argument given in raid params". linux:drivers/md/dm-raid.c:1307
- unknown key: refuse "Unable to parse RAID parameter". linux:drivers/md/dm-raid.c:1458
- after parsing, any key outside the type's mask: refuse "Invalid flags combination" (rs_check_for_valid_flags). Masks: raid0 data_offset only; raid1 sync, nosync, rebuild, write_mostly, daemon_sleep, min/max_recovery_rate, max_write_behind, region_size, delta_disks, data_offset; raid10 sync, nosync, rebuild, daemon_sleep, rates, region_size, raid10_copies, raid10_format, delta_disks, data_offset, raid10_use_near_sets; raid4/5 sync, nosync, rebuild, daemon_sleep, rates, stripe_cache, region_size, delta_disks, data_offset, journal_dev, journal_mode; raid6 as raid4/5 without nosync. linux:drivers/md/dm-raid.c:140-196, 513-521. So write_mostly on raid0, region_size on raid0, nosync on raid6 all refuse. A second check: nosync on a new raid6 set refuses "'nosync' not allowed for new raid6 set". linux:drivers/md/dm-raid.c:3127
- rebuild index outside 0..raid_disks-1: refuse "Invalid rebuild index given"; duplicate: refuse "rebuild for this index already given"; the device becomes not In_sync with recovery_offset 0. linux:drivers/md/dm-raid.c:1318-1332
- write_mostly: not raid1 refuse; index out of range refuse "Invalid write_mostly index given"; all devices write_mostly refuse "Can't set all raid1 devices to write_mostly". linux:drivers/md/dm-raid.c:1333-1346, 1478
- max_write_behind: not raid1 refuse; negative refuse "Max write-behind limit out of range"; stored as value/2. linux:drivers/md/dm-raid.c:1347-1363
- daemon_sleep negative refuse; min/max_recovery_rate negative refuse; max set and min > max refuse "Bogus recovery rates". linux:drivers/md/dm-raid.c:1364-1437, 1483
- data_offset: negative, or non-zero and (< MIN_FREE_RESHAPE_SPACE = to_sector(4*4096) = 32 sectors, or not a multiple of a page in sectors): refuse "Bogus data_offset value". linux:drivers/md/dm-raid.c:1381-1385, linux:drivers/md/dm-raid.c:26
- delta_disks: |value| outside 1..253 - minimal_devs refuse "Too many delta_disk requested". linux:drivers/md/dm-raid.c:1394
- stripe_cache: not raid4/5/6 refuse; negative refuse. linux:drivers/md/dm-raid.c:1406-1414
- raid10_copies must be 2..raid_disks else refuse "Bad value for 'raid10_copies'"; raid10_format near/offset/far else refuse, non-raid10 refuse. linux:drivers/md/dm-raid.c:1233-1248, 1452
- sync with nosync refuse; rebuild with sync/nosync refuse. linux:drivers/md/dm-raid.c:1465-1476
- journal_dev: raid4/5/6 only; device < 4*2048 sectors refuse "No space for raid4/5/6 journal"; journal_mode needs journal_dev. linux:drivers/md/dm-raid.c:1251-1301. lvm2's raid.c emits none of journal_dev: other writers unobserved.
- raid10: raid10_copies > raid_disks refuse "Not enough devices to satisfy specification"; `near` or default combined with raid10_use_near_sets refuse. linux:drivers/md/dm-raid.c:1500-1523
- raid10 layout word: near/default: copies in the low byte, far copies 1 (`copies | 1<<8`); offset: RAID10_OFFSET (bit 16) | far copies << 8 | 1, plus RAID10_USE_FAR_SETS (bit 18) unless raid10_use_near_sets; far: far copies << 8 | 1 plus USE_FAR_SETS. Bit 17 (BROCKEN_USE_FAR_SETS) is never produced. linux:drivers/md/dm-raid.c:524-527, 600-633
- raid10 layout classification: offset if bit 16; near if the low byte > 1; far if the second byte > 1. linux:drivers/md/dm-raid.c:530-557

## check: kernel region_size (validate_region_size)
- raid0: skipped. linux:drivers/md/dm-raid.c:948
- absent (0): default 4 MiB (8192 sectors), or roundup_pow_of_two(min_region_size) when min_region_size = ti->len / 2^21 exceeds 8192. linux:drivers/md/dm-raid.c:946, 951-963
- given: > ti->len refuse "Supplied region size is too large"; < min_region_size refuse "too small"; not a power of two refuse "Region size is not a power of 2"; < chunk_sectors refuse "Region size is smaller than the chunk size". linux:drivers/md/dm-raid.c:968-988
- stored as bitmap_info.chunksize = bytes. linux:drivers/md/dm-raid.c:994. Region 0 is not a kernel refusal (lvm2 refuses it first). For targets shorter than 2^21 sectors min_region_size is 0, so any power of two >= chunk size passes.
- a requested region differing from the on-disk bitmap chunksize is applied by a bitmap resize at preresume (see the preresume section).

## check: kernel device parameters (meta and data pairs)
- meta arg `-`: no metadata device; otherwise lookup failure refuse "RAID metadata device lookup failure". linux:drivers/md/dm-raid.c:857-870 parse_dev_params
- data arg `-`: only for a not-In_sync slot with recovery_offset 0 (a `rebuild` slot) else refuse "Drive designated for rebuild not specified"; with a meta device refuse "No data device supplied with metadata device". linux:drivers/md/dm-raid.c:876-888
- data lookup failure refuse "RAID device lookup failure". A `-` data slot is a missing device (super_sync sets its failed_devices bit). linux:drivers/md/dm-raid.c:891-896, linux:drivers/md/dm-raid.c:2128-2132
- some slot has meta and data: persistent metadata (persistent 1, major_version 2, external 0); else if a rebuild slot exists and resync_offset is 0: refuse "Unable to rebuild drive while array is not in-sync". linux:drivers/md/dm-raid.c:911-928. A plain raid0 LV with no rmeta runs in external mode: no superblocks read or written.
- `rs_set_dev_and_array_sectors`: raid1 dev = array = len; raid10: raid10_copies < 2 or delta_disks < 0 refuse "Bogus raid10 data copies or delta disks", len*copies not divisible by data stripes refuse; others: len not divisible by data stripes (raid_disks - parity) refuse "Target length not divisible by number of data devices". linux:drivers/md/dm-raid.c:1643-1691
- `_check_data_dev_sectors`: any data device smaller than dev_sectors: refuse "Component device(s) too small". linux:drivers/md/dm-raid.c:1608-1620
- `validate_raid_redundancy`: the raid10 per-group count is linux:drivers/md/dm-raid.c:1057-1093; the levels 1/5/6 limits (lines ~1010-1056) not read: unobserved exact counts. Caller refuses "Insufficient redundancy to activate array" (device without sb page or not In_sync counts as lost). linux:drivers/md/dm-raid.c:2609-2612

## check: dm-raid superblock layout (struct dm_raid_superblock)
Little-endian, packed, at offset 0 of the rmeta; one logical block is read (sb_size = bdev logical block size, must be >= sizeof(struct) and <= PAGE_SIZE, else refuse "superblock size of a logical block is no longer valid"). linux:drivers/md/dm-raid.c:1953-2028, linux:drivers/md/dm-raid.c:2550-2554
- offsets (computed from field order and widths): magic 0 (0x64526D44), compat_features 4, num_devices 8, array_position 12, events 16, failed_devices 24, disk_recovery_offset 32, array_resync_offset 40, level 48, layout 52, stripe_sectors 56, flags 60, reshape_position 64, new_level 72, new_layout 76, new_stripe_sectors 80, delta_disks 84, array_sectors 88, data_offset 96, new_data_offset 104, sectors 112, extended_failed_devices 120 (3 x u64, DISKS_ARRAY_ELEMS = (253+63)/8/8 = 4, minus 1), incompat_features 144; sizeof 148. linux:drivers/md/dm-raid.c:219, 1954-2028
- `flags`: SB_FLAG_RESHAPE_ACTIVE 0x1, SB_FLAG_RESHAPE_BACKWARDS 0x2; FEATURE_FLAG_SUPPORTS_V190 0x1. linux:drivers/md/dm-raid.c:1943-1947
- bytes after the struct up to sb_size are zeroed on write. linux:drivers/md/dm-raid.c:2183
- written by super_sync: magic, compat_features = V190, num_devices = mddev raid_disks, array_position = rdev raid_disk, events, disk_recovery_offset = rdev recovery_offset, array_resync_offset = mddev resync_offset, level, layout, stripe_sectors = chunk_sectors, new_level, new_layout, new_stripe_sectors, delta_disks, reshape_position, flags (RESHAPE_ACTIVE if reshape_position != MaxSector, plus BACKWARDS if delta_disks < 0 or reshape_backwards; both cleared otherwise), array_sectors, data_offset, new_data_offset, sectors = rdev->sectors, incompat_features 0; failed_devices bit i for every slot with no data dev or Faulty. linux:drivers/md/dm-raid.c:2110-2184 super_sync. No write for an rdev without meta_bdev. linux:drivers/md/dm-raid.c:2119

## check: super_load (per device: magic and freshness)
- read failure: md_error, Faulty, error; analyse_superblocks then skips raid0, else drops the device from the array (raid_disk = -1), i.e. it counts as missing. linux:drivers/md/dm-raid.c:2061-2076 read_disk_sb, linux:drivers/md/dm-raid.c:2576-2594
- magic != DM_RAID_MAGIC, or (device not In_sync and recovery_offset 0, a `rebuild` device): the sb is rebuilt from current md state (super_sync), FirstUse set, compat_features = V190; returns 1 only if there is no reference device yet. A zeroed or garbage first block is thus treated as a new device and reinitialised, not refused. linux:drivers/md/dm-raid.c:2212-2223 (covers LVM-VAL-RAID-032 and LVM-VAL-RAID-032)
- otherwise with no refdev: becomes freshest; with one: the device with strictly larger `events` is freshest (equal keeps the earlier). linux:drivers/md/dm-raid.c:2226-2234
- table option `sync` skips reading every superblock and sets MD_ARRAY_FIRST_USE (full resync). linux:drivers/md/dm-raid.c:2537-2538, 2565-2566
- no device with a meta bdev: analyse returns 0 without validation. linux:drivers/md/dm-raid.c:2598

## check: super_init_validation (freshest sb adopted)
- mddev events = sb events, or 1 if 0; raid_disks = num_devices; level, layout, chunk_sectors from the sb. linux:drivers/md/dm-raid.c:2254-2261
- compat_features has V190: new_level, new_layout, new_chunk_sectors, delta_disks, array_sectors loaded. linux:drivers/md/dm-raid.c:2267-2273
  - flags & RESHAPE_ACTIVE: with a `delta_disks` table option: refuse "Reshape requested but raid set is still reshaping"; reshape_backwards = delta_disks < 0 or (delta_disks == 0 and flags & BACKWARDS); reshape_position loaded; type re-derived from (level, layout), none: refuse. linux:drivers/md/dm-raid.c:2276-2292
  - no RESHAPE_ACTIVE: reshape_position stays MaxSector (the stored value is ignored). linux:drivers/md/dm-raid.c:2256
  - bits of `flags` other than 0x1 and 0x2 are not tested here or in any line traced: unobserved elsewhere (LVM-INV-RAID-023).
- compat_features lacks V190 (old metadata): new_* and delta_disks stay as the table set them; takeover requested: refuse "Takeover raid sets not yet supported by metadata"; reshape requested: refuse "Reshaping raid sets not yet supported by metadata"; else message "Discovered old metadata format; upgrading to extended metadata format" and continue. data_offset, sectors and extended_failed_devices are not read (failed_devices extension forced to 0). linux:drivers/md/dm-raid.c:2294-2336, linux:drivers/md/dm-raid.c:2083-2094
- unless `nosync`, resync_offset = sb array_resync_offset. linux:drivers/md/dm-raid.c:2338-2339
- device census: new_devs = FirstUse devices; rebuilds = not In_sync devices. new_devs == raid_disks: new set (MD_ARRAY_FIRST_USE, "Superblocks created for new raid set"). new devices (not all) with new_devs != rebuilds and != delta_disks: refuse "New device injected into existing raid set without 'delta_disks' or 'rebuild' parameter specified". Rebuilds present with new_devs != rebuilds: refuse "%u 'rebuild' devices cannot be injected into a raid set with %u other first-time devices". rebuild_and_new != rebuilds: refuse "new device provided without 'rebuild'". `rebuild` while recovering (resync_offset < dev_sectors) refuse; while reshaping refuse. linux:drivers/md/dm-raid.c:2356-2403
- failed_devices of the freshest sb is the failure set; the stored failed_devices words of all members, the freshest included, are then zeroed in memory. linux:drivers/md/dm-raid.c:2409-2416
- array_position != slot, for a non-new device with raid_disk >= 0: raid10 near with raid_disks divisible by the near copies: sb position rewritten to the slot (accepted); raid10<->raid0 pairs and raid1: accepted with message; every other case (raid4/5/6, raid0): refuse "Cannot change device positions in raid set"; raid10 near with an indivisible count: refuse "Cannot change raid10 near set to odd # of devices!". linux:drivers/md/dm-raid.c:2421-2445
- a device whose slot bit is set in failed_devices is marked Faulty. linux:drivers/md/dm-raid.c:2451-2452

## check: super_validate (per device)
- raid0, device without sb_page, or raid_disk < 0: return 0 unchecked. linux:drivers/md/dm-raid.c:2464-2465
- freshest device first runs super_init_validation (when mddev->events is 0). linux:drivers/md/dm-raid.c:2473
- compat_features non-zero and != 0x1: refuse "Unable to assemble array: Unknown flag(s) in compatible feature flags". linux:drivers/md/dm-raid.c:2476-2480
- incompat_features non-zero: refuse "Unable to assemble array: No incompatible feature flags supported yet". linux:drivers/md/dm-raid.c:2482-2485
- bitmap offset: 0 for raid0 or journal_dev, else 8 sectors (4096 bytes). linux:drivers/md/dm-raid.c:2488
- not FirstUse: with V190 rdev->sectors = sb `sectors`; recovery_offset = sb disk_recovery_offset; MaxSector sets In_sync, otherwise (when not reshaping) In_sync cleared. linux:drivers/md/dm-raid.c:2491-2508
- Faulty (from failed_devices) cleared: recovery_offset 0, not In_sync (the device is rebuilt, not refused). linux:drivers/md/dm-raid.c:2514-2518
- rdev data_offset and new_data_offset from the sb. linux:drivers/md/dm-raid.c:2521-2522
- other devices are validated after the redundancy check; failure refuse "Unable to assemble array: Invalid superblocks". linux:drivers/md/dm-raid.c:2605-2618
- num_devices vs the table's raid_disks and level/layout/stripe_sectors vs the table: not refused in these functions; the sb values become md state and `rs_takeover_requested` / `rs_reshape_requested` (bodies not read) decide: unobserved which message a bare mismatch gets.

## check: size, resize and mode decisions in the ctr
- rdev_sectors = first data rdev->sectors (from the sb) must be non-zero else refuse "Invalid rdev size". reshape_sectors = |data_offset - new_data_offset| or the table data_offset. dev_sectors != rdev_sectors: resize = (dev_sectors != rdev_sectors - reshape_sectors); GROW when dev_sectors > rdev_sectors - reshape_sectors. linux:drivers/md/dm-raid.c:3095-3109
- branches in order: MD_ARRAY_FIRST_USE: new array (raid6 + nosync refuse; recovery from 0; update sbs; table layout adopted); else rs_is_recovering: size_check; else rs_is_reshaping: resize refuse "Can't resize a reshaping raid set"; else takeover requested: reshaping refuse, journal_dev refuse "Can't takeover a journaled raid4/5/6 set", `rs_check_takeover`, `rs_setup_takeover`, update sbs; else reshape requested: journal_dev refuse "Can't reshape a journaled raid4/5/6 set", `rs_prepare_reshape` when reshape_sectors or raid1; else size_check (`rebuild` resets recovery; GROW takes the sb array size and recovery min(resync_offset, dev_sectors); otherwise table sizes, sbs rewritten if the sb array was larger). linux:drivers/md/dm-raid.c:3125-3241
- `rs_check_takeover`: degraded refuse "Can't takeover degraded raid set"; reshaping refuse; allowed from raid0: ->1 or ->5 with 1 disk, ->10 when raid_disks is a multiple, ->4/5/6 with PARITY_N layout and > 1 disk; from raid10: offset layouts refuse, near with raid_disks divisible by copies -> raid0. Remaining cases (lines after 1790) unobserved. linux:drivers/md/dm-raid.c:1743-1790
- `rs_check_reshape` (after md_run): "Reshape not supported", "Can't reshape degraded raid set", "Convert request on recovering raid set prohibited", "raid set already reshaping!", "Reshaping only supported for raid1/4/5/6/10" (all refuse, -EPERM). linux:drivers/md/dm-raid.c:2041-2058
- `rs_prepare_reshape`: raid10 with changed device count, near layout and different copies: raid_disks not divisible by copies refuse "Can't reshape raid10 mirror groups", else layout rewritten without reshape; raid456 reshape; raid1 delta_disks reshape; other: refuse "Called with bogus raid type". linux:drivers/md/dm-raid.c:2784-2840
- `rs_setup_reshape`: with delta_disks a layout change is ignored (message). delta > 0: new devices not In_sync, forward; delta < 0: backward; delta == 0 (layout, stripe or data-offset change): reshape_backwards = device 0 has data_offset ? 0 : 1. forward reshape adds reshape_sectors to every rdev->sectors. linux:drivers/md/dm-raid.c:2849-2950
- `rs_adjust_data_offsets` with the `data_offset` option on a reshapable set: delta < 0: data_offset 0, new = option; delta > 0: data_offset = option, new 0; delta == 0: switch; the data device must have >= 32 free sectors beyond dev_sectors else refuse "No space for forward reshape" / "No space for backward reshape" (-ENOSPC). No option and reshapable: offsets stay as the sb set them; not reshapable: both 0. linux:drivers/md/dm-raid.c:2630-2719
- `rs_reset_inconclusive_reshape`: a recorded layout change with no active reshape is reset to the current layout. linux:drivers/md/dm-raid.c:2957-2964
- `rs_setup_recovery`: raid0 MaxSector; raid6 always dev_sectors; others nosync -> MaxSector else dev_sectors. linux:drivers/md/dm-raid.c:1694-1713

## check: preresume and resume (bitmap load, reshape start, revive)
- preresume runs its body once: rs_update_sbs when flagged (writes all sb blocks); `__load_dirty_region_bitmap` (not raid0, once); bitmap resize when GROW or the requested region differs from the on-disk chunksize; if 0 < resync_offset < MaxSector: MD_RECOVERY_REQUESTED, resync_min = resync_offset; start the reshape when flagged (failure only warns "Failed to check/start reshape, continuing without change"). linux:drivers/md/dm-raid.c:4042-4114
- bitmap load failure: error "Failed to load bitmap", preresume returns it (the device does not resume); resize failure only logs "Failed to resize bitmap". linux:drivers/md/dm-raid.c:3958-3975, 4067-4091
- resume: `attempt_restore_of_faulty_devices` on a later resume: a Faulty device whose sb block is readable again is hot-removed and re-added as a rebuild device (In_sync cleared, recovery_offset 0) and its bit cleared from failed_devices in every sb. linux:drivers/md/dm-raid.c:3875-3955, 4117-4131

## check: md bitmap superblock (bitmap_super_t)
`bitmap_super_t`, 256 bytes: magic 0 (0x6d746962), version 4, uuid 8 (16 bytes), events 24, events_cleared 32, sync_size 40, state 48, chunksize 52, daemon_sleep 56, write_behind 60, sectors_reserved 64, nodes 68, cluster_name 72 (64 bytes), pad to 256. linux:drivers/md/md-bitmap.h:37-53
- read from the rmeta at `bitmap_info.offset` (4096 bytes for dm-raid) by `read_sb_page`, from an rdev that is In_sync and not Faulty. linux:drivers/md/md-bitmap.c:348-360 read_sb_page
- constants: BITMAP_MAJOR_LO/HOSTENDIAN 3, HI 4, CLUSTERED 5, LOCKLESS 6. The state names are bit numbers (enum): STALE 1, WRITE_ERROR 2, FIRST_USE 3 and CLEAN 4 (llbitmap), DAEMON_BUSY 5, SHUTDOWN 6, HOSTENDIAN 15. linux:drivers/md/md-bitmap.h:16-34. The code uses them with set_bit/test_bit on `bitmap->flags`, and the sb `state` field is that flags word (`sb->state = cpu_to_le32(bitmap->flags)`, linux:drivers/md/md-bitmap.c:808; read back by `flags |= le32_to_cpu(sb->state)`, linux:drivers/md/md-bitmap.c:935). So the on-disk state word for STALE is 1<<1 = 0x2 and for WRITE_ERROR 1<<2 = 0x4, not 1 and 2 as the stub anchors have them. unobserved: a build to confirm; Phase 2 must check against an image.
- `md_bitmap_read_sb` refuses (err -EINVAL, warning "invalid bitmap file superblock: <reason>"; the load then fails and dm-raid logs "Failed to load bitmap") for, in order: bad magic; version < 3 or > 5 ("unrecognized superblock version"); chunksize < 512; chunksize not a power of two; daemon_sleep (seconds) < 1 or too large; write_behind > COUNTER_MAX (16383). linux:drivers/md/md-bitmap.c:877-900
- version 6 is not accepted by this reader. md picks the bitmap implementation from the sb version first: 3, 4, 5 -> classic bitmap, 6 -> llbitmap, others warn "unknown bitmap version". linux:drivers/md/md.c:6525-6548. llbitmap checks magic and version == 6 itself. linux:drivers/md/md-llbitmap.c:1232-1238 llbitmap_read_sb. dm-raid never creates llbitmap: it uses the classic bitmap (`mddev_init` default ID_BITMAP, linux:drivers/md/md.c:741); llbitmap is taken only if classic creation fails and the disk already says version 6 (linux:drivers/md/md.c:6555-6595).
- clustered (5): `nodes` read; non-zero nodes triggers md_setup_cluster; for dm-raid unobserved. linux:drivers/md/md-bitmap.c:906-953
- `sync_size` is not validated: it is overwritten in memory with resync_max_sectors. linux:drivers/md/md-bitmap.c:913. A differing stored value is not refused (a removed case, a removed invariant (The md bitmap superblock's uuid equals ...) sync_size part: no refusal in this code).
- `uuid` is compared with mddev->uuid only when mddev->persistent; mismatch: refuse "bitmap superblock UUID mismatch". dm-raid sets persistent = 1 when an rmeta is present. For dm-raid mddev->uuid is zero (dm-raid.c never assigns it): the bitmap uuid is 16 zero bytes and the compare is against zeros. linux:drivers/md/md-bitmap.c:915-924, linux:drivers/md/dm-raid.c:911-914
- stored `events` < mddev->events with no nodes: warn "bitmap file is out of date -- forcing full recovery" and set STALE (continue). linux:drivers/md/md-bitmap.c:925-931
- state OR-ed into flags (STALE, WRITE_ERROR carry over); version 3 sets HOSTENDIAN; events_cleared loaded (replaced by mddev->events when STALE); chunksize, daemon_sleep, max_write_behind, nodes and space (the smaller of current and sectors_reserved) taken from the sb. linux:drivers/md/md-bitmap.c:935-966
- no bitmap_info.offset and no file (raid0 or journal_dev): no sb read; chunksize 128 MiB, STALE. linux:drivers/md/md-bitmap.c:831-838
- `md_bitmap_new_disk_sb` (first creation): magic, version 4, chunksize = region bytes (non power of two: refuse "bitmap chunksize not a power of 2"), daemon_sleep (default 5 s when 0), write_behind capped, sync_size = resync_max_sectors, uuid = mddev->uuid, STALE set, events_cleared = events, nodes 0. linux:drivers/md/md-bitmap.c:760-816. dm-raid takes this path only under MD_ARRAY_FIRST_USE (`__bitmap_create`, linux:drivers/md/md-bitmap.c:2168), and `rs_update_sbs` writes the new sb before the load (linux:drivers/md/dm-raid.c:4042). Without that flag a zero area (bad magic) is refused, so LVM-INV-RAID-012 "treated as new" holds only for new arrays. A new array's bits are all ones after its first load (STALE).
- `bitmap_load`: STALE makes `md_bitmap_init_from_disk` fill the bit area with 0xff (all regions dirty = full resync) and rewrite the pages; dirty bits read little-endian (host order with HOSTENDIAN). Bit i = region i (chunksize bytes); the bit area starts after the 256-byte sb. linux:drivers/md/md-bitmap.c:986-1000, 1381-1431, 2213-2268
- after load: STALE cleared, MD_RECOVERY_NEEDED set, bitmap sb rewritten (`bitmap_update_sb`); WRITE_ERROR set returns -EIO (the load fails). A degraded array whose events_cleared != events marks only regions at or after resync_offset needed (start = resync_offset). linux:drivers/md/md-bitmap.c:2242-2265
- write_behind in the sb comes from the table `max_write_behind` / 2. linux:drivers/md/dm-raid.c:1363, linux:drivers/md/md-bitmap.c:796-800

## check: raid0, raid0_meta and rmeta presence
- raid0: `super_validate` returns early; bitmap offset 0; bitmap load skipped; region_size not validated. linux:drivers/md/dm-raid.c:2464, 2488, 3963, 948. raid0_meta: rmeta devices are in the table, super_sync writes an sb (rdev has meta_bdev), but nothing validates it on read. lvm2: raid0_meta lists `_rmeta_` entries in `raids`; plain raid0 reads `raid0_lvs`. lvm2:lib/raid/raid.c:171
- lvm2 passes no region, rebuild or delta values for raid0. lvm2:lib/raid/raid.c:349, 405
- `rs_is_raid0` versus `rt_is_raid0` during a raid10 -> raid0 takeover: unobserved.

## check: size relations lvm2 and kernel
- array_sectors = (data_stripes + delta_disks) * (dev_sectors - reshape_sectors) (raid10 divided by copies); dev_sectors = len / data_stripes (len*copies/data_stripes for raid10). linux:drivers/md/dm-raid.c:1659-1681
- sb `sectors` = rdev->sectors = md dev_sectors, plus reshape sectors for a forward reshape. linux:drivers/md/dm-raid.c:684-696, 2944-2947, 2179. lvm2 rimage size = data extents + reshape_count extents. lvm2:lib/format_text/export.c:608
- lvm2 area_len per image for non-raid0: no check in raid.c (only the raid0 division at lvm2:lib/raid/raid.c:186): unobserved elsewhere.

## Items without code in these sources
- bitmap uuid and dm-raid's array uuid: both are zero (dm-raid.c never assigns mddev->uuid; see bitmap section).
- unknown bits in the dm-raid sb `flags` (LVM-INV-RAID-023): no check found.
- sb `num_devices` > 253 or `array_position` >= num_devices: no direct check in the traced lines; array_position is only compared with the slot.
- sb `layout`/`stripe_sectors` vs the table: no refusal in super_validate; outcome via takeover/reshape request functions: unobserved.
- a raid LV with two top-level segments (LVM-INV-SEG-050): only the "first_seg" comment at lvm2:lib/raid/raid.c:283; no importer check.
- region_size power-of-two or device-size checks in lvm2: none in raid.c; the kernel does them (validate_region_size).
