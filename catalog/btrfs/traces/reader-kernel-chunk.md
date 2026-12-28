# Trace: the driver as reader of chunks and devices

Sources: linux v7.3 `fs/btrfs/` (`L:`). Read from source, nothing run. What no source line states is `unobserved`.
Scope: scan and device open, `open_ctree` up to the block groups, chunk and device item checks, dev-replace open, mapping and copy selection, raid56 rebuild, bad-copy repair, `degraded` and `device=`.
Outcomes: **refuse** (scan or mount fails), **other copy** (another mirror or parity is tried), **EIO** (the read fails), **warn** (goes on).
Builds assumed: no `CONFIG_BTRFS_EXPERIMENTAL` (rules section 4). Zoned, remap tree and raid stripe tree branches are not traced.

## order of a mount

1. Scan (`btrfs device scan`, mount source, `device=`): `L:volumes.c:1483 btrfs_scan_one_device`, `L:volumes.c:789 device_list_add`.
2. Open every registered member of the fsid: `L:volumes.c:1262 open_fs_devices`, `L:volumes.c:662 btrfs_open_one_device`; rw mount with no writable device refused `L:super.c:1961`.
3. `open_ctree`: primary super of the newest device only (checksum `L:disk-io.c:3439`, validation incl. system chunk array `L:disk-io.c:3460`), features, `btrfs_read_sys_array` `L:disk-io.c:3562`, chunk root `L:disk-io.c:3571`, `btrfs_read_chunk_tree` `L:disk-io.c:3582` (device items first, then chunk items), drop extra devices `L:disk-io.c:3595`, tree roots, `btrfs_verify_dev_items` `L:disk-io.c:3630`, `btrfs_verify_dev_extents` `L:disk-io.c:3634`, balance, device stats, `btrfs_init_dev_replace` `L:disk-io.c:3653`, `btrfs_read_block_groups` `L:disk-io.c:3685`, rw degradable check `L:disk-io.c:3712`, log replay `L:disk-io.c:3748`.

## check: scan and device registration

- Superblock accepted by the scan if the magic matches and `bytenr` equals the copy's offset; the checksum is not checked here `L:volumes.c:1366 btrfs_read_disk_super`. Only the primary (copy 0) is read `L:volumes.c:1483`.
- `CHANGING_FSID_V2` super flag: scan refused (-EAGAIN) `L:volumes.c:804 device_list_add`.
- A single-device, non-seed filesystem is not registered by a plain scan or `device=` (only when it is the mount source) `L:volumes.c:1433 btrfs_skip_registration`.
- Devices are grouped by super `fsid` (plus `metadata_uuid` when METADATA_UUID) `L:volumes.c:589 find_fsid_by_device`; inside the group a device is identified by `dev_item.devid` + `dev_item.uuid` `L:volumes.c:789 device_list_add`.
- Cloned single-device filesystem (same fsid, other block device, `num_devices` 1, not seed): gets a random in-memory `temp_fsid` and is a separate volume `L:volumes.c:649 find_fsid_by_device`; the super fsid check is skipped for it `L:disk-io.c:2484 btrfs_validate_super` (the `temp_fsid` condition of the fsid compare).
- Open of each member: a super whose devid or device uuid no longer matches the registration is not opened (-EINVAL) `L:volumes.c:682`; other members still open, the mount continues if at least one opened `L:volumes.c:1288 open_fs_devices`.
- `SEEDING` super flag: the device is read-only `L:volumes.c:690`; with METADATA_UUID as well the device is rejected ("invalid seeding and uuid-changed device") `L:volumes.c:690 btrfs_open_one_device`. A read-only block device is also not writable `L:volumes.c:701`.
- A mount without `ro` whose devices are all non-writable (seed alone) is refused `L:super.c:1961`.

## check: duplicate and stale device

- Same fsid + devid + uuid offered twice, filesystem not mounted: the higher generation wins; a lower one offered after a higher one is refused (-EEXIST, "already registered with a higher generation"); offered in the other order the newer replaces the path; equal generation: the last scanned `L:volumes.c:932 device_list_add`.
- While mounted, a second block device for a registered devid: -EEXIST "duplicate device" `L:volumes.c:960`.
- Stale member (same devid, older generation, the only copy of that devid): accepted. The mount reads the super, hence roots, from the device with the highest generation (`latest_dev`) `L:volumes.c:1262 open_fs_devices`, recomputed after extra devices are dropped, excluding replace target and missing devices `L:volumes.c:1068 __btrfs_free_extra_devids`. No generation check on a non-seed member.
- Its old blocks are caught only per read: tree blocks by checksum, `bytenr`, generation ("parent transid verify failed"), level, first key (other copy) `L:disk-io.c:358 btrfs_validate_extent_buffer`; data by checksum (other copy) `L:bio.c:303 btrfs_check_read_bio`. Data without checksums (nodatasum) is returned stale with no detection (no code path compares copies).

## check: latest super checksum and validation

- `open_ctree` checks only the newest device's primary super: bad checksum or bad field refuses the mount; no fallback to super copy 1/2 or to another device's super `L:disk-io.c:3376 open_ctree`, `L:disk-io.c:3439`.
- `num_devices` 0: refuse `L:disk-io.c:2566`. `dev_item.fsid` different from the metadata uuid: refuse `L:disk-io.c:2500 btrfs_validate_super` (so the newest device cannot be a foreign or seed device).
- MIXED_GROUPS with nodesize != sectorsize: refuse `L:disk-io.c:3225 btrfs_check_features`.
- `usebackuproot` replaces tree roots from a backup slot; the chunk root is loaded before it from the super itself and has no backup fallback `L:disk-io.c:2698 init_tree_roots`, `L:disk-io.c:3571`.

## check: system chunk array

All in super validation, so any failure refuses the mount ("superblock contains fatal errors"); no other super copy is tried.

- `sys_chunk_array_size` > 2048: refuse `L:disk-io.c:2322 validate_sys_chunk_array`.
- size smaller than one key + one `btrfs_chunk`: refuse `L:disk-io.c:2329`.
- Entry runs past the size (key, chunk header, or stripes): "short read", refuse `L:disk-io.c:2350`, `L:disk-io.c:2362`, `L:disk-io.c:2367`.
- Key type not CHUNK_ITEM: refuse `L:disk-io.c:2354`. Chunk type without SYSTEM: refuse `L:disk-io.c:2369`.
- Each entry then passes the chunk item checks (below, without the item-size check) `L:disk-io.c:2311`, `L:tree-checker.c:928 btrfs_check_chunk_valid`.
- The entries are walked one after another, each `17 + 48 + num_stripes*32` bytes, and each is entered into the chunk map before the chunk root is read `L:volumes.c:7975 btrfs_read_sys_array`. Key objectid and order are not checked.
- A stripe naming a devid that is not registered: without `degraded` the mount fails here ("failed to read the system array", -ENOENT) `L:volumes.c:7667 handle_missing_device`. Seed devices are not opened yet at this point (only `fs_devices` and its empty seed list are searched), so a system stripe on a seed would count as missing `L:volumes.c:7481 btrfs_find_device`.

## check: chunk item

Run on chunk tree leaves when the leaf is read (`L:tree-checker.c:2377`), and on system array entries. A failing leaf makes that copy bad: **other copy** of the leaf is tried; if all fail, the chunk root or chunk tree read fails and the mount is refused `L:disk-io.c:214 btrfs_read_extent_buffer`, `L:volumes.c:8108 btrfs_read_chunk_tree`.

| Check | Outcome on failure | Pointer |
|---|---|---|
| item shorter than the header before `stripe` (leaf only) | bad leaf | `L:tree-checker.c:1112` |
| item size != size for `num_stripes` (leaf only, `num_stripes` != 0) | bad leaf | `L:tree-checker.c:1127` |
| `num_stripes` 0 (not remapped) | invalid | `L:tree-checker.c:967` |
| `num_stripes` < profile's copies | invalid | `L:tree-checker.c:972` |
| `num_stripes` == parity count (RAID5 1, RAID6 2) | invalid | `L:tree-checker.c:978` |
| key offset (logical start) not sector aligned | invalid | `L:tree-checker.c:984` |
| chunk `sector_size` != super sectorsize | invalid | `L:tree-checker.c:990` |
| `length` 0 or not sector aligned | invalid | `L:tree-checker.c:996` |
| start + length overflows | invalid | `L:tree-checker.c:1001` |
| `stripe_len` != 65536 | invalid | `L:tree-checker.c:1007` |
| `length` >= 2^32 stripes (256 TiB) | invalid | `L:tree-checker.c:1021` |
| type bit outside `BTRFS_BLOCK_GROUP_VALID` | invalid | `L:tree-checker.c:1027` |
| more than one profile bit | invalid | `L:tree-checker.c:1034` |
| no DATA/METADATA/SYSTEM bit (or METADATA_REMAP) | invalid | `L:tree-checker.c:1041` |
| SYSTEM with DATA or METADATA | invalid | `L:tree-checker.c:1052` |
| DATA with METADATA without MIXED_GROUPS | invalid | `L:tree-checker.c:1065` |
| stripe count not the profile's | invalid | `L:tree-checker.c:1085`, `L:tree-checker.c:893 valid_stripe_count` |

Stripe count rules (`valid_stripe_count`): single 1, DUP 2, RAID1 2, RAID1C3 3, RAID1C4 4, RAID5 >= 2, RAID6 >= 3, RAID0 any (>= 1), RAID10 only `sub_stripes` == 2 (num_stripes >= 2 by the copies check; an odd count is not refused, `factor = num_stripes / sub_stripes` `L:volumes.c:7111 map_blocks_raid10`). `sub_stripes` of other profiles is not checked.

## check: chunk item into the chunk map

- A chunk item whose logical start is already covered by a mapped chunk is skipped silently. This is how the chunk tree's copy of a system chunk is ignored in favour of the array entry, and it also drops any other item starting inside an earlier chunk `L:volumes.c:7714 read_one_chunk`. The array wins if the two differ.
- The overlap test covers only the start: the insert compares start addresses `L:volumes.c:6084 btrfs_chunk_map_cmp`, so an item starting below an existing (system array) chunk and running into it is added. It is caught only if the dev-extent or block-group checks disagree.
- `sub_stripes` is taken from the profile table, not from disk (older mkfs wrote 0) `L:volumes.c:7738`.
- RAID5 with 2 stripes is handled as RAID1, RAID6 with 3 as RAID1C3 (in memory only) `L:volumes.c:6134 set_real_chunk_type`.
- Stripes are resolved by devid + dev_uuid (no fsid) `L:volumes.c:7683 read_one_chunk`. Unknown pair: without `degraded` refuse -ENOENT `L:volumes.c:7758`, `L:volumes.c:7667`; with `degraded` a missing placeholder device is created. If no device item later matches it (wrong uuid, or devid without item) `btrfs_verify_dev_items` refuses the mount (-EUCLEAN) even with `degraded` `L:volumes.c:8863 btrfs_verify_dev_items`.
- Addresses are never compared with device or filesystem size; a logical address outside every chunk fails the access with -EINVAL ("unable to find chunk map") `L:volumes.c:3436 btrfs_get_chunk_map`. A tree block there refuses the mount if it is a root needed at mount.
- Chunk tree of any depth is iterated from devid items on `L:volumes.c:8108 btrfs_read_chunk_tree`.

## check: device item

- Tree-checker (leaf read; failure = bad copy of the leaf): objectid 1 `L:tree-checker.c:1169`; item size 98 (`sizeof(btrfs_dev_item)`) `L:tree-checker.c:1175`; devid == key offset `L:tree-checker.c:1183`; `bytes_used` <= `total_bytes` `L:tree-checker.c:1196`. `generation`, `type`, `io_align` not checked.
- Item `fsid` != metadata uuid: taken as a seed device (see seed) `L:volumes.c:7885 read_one_dev`.
- No registered device with devid + uuid + fsid, or registered but not opened: without `degraded` refuse -ENOENT "devid N uuid U is missing" `L:volumes.c:7892`; with `degraded` warn, mark missing.
- `total_bytes` larger than the block device: refuse -EINVAL `L:volumes.c:7956`. Smaller is fine (the rest is unused). Missing devices are not size-checked.
- Count of device items != super `num_devices`: warn, fixed in memory, written at next commit `L:volumes.c:8208`.
- super `total_bytes` < sum of writable devices' `total_bytes`: refuse -EINVAL `L:volumes.c:8217`.
- A registered device that no device item or chunk stripe names (removed or left-over image, devid != 0) is closed and forgotten without a message in this function `L:volumes.c:1116 btrfs_free_extra_devids`, `L:volumes.c:1068`. The super read at the start of `open_ctree` comes from the highest-generation member before this cleanup, so a left-over image that is the newest would supply the super (consequence of the order above, not run). If the recomputed `latest_dev` has no block device: refuse -EIO "failed to read devices" `L:disk-io.c:3597`.

## check: seed devices

- Device item fsid differing from the metadata uuid opens that seed fsid `L:volumes.c:7805 open_seed_devices`: all registered devices of that fsid are opened read-only `L:volumes.c:7847`. A multi-device seed and a chain of seeds are handled by one call per distinct fsid.
- Seed fsid not registered: without `degraded` refuse -ENOENT "failed to find fsid ... seed devices" `L:volumes.c:7824`. With `degraded` an empty seed set is made and the device added as missing.
- Registered fsid that is not a seed (no SEEDING flag): refuse -EINVAL `L:volumes.c:7853`.
- A seed device's super generation must equal the generation in the sprout's device item, else refuse -EINVAL `L:volumes.c:7947 read_one_dev` (the item gets it at sprouting `L:volumes.c:2881 btrfs_finish_sprout`).
- Consequence read from the code, not run: a missing seed device placeholder has generation 0, and the compare at `L:volumes.c:7947` applies to it, so a `degraded` mount with an absent seed device is refused -EINVAL whenever the item's generation is non-zero. Phase 2 should observe this.
- Tree blocks may carry the metadata uuid or any opened seed fsid; anything else is a bad copy ("bad fsid") `L:disk-io.c:332 check_tree_block_fsid`.
- A sprout whose seed was removed has no seed device item left, so it needs no seed (only the fsid rule above concerns old blocks; whether it accepts blocks still carrying the removed seed's fsid: unobserved).

## check: device extents and block groups

Whether a check depends on the block group items or the device extents:

- Chunk map, device items, degraded test, mapping and copy selection use neither.
- Device extents `L:volumes.c:8759 btrfs_verify_dev_extents` (refuse, -EUCLEAN): no extents at all; overlap with the previous extent of the same device `L:volumes.c:8824`; no chunk at `chunk_offset`; length != chunk length / data stripes `L:volumes.c:8653`; no stripe with that devid and physical offset; devid unknown; end beyond the device item's `total_bytes` `L:volumes.c:8694`; a chunk with fewer extents than stripes `L:volumes.c:8739`. An extent below 1 MiB only warns `L:volumes.c:8667`. Skipped entirely with `rescue=ignorebadroots` `L:volumes.c:8778`.
- Block group items: every chunk needs a block group with the same start and length and the same type bits (DATA/METADATA/SYSTEM; profile bits not compared) `L:block-group.c:2447 check_chunk_block_group_mappings`, and every block group needs such a chunk `L:block-group.c:2175 read_bg_from_eb`. Mismatch refuses. Not read at all with no block group root or unknown compat_ro bits (dummy groups) `L:block-group.c:2684`; `ignorebadroots` falls back to dummy groups on error `L:block-group.c:2778`.

## check: dev-replace at mount

`L:dev-replace.c:70 btrfs_init_dev_replace`; devid 0 is the target.

- Item absent: fine unless a devid 0 device is registered, then refuse -EUCLEAN `L:dev-replace.c:103`. Item of wrong size: warn "ignore entry", treated as absent `L:dev-replace.c:131`.
- State never started, finished or canceled: fine; with a devid 0 device present, refuse -EUCLEAN "replace without active item" `L:dev-replace.c:163`. Other state values fall through the switch and are accepted.
- State started or suspended: source devid (item) missing without `degraded`: refuse -EIO `L:dev-replace.c:180`; target (devid 0) missing without `degraded`: refuse -EIO `L:dev-replace.c:188`. With `degraded` both are tolerated. Target present: it takes the source's sizes in memory `L:dev-replace.c:198`.
- The target has no device item (`btrfs_verify_dev_items` skips devid 0 `L:volumes.c:8863`) and is kept by the extra-device cleanup `L:volumes.c:1068`.
- Reads never map to the target: chunk stripes name real devids, and extra stripes are added only for writes `L:volumes.c:7339 btrfs_map_block`. So the cursors do not change what a reader returns. The source's stripes are avoided only when `cont_reading_from_srcdev_mode` is AVOID and another present copy exists `L:volumes.c:6659 find_live_mirror`.
- Finished replace: the new device has the old devid; an old device still carrying a super is handled by the duplicate rule (higher generation wins). The old super is wiped by the replace itself (writer trace `driver-dev`).

## check: mount options device= and degraded

- `device=<path>` (repeatable) scans that path during option parsing; a scan error fails the mount `L:super.c:373`.
- `degraded` allows missing devices at chunk, device item, seed and replace checks `L:super.c:350`, `L:volumes.c:7667`, `L:volumes.c:7892`.
- `ro,degraded`: no further tolerance test. A mount without `ro` also requires, for every chunk, missing stripes <= the profile's tolerance (single, DUP, RAID0: 0; RAID1, RAID10, RAID5: 1; RAID6, RAID1C3: 2; RAID1C4: 3), else refuse -EINVAL `L:disk-io.c:3712`, `L:volumes.c:8052 btrfs_check_rw_degradable`. Counted per chunk, not per mirror pair.
- More devices missing than tolerated under `ro,degraded`: the mount succeeds if the needed trees can be read; a read of a range with no surviving copy gets an I/O error `L:bio.c:499 btrfs_submit_dev_bio`. No zeros are substituted.

## check: which copy is read first

`L:volumes.c:7231 btrfs_map_block` with mirror 0:

- single, RAID0: only one copy. DUP: always mirror 1 (first stripe) `L:volumes.c:7095 map_blocks_dup`.
- RAID1, RAID1C3, RAID1C4: stripe `pid % num_stripes`; RAID10: `pid % 2` inside the pair `L:volumes.c:6646 find_live_mirror`. If that device is absent, the first present one in stripe order. So which of the copies is read is not fixed; a fixture that must fail a read has to damage all copies.
- RAID5/6: the data stripe itself (mirror 1); parity is read only for recovery `L:volumes.c:7316`.
- Read policies `rr` and `devid` exist only with CONFIG_BTRFS_EXPERIMENTAL `L:volumes.c:6620`.

## mapping: common

`offset = logical - chunk start`; `stripe_nr = offset >> 16`; `so = offset & 0xffff` `L:volumes.c:6976 btrfs_max_io_len`. A read is cut at the next 64 KiB boundary for RAID0/10/5/6 (single, DUP, RAID1: the whole chunk). Physical byte on the stripe's device = `stripe[i].offset + so + row * 65536`, where `i` and `row` come from the profile `L:volumes.c:7027 set_io_stripe`. The computation uses the offset inside the chunk, not the absolute address `L:volumes.c:7282`.

Worked example used below: chunk start 0x40000000, read at logical 0x40035000, so offset 0x35000, `stripe_nr` 3, `so` 0x5000. Stripe i of the chunk has offset `(i+1) * 0x1000000` (made-up values).

## mapping: single

`i = stripe_nr % 1 = 0`, `row = 3` `L:volumes.c:7188 map_blocks_single`. Physical 0x1000000 + 0x5000 + 3*0x10000 = **0x1035000** on stripe 0's devid. Each chunk may name a different devid.

## mapping: DUP

`i = mirror - 1`, `row = 3` `L:volumes.c:7095`. Mirror 1 = **0x1035000**, mirror 2 = **0x2035000**, both on the same device.

## mapping: RAID0

`i = stripe_nr % n`, `row = stripe_nr / n` `L:volumes.c:7066 map_blocks_raid0`. n = 2: i = 1, row 1: **0x2015000** on stripe 1. n = 1 works the same way (i = 0, row 3).

## mapping: RAID1 RAID1C3 RAID1C4

All stripes hold the same bytes at `offset`; `i = mirror - 1` `L:volumes.c:7075 map_blocks_raid1`. Copies: **0x1035000**, **0x2035000** (RAID1); 0x3035000 (C3); 0x4035000 (C4).

## mapping: RAID10

`factor = num_stripes / 2`; `i = (stripe_nr % factor) * 2 + mirror - 1`; `row = stripe_nr / factor` `L:volumes.c:7111 map_blocks_raid10`. n = 4: factor 2, pair = 3 % 2 = 1, row 1: copies on stripes 2 and 3: **0x3015000**, **0x4015000**. Pairs are adjacent stripes (0,1), (2,3).

## mapping: RAID5

`d = n - 1`; `data = stripe_nr % d`; `row = stripe_nr / d`; `i = (row + data) % n` `L:volumes.c:7170 map_blocks_raid56_read`. P of a row is on stripe `(row + d) % n` (the full-stripe order is data 0..d-1, then P, rotated by row) `L:volumes.c:7395`. n = 3: data 1, row 1, i = 2: **0x3015000**; data 0 on stripe 1 (0x2015000), P on stripe 0 (0x1015000). Rebuild: data1 = P xor data0. n = 2 is mapped as RAID1 (same bytes at `offset` on both).

## mapping: RAID6

As RAID5 with `d = n - 2`; P on `(row + d) % n`, Q on `(row + d + 1) % n` `L:volumes.c:7170`, `L:volumes.c:7395`. n = 4: d = 2, data 1, row 1, i = 2: **0x3015000**; data 0 stripe 1 (0x2015000), P stripe 3 (0x4015000), Q stripe 0 (0x1015000). n = 3 is mapped as RAID1C3.

## check: bad copy, metadata

`L:disk-io.c:214 btrfs_read_extent_buffer`: any of I/O error, wrong header `bytenr`, foreign fsid, level out of range, checksum, level, generation, first key, owner or tree-checker failure (`L:disk-io.c:358`) triggers the other mirrors in turn; with one copy (single, RAID0) or all copies bad: **EIO/EUCLEAN**, which at a root read refuses the mount. `rescue=ignoremetacsums` accepts a bad checksum `L:disk-io.c:358`. On success a rw mount rewrites the bad copy; `ro` does not (-EROFS / skipped) `L:disk-io.c:175 btrfs_repair_eb_io_failure`.

## check: bad copy, data

`L:bio.c:303 btrfs_check_read_bio`, per sector: I/O error or checksum mismatch (`L:inode.c:3563 btrfs_data_csum_ok`) queues a repair read from the next mirror, cycling until one matches `L:bio.c:240 repair_one_sector`. One copy (single, RAID0): EIO `L:bio.c:265`. All mirrors tried: EIO, the buffer zeroed `L:bio.c:211`, `L:inode.c:3595`. A sector without a checksum is accepted from the first copy read. A good copy is written back to the bad ones only if not read-only `L:bio.c:223`, `L:bio.c:960`.

## check: RAID5 and RAID6 rebuild

- Mirror count: RAID5 2; RAID6 `num_stripes` `L:volumes.c:6490 btrfs_chunk_map_num_copies`. Mirror 1 = read the data stripe; mirror >= 2 = rebuild from the rest `L:bio.c:585`, `L:raid56.c:2246 raid56_parity_recover`; RAID6 mirror > 2 additionally marks one more stripe as bad `L:raid56.c:2195 set_rbio_raid6_extra_error`.
- A missing device is an I/O error on mirror 1, so rebuild follows as the retry `L:bio.c:499`; during rebuild absent devices are added to the error set `L:raid56.c:2118 recover_rbio`.
- More bad columns in a sector row than the tolerance (RAID5 1, RAID6 2): EIO `L:raid56.c:2053 recover_vertical`.
- RAID6 one data column lost (alone, or with Q): XOR of the other data columns and P; only P and Q lost: nothing to do; data + P: `raid6_recov_datap`; two data: `raid6_recov_2data` `L:raid56.c:1992`, `L:raid56.c:1995`. The Galois field arithmetic is in the kernel raid6 library outside `fs/btrfs`: unobserved here.
- Normal reads never verify parity, so stale parity is harmless while all data devices are present. When a rebuild is needed, the read-rebuild itself loads no data checksums (`L:raid56.c:1890 verify_one_sector`, filled only on the write path `L:raid56.c:2355`); the caller verifies the result (data checksum `L:bio.c:303`, or tree block checks). Stale parity then gives EIO for checksummed data and wrong bytes for nodatasum data.

## check: tree block crossing a stripe boundary

A tree block is mapped in 64 KiB pieces, each bio split at the stripe boundary `L:bio.c:754 btrfs_submit_chunk` (`map_length` < length splits). Unaligned-block acceptance: `L:extent_io.c:3612 check_eb_alignment` (body not traced here).
