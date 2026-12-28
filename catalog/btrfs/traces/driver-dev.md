# Trace: writers of the device set (btrfs driver, btrfs-progs device/replace/resize/balance, btrfstune -S)

Sources: linux v7.3 `fs/btrfs/` (`L:`), btrfs-progs v7.3 (`P:`). Read from source, nothing run; what no source line states is `unobserved`.
Profiles table: `L:volumes.c:54-170 btrfs_raid_array`.

## Common: what a commit writes to the super blocks and device items

- Each commit writes every writable in-filesystem device's super, all copies (an fsync writes copy 0 only). The per-device `dev_item` in that super
  is built per device: `generation` 0, `devid`, `total_bytes` and `bytes_used` = the committed values, `uuid`, `fsid` = that device's
  `metadata_uuid` (L:disk-io.c:4143-4205 write_all_supers). Missing devices get nothing written (no bdev), so they keep the old generation (stale).
- Device item in the chunk tree, key (1, 216, devid): inserted by add with `generation` 0 (L:volumes.c:2088-2150 btrfs_add_dev_item);
  updates rewrite id, type, sizes, `total_bytes`, `bytes_used`, not generation or uuid (L:volumes.c:3187 btrfs_update_device).
  Only a seed's item gets a non-zero generation (see btrfstune -S).
- New devid = highest devid in the chunk tree + 1 (L:volumes.c:2045 find_next_devid): a removed middle devid stays a gap; removing the highest
  one and then adding reuses it.
- Removed, replaced and cancelled-target devices: only the super magic (8 bytes) of every copy is zeroed; the rest stays
  (L:volumes.c:2301 btrfs_scratch_superblocks, btrfs_scratch_superblock).

## Chunk layout: how new chunks are placed (all operations that allocate)

- Candidates are writable devices (not the replace target) with free space >= 64 KiB * dev_stripes, sorted by largest free hole, then total free
  (L:volumes.c:5543 btrfs_cmp_device_info, 5853 gather_device_info).
- Device count: rounded down to `devs_increment`, must be >= `devs_min`, capped at `devs_max` (0 = all; SYSTEM also capped by the sys array size)
  (L:volumes.c:6013 decide_stripe_size, 5770).
  min/increment/max: single 1/1/1, dup 1/1/1 (2 stripes on it), raid0 1/1/all, raid1 2/2/2, raid1c3 3/3/3, raid1c4 4/4/4,
  raid10 2/2/all (sub_stripes 2), raid5 2/1/all, raid6 3/1/all.
- Stripe length on each device = the smallest hole among the chosen ones (divided by 2 for dup), capped at 1 GiB and so the logical size is about
  at most min(10% of writable bytes, data 10 GiB; metadata 1 GiB above 50 GiB, else 256 MiB; system 32 MiB), aligned down to 64 KiB
  (L:volumes.c:5930 decide_stripe_size_regular, 5770; L:space-info.c:220 calc_chunk_size; L:volumes.h:36).
- Unequal devices: raid0/10/5/6 take every device that has space, so once the small one is full later chunks have fewer stripes
  (read `num_stripes` per chunk). raid1/1c3/1c4 take the N devices with most space, so the devid pair differs from chunk to chunk.
- New chunk's logical start = end of the last chunk (L:volumes.c:2027 find_next_chunk, 6244): relocated data moves to higher addresses, gaps stay.
- A RAID5 chunk of 2 stripes (RAID6 of 3) keeps its type on disk; the driver maps it as raid1 (raid1c3) (L:volumes.c set_real_chunk_type).
- Empty block groups are deleted later, except the last one of its profile list (L:block-group.c:1681 `list_is_singular`).

## btrfs device add

- `btrfs device add [-f] [-K] <dev>.. <mnt>`: checks for an existing filesystem (`-f` overrides), discards unless `-K`, zeroes the device ends,
  then `BTRFS_IOC_ADD_DEV`, one device at a time (P:cmds/device.c:100-182).
- Driver: refused on a read-only mount unless the filesystem is a seed; device must be > 1 MiB and not already a member
  (L:volumes.c:2921 btrfs_init_new_device). Allowed with a paused balance (L:ioctl.c:2527 btrfs_ioctl_add_dev).
- Writes: dev item (generation 0, `total_bytes` = size rounded down to sector, `bytes_used` 0, fsid = metadata_uuid); super
  `total_bytes` += size, `num_devices` += 1 on all members; a super on the new device. No chunk moves; the new device has no dev extents until
  later allocation (same function). A dev-stats item is made at commit.
- DUP chunks made while single-device stay DUP (both stripes on devid 1); the avail bits keep new allocations DUP until a balance converts
  (L:block-group.c:113 btrfs_reduce_alloc_profile: dup stays allowed with >= 1 device).

## btrfs device remove

- `btrfs device remove <path|devid|missing>.. <mnt>` (alias `delete`): several devices are removed one by one (P:cmds/device.c:228-300).
- Refused: fewer remaining devices than the `devs_min` of any profile in use; the only writable device; the replace target; swapfile
  (L:volumes.c:2196 btrfs_check_raid_min_devices, 2355 btrfs_rm_device). So convert first (raid1 with 2 devices cannot lose one).
- Sequence: shrink the device to 0 (every chunk with a stripe on it is relocated, so rewritten as a new chunk at a new logical address), then
  delete the dev item and dev-stats item, `num_devices` -= 1, `total_bytes` reduced, zero the removed device's super magics if writable
  (L:volumes.c:2355-2540, 5308 btrfs_shrink_device). Before relocating the last data chunk an empty data chunk of the profile is allocated
  (btrfs_may_alloc_data_chunk). Leaves devid gap; other members' devids and uuids unchanged.
- `missing`: the mount must be `degraded` read-write; data is rebuilt from the surviving copies or parity during relocation.
- A removed seed device keeps its super (not writable) and the sprout stands alone (L:volumes.c:2466-2540, `cur_devices != fs_devices`).

## btrfs filesystem resize

- `btrfs filesystem resize [devid:][+/-]size|max|cancel <mnt>`; devid defaults to 1, else the lowest devid as a fallback
  (P:cmds/filesystem.c:1286, 1513-1600).
- Driver: the device must be writable and not the replace target; new size >= 256 MiB and <= the block device; rounded down to sector
  (L:ioctl.c:1007-1150 btrfs_ioctl_resize).
- Grow: dev item `total_bytes` and super `total_bytes` increase, no chunk changes (L:volumes.c:3226 btrfs_grow_device).
- Shrink: chunks with a dev extent ending beyond the new size are relocated (new logical and physical), then both sizes drop
  (L:volumes.c:5308-5520). The image stays its old length, so `total_bytes` < device size. ENOSPC leaves old sizes, with some chunks already moved.
- `--offline` (progs writes unmounted): grow only, single device; sets `total_bytes` in super and dev item, truncates a regular file
  (P:cmds/filesystem.c:1365-1512).

## btrfs replace start (finished)

- `btrfs replace start [-Bfr] <srcdev|devid> <target> <mnt>`; target >= source size; `-r` = read from source only if no other good copy;
  progs zeroes/discards the target first (P:cmds/replace.c:200-330). Without `-B` it forks.
- Driver refuses a seed source; target device gets devid 0, sizes and `bytes_used` copied from the source (L:dev-replace.c:232-337). The source
  may be missing (degraded rw; give the devid); data then comes from other copies.
- Start commits dev-tree item (0, 250, 0) `btrfs_dev_replace_item` with state STARTED=1 and cursors 0 (L:dev-replace.c:588-720, 345
  btrfs_run_dev_replace). While running, the target's super has `dev_item.devid` 0, there is no chunk-tree item for it and super
  `num_devices` is unchanged (L:dev-replace.c:322-327; L:volumes.c:2921 is not used). Writes to the source are duplicated to the target.
  Allocated dev extents are copied to the same physical offsets (scrub).
- Finish (L:dev-replace.c:871-1050): state FINISHED=2; the target takes the source's devid **and device uuid** (swapped), `total_bytes`,
  `bytes_used`; chunk items and dev extents are unchanged; source super magics zeroed if writable; dev item of that devid now describes the
  target. A larger target keeps the source's size until `resize <devid>:max`. `num_devices` unchanged. The item stays with state 2.

## btrfs replace (interrupted: unmount, crash, cancel)

- States: 0 never, 1 started, 2 finished, 3 canceled, 4 suspended (include/uapi/linux/btrfs.h:212-216).
- Clean unmount: state written as SUSPENDED=4 (L:dev-replace.c:1191 btrfs_dev_replace_suspend_for_unmount; L:disk-io.c:4375).
  Crash or power loss: stays STARTED=1 with `cursor_left`/`cursor_right` as of the last commit.
- Either state leaves source (devid as before) and target (devid 0, its own super with the same fsid). Chunk stripes still name the source.
- Mount: rw resumes it (L:disk-io.c:3171, L:dev-replace.c:1223), changing the image; a fixture is observed read-only. Missing source or target
  needs `degraded`, else -EIO (L:dev-replace.c:170-200). A devid 0 device without a running item, or with a finished/canceled one, fails
  -EUCLEAN (same, 94-168). Missing target on rw degraded mount leaves it suspended.
- `btrfs replace cancel` (running or suspended): state CANCELED=3, target super magics zeroed, target dropped from the set; source unchanged
  (L:dev-replace.c:1104-1190; L:volumes.c:2599 btrfs_destroy_dev_replace_tgtdev). A failed copy also ends CANCELED (871-960).
- Recipe: stop by `umount` or a VM kill during a replace of a volume large enough to still be copying; the cursor position is `unobserved`.

## btrfstune -S (seed)

- `btrfstune -S 1 <dev>`: unmounted only; refuses a dirty log; already set needs `-f`. Only super flag `SEEDING` (bit 32) is set and committed
  (generation +1) (P:tune/seeding.c; P:tune/main.c:386-539). `-S 0` asks a confirmation unless `-f`.
- Reader: a device with the flag opens read-only (L:volumes.c:690-702). A seed with METADATA_UUID is rejected (pre-flight (c)).
  Multi-device seeds: flag on every member; `unobserved` how progs walks them.

## btrfs device add to a seed (sprout)

- Mount the seed (read-only), then `btrfs device add <new> <mnt>`; writable afterwards with `mount -o remount,rw` (documented).
- Driver (L:volumes.c:2723 btrfs_init_sprout, 2768 btrfs_setup_sprout, 2820 btrfs_finish_sprout, 2921-3150):
  - new random fsid = metadata_uuid; sprout super `SEEDING` cleared; seed devices' supers are not written again.
  - new device's super: `num_devices` = old + 1 (seed counted), `total_bytes` = old + new.
  - a metadata and a system chunk are first allocated on the new device (6376 init_first_rw_device), then the seed's SYSTEM chunks are
    relocated (3756 btrfs_relocate_sys_chunks), so `sys_chunk_array` names only new-device system chunks. Data and other metadata chunks
    keep naming the seed's devid.
  - seed dev items stay with `fsid` = seed fsid and `generation` set to the seed's super generation; new dev item fsid = new fsid,
    generation 0.
  - tree blocks not rewritten keep the seed fsid in their header.
- Chain: repeat `btrfstune -S 1` on the unmounted sprout and add again (nesting of seed lists, `open_seed_devices`, L:volumes.c:7805).
- Removing the seed (`device remove <seed>`) relocates its chunks to the sprout, deletes its dev item; the seed image stays usable.

## degraded read-write mount that writes new chunks

- Mount `-o degraded` rw is allowed only if every chunk lacks no more devices than its profile tolerates (L:volumes.c:8064
  btrfs_check_rw_degradable, L:disk-io.c:3710); single, dup, raid0: 0. Missing devices are placeholders, not writable, not allocated to
  (L:volumes.c:7506 add_missing_dev).
- New chunk profile = the highest-redundancy profile in use that the writable device count allows (L:block-group.c:113
  btrfs_reduce_alloc_profile). If none fits, the chunk is **single** (no profile bit). Examples by that rule (not observed):
  raid1 on 2 devices, 1 left: single data and metadata. raid1 on 3, 1 missing: raid1. raid5 on 3, 1 missing: raid5 of 2 stripes.
  raid6 on 4, 2 missing: single. raid1c3 on 3, 1 missing: single.
  raid10 on 4, 1 missing: raid10 of 2 stripes.
- Writes only happen when an existing chunk is full or a new one is forced: a fixture must write more than the free space of the old chunks, or
  old-profile chunks keep receiving data (`unobserved` which).
- Result: several profiles for one type; `devid` of the absent device still in the chunk tree, its super stale (lower generation). A later
  full mount takes the newest generation (pre-flight (c)); a `btrfs balance` with `soft` convert repairs, not traced.

## balance convert stopped part way

- `btrfs balance start -dconvert=P[,soft,limit=N] -mconvert=P <mnt>`; `-s` needs `-f`; reducing metadata redundancy needs `-f`
  (P:cmds/balance.c:100-260, 520-540; L:volumes.c:4919 btrfs_balance). The target must be allowed by the writable device count.
- Balance stores item (-4, 248, 0) in the root tree (flags, per-type args) before moving chunks, removes it when done or cancelled
  (L:volumes.c:3923 insert_balance_item, 4919-5120).
- Chunks are relocated one at a time from the highest logical address down (L:volumes.c:4474 __btrfs_balance), each commit leaving old- and
  new-profile chunks. New allocations during a running or paused convert use the target (L:block-group.c:84 get_restripe_target).
- Deterministic recipes for mixed profiles:
  - `limit=1` (or `-dconvert` only, one type): finishes normally, no balance item left; several profiles remain. Preferred: no race.
  - `btrfs balance pause`, unmount or crash: item remains (pause on unmount L:disk-io.c:4373); a rw mount resumes it, unless
    `-o skip_balance` (L:volumes.c:5124 btrfs_resume_balance_async); a ro mount never resumes. Cut point is timing dependent.
  - `btrfs balance cancel`: item removed, finished chunks stay converted.
- With missing devices progs warns and waits 10 s unless `-f` (P:cmds/balance.c:540-580).
