# Trace: mkfs.btrfs v7.3 (normal build, btrfs-progs v7.3)

Read from source; nothing was run, except where a section says it was seen on a run. Chunk tables under each base are a re-implementation of the allocator (`btrfs-progs:kernel-shared/volumes.c:1687 btrfs_alloc_chunk`,
`btrfs-progs:kernel-shared/volumes.c:1397 init_alloc_chunk_ctl_policy_regular`, `btrfs-progs:kernel-shared/volumes.c:1513 decide_stripe_size_regular`, `btrfs-progs:mkfs/main.c:90`/`197`/`413`/`705`), not a dump: treat
logical and physical numbers as predictions to confirm with `btrfs inspect-internal dump-tree -t chunk` (the default 1 GiB layout it
gives matches the layout the unit's author knows from real dumps, from memory: hypothesis). Metadata-space exhaustion at tiny sizes is not modelled.

## common: order of writes

- `btrfs-progs:mkfs/common.c:387 make_btrfs` writes a temporary file system on device 1 only: one SYSTEM single chunk, logical = physical = 1048576, length
  4194304, holding the first copies of the root, extent, chunk, dev, fs, csum, free space and (bgt) block group tree roots at
  1048576 + i*nodesize (`btrfs-progs:mkfs/common.c:477`, `btrfs-progs:mkfs/common.h:64 default_blocks`); super magic is temporary.
- `btrfs-progs:mkfs/main.c:90 create_metadata_block_groups` adds a temporary single METADATA (mixed: DATA|METADATA) chunk; `btrfs-progs:mkfs/main.c:197 create_data_block_groups`
  a temporary single DATA chunk (not with mixed). Both on device 1, sized from device 1 alone (devices are added afterwards, `btrfs-progs:mkfs/main.c:2374`).
- `btrfs-progs:mkfs/main.c:235 make_root_dir`, commit, then `btrfs-progs:common/device-scan.c:128 btrfs_add_to_fsid` for devices 2..n in argument order
  (devids 2..n), then `btrfs-progs:mkfs/main.c:413 create_raid_groups`: SYSTEM and METADATA chunks **only if the metadata profile is not single**, a DATA
  chunk only if the data profile is not single (never with mixed). A `single` type keeps its temporary chunk, on device 1 only.
- `btrfs-progs:mkfs/main.c:338 recow_roots` COWs every tree, `btrfs-progs:mkfs/main.c:2449` creates the data relocation tree, `btrfs-progs:mkfs/main.c:2465` --rootdir, `btrfs-progs:common/root-tree-utils.c:439 btrfs_rebuild_uuid_tree`,
  then `btrfs-progs:mkfs/main.c:705 cleanup_temp_chunks` removes each block group that is empty and whose profile differs from the requested one for its
  type (`btrfs-progs:mkfs/main.c:587 is_temp_block_group`; SYSTEM uses the metadata profile). Removal deletes the block group item, device extents, chunk
  item and, for SYSTEM, its system chunk array entry (`btrfs-progs:kernel-shared/extent-tree.c:3470 btrfs_remove_block_group`, `:3307 free_system_chunk_item`).
- Result: logical gaps where temporary chunks were, and their physical space free again (e.g. 1 MiB..13 MiB on device 1 for defaults).

## common: chunk sizing and placement

- Logical start = end of the last chunk item (`btrfs-progs:kernel-shared/volumes.c:1053 find_next_chunk`). Physical = first hole at or above 1 MiB that fits (`btrfs-progs:kernel-shared/volumes.c:748 dev_extent_search_start`, `btrfs-progs:kernel-shared/volumes.c:837 find_free_dev_extent_start`).
- Cap: no chunk larger than 10 % of the file system total (`btrfs-progs:kernel-shared/volumes.c:1397`). single: stripe 8 MiB, max 32 MiB. With a profile bit:
  SYSTEM stripe 8 MiB, max 16 MiB, min 1 MiB; DATA (and mixed, the DATA branch is tested first) stripe 1 GiB, max 10 GiB, min 64 MiB;
  METADATA stripe = max = 256 MiB (1 GiB above 50 GiB total), min 32 MiB. If the chunk would exceed the cap, stripe = cap /
  num_stripes rounded down to 64 KiB, then raised to the minimum (`btrfs-progs:kernel-shared/volumes.c:1513`). Chunk length = stripe (dup, raid1*), stripe * n (raid0),
  stripe * n/2 (raid10), stripe * (n - parity) (raid5/6) (`btrfs-progs:kernel-shared/volumes.c:1286 chunk_bytes_by_type`).
- num_stripes: dup 2 on one device; raid1/c3/c4 = 2/3/4; raid0/5/6/10 = all devices (raid10 rounded down to even) (`btrfs-progs:kernel-shared/volumes.c:1463 init_alloc_chunk_ctl`).
  Devices are taken in list order (newest added first), **not** by free space (`btrfs-progs:kernel-shared/volumes.c:1687`); with more devices than copies every raid1/dup
  chunk lands on the same devices (three-device raid1: all chunks on devid 2 and 3). A device without room is skipped and the chunk gets
  fewer stripes down to the minimum; then one retry with the largest free size (`btrfs-progs:kernel-shared/volumes.c:1687`), else `not enough free space to allocate chunk`, exit 1 (`btrfs-progs:mkfs/main.c:386`).
- Every chunk item: stripe_len 65536, io_align/io_width 65536, sector_size = sector size, sub_stripes from the profile table (2 for
  raid10, else 1), owner 2 (`btrfs-progs:kernel-shared/volumes.c:1555 create_chunk`). The temporary SYSTEM chunk of `make_btrfs` instead has io_align/io_width = sector
  size and leaves sub_stripes as zeroed (0) (`btrfs-progs:mkfs/common.c:665`); it survives only when metadata is single, so **a v7.3 single-metadata volume has a
  SYSTEM chunk with sub_stripes 0** (read from `btrfs-progs:mkfs/common.c:666-676`, no sub_stripes setter there; confirm in a dump).

## common: super block, trees, root blocks

- Super at byte 65536; copy 1 at 67108864 and copy 2 at 274877906944, each written only if offset + 4096 <= that device's total_bytes
  (`btrfs-progs:kernel-shared/disk-io.c:2074-2140 write_dev_supers, check_sb_location`; `disk-io.h:143`). Each device's super carries its own dev_item.
- Backup roots: `write_all_supers` fills `super_roots` (4 slots) at every commit (`btrfs-progs:kernel-shared/disk-io.c:2168 backup_super_roots`, `:2256`).
- system chunk array: one entry per surviving SYSTEM chunk (one for every base below).
- Trees of a default result (all level 0 at these sizes): root 1, extent 2, chunk 3 (SYSTEM chunk), dev 4, fs 5, csum 7, uuid 9
  (empty without extra subvolumes), free space 10, block group 11, data relocation -9. No quota tree. Root tree items:
  ROOT_ITEM of each but root and chunk; inode 6 (the root tree directory) items.
- Where each root block ends up after the recow is chosen by the allocator: **unobserved**; locate by reference (super root/chunk_root,
  root item bytenr). Tree blocks sit in the METADATA (mixed: any DATA|METADATA) chunk, the chunk tree in the SYSTEM chunk.
- Feature bits of a default result: incompat MIXED_BACKREF, BIG_METADATA, EXTENDED_IREF, SKINNY_METADATA, NO_HOLES; compat_ro
  FREE_SPACE_TREE, FREE_SPACE_TREE_VALID, BLOCK_GROUP_TREE (`btrfs-progs:common/fsfeatures.h:47`, `btrfs-progs:mkfs/main.c:2055`, `btrfs-progs:kernel-shared/disk-io.c:933 btrfs_check_fs_compatibility`).
- File length: mkfs does not grow or shrink an existing image (without --rootdir); the fs size is the device size rounded down to the sector size (`btrfs-progs:mkfs/main.c:2238`, `btrfs-progs:mkfs/common.c:459`).

## common: items of the root directories

- fs tree (subvolume 5): INODE_ITEM 256 (mode 040755, nlink 1, size 0, nbytes = nodesize, generation = the transaction), INODE_REF
  (256, 12, 256) name `..` index 0; no DIR_ITEM/DIR_INDEX (`btrfs-progs:common/root-tree-utils.c:27 btrfs_make_root_dir`). Data relocation tree: the same pair.
- root tree: INODE_ITEM 6 and INODE_REF (6, 12, 6) `..`; super root_dir_objectid = 6 (`btrfs-progs:common/root-tree-utils.c:49`); DIR_ITEM (6, 84, hash("default")),
  location (5, ROOT_ITEM 132, offset 0xFFFFFFFFFFFFFFFF), type DIR, **no DIR_INDEX** (`btrfs-progs:kernel-shared/dir-item.c:183`);
  INODE_REF (5, 12, 6) name `default` index 0 (`btrfs-progs:mkfs/main.c:235-260`).

## base: mkfs.btrfs defaults, one device

Command: `mkfs.btrfs dev1`, every device the same size. Advertised minimum per device 114294784 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. Metadata dup, data single (`btrfs-progs:mkfs/common.h:41-45`, `btrfs-progs:mkfs/main.c:1933`). Data is the temporary single chunk.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| DATA | single | 13631488 | 8388608 | 8388608 | dev1@13631488 |
| SYSTEM | dup | 22020096 | 8388608 | 8388608 | dev1@22020096, dev1@30408704 |
| METADATA | dup | 30408704 | 33554432 | 33554432 | dev1@38797312, dev1@72351744 |

At 1 GiB (a convenient fixture size; device length 1073741824):

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| DATA | single | 13631488 | 8388608 | 8388608 | dev1@13631488 |
| SYSTEM | dup | 22020096 | 8388608 | 8388608 | dev1@22020096, dev1@30408704 |
| METADATA | dup | 30408704 | 53673984 | 53673984 | dev1@38797312, dev1@92471296 |

## base: mkfs.btrfs defaults, two devices

Command: `mkfs.btrfs dev1 dev2`, every device the same size. Advertised minimum per device 72351744 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. Metadata raid1, data single (on device 1 only).

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| DATA | single | 12451840 | 7208960 | 7208960 | dev1@12451840 |
| SYSTEM | raid1 | 19660800 | 8388608 | 8388608 | dev1@19660800, dev2@1048576 |
| METADATA | raid1 | 28049408 | 33554432 | 33554432 | dev1@28049408, dev2@9437184 |

## base: mkfs.btrfs -m single -d single, one device

Command: `mkfs.btrfs -m single -d single dev1`, every device the same size. Advertised minimum per device 47185920 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); no super copy 1 at this size (device below 64 MiB + 4 KiB). Nothing is created or removed; the three temporary chunks remain; SYSTEM has sub_stripes 0 (above).

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | single | 1048576 | 4194304 | 4194304 | dev1@1048576 |
| METADATA | single | 5242880 | 4718592 | 4718592 | dev1@5242880 |
| DATA | single | 9961472 | 4718592 | 4718592 | dev1@9961472 |

## base: mkfs.btrfs -m single -d single, two devices

Command: `mkfs.btrfs -m single -d single dev1 dev2`, every device the same size. Advertised minimum per device 47185920 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); no super copy 1 at this size (device below 64 MiB + 4 KiB). Device 2 has a device item and no chunk (no stripe names it).

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | single | 1048576 | 4194304 | 4194304 | dev1@1048576 |
| METADATA | single | 5242880 | 4718592 | 4718592 | dev1@5242880 |
| DATA | single | 9961472 | 4718592 | 4718592 | dev1@9961472 |

## base: mkfs.btrfs -m dup -d dup, one device

Command: `mkfs.btrfs -m dup -d dup dev1`, every device the same size. Advertised minimum per device 240123904 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. 

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | dup | 22020096 | 8388608 | 8388608 | dev1@22020096, dev1@30408704 |
| METADATA | dup | 30408704 | 33554432 | 33554432 | dev1@38797312, dev1@72351744 |
| DATA | dup | 63963136 | 67108864 | 67108864 | dev1@105906176, dev1@173015040 |

## base: mkfs.btrfs -m raid0 -d raid0, one device

Command: `mkfs.btrfs -m raid0 -d raid0 dev1`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. raid0 with num_stripes 1.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid0 | 22020096 | 8388608 | 8388608 | dev1@22020096 |
| METADATA | raid0 | 30408704 | 33554432 | 33554432 | dev1@30408704 |
| DATA | raid0 | 63963136 | 67108864 | 67108864 | dev1@63963136 |

## base: mkfs.btrfs -m raid0 -d raid0, two devices

Command: `mkfs.btrfs -m raid0 -d raid0 dev1 dev2`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. 

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid0 | 22020096 | 16777216 | 8388608 | dev1@22020096, dev2@1048576 |
| METADATA | raid0 | 38797312 | 67108864 | 33554432 | dev1@30408704, dev2@9437184 |
| DATA | raid0 | 105906176 | 134217728 | 67108864 | dev1@63963136, dev2@42991616 |

## base: mkfs.btrfs -m raid1 -d raid1, two devices

Command: `mkfs.btrfs -m raid1 -d raid1 dev1 dev2`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. 

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid1 | 22020096 | 8388608 | 8388608 | dev1@22020096, dev2@1048576 |
| METADATA | raid1 | 30408704 | 33554432 | 33554432 | dev1@30408704, dev2@9437184 |
| DATA | raid1 | 63963136 | 67108864 | 67108864 | dev1@63963136, dev2@42991616 |

## base: mkfs.btrfs -m raid1 -d raid1, three devices

Command: `mkfs.btrfs -m raid1 -d raid1 dev1 dev2 dev3`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. All chunks on devid 2 and 3; devid 1 holds no chunk after cleanup (predicted from list order). Pairs that differ between chunks need later allocation by the kernel.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid1 | 22020096 | 8388608 | 8388608 | dev2@1048576, dev3@1048576 |
| METADATA | raid1 | 30408704 | 33554432 | 33554432 | dev2@9437184, dev3@9437184 |
| DATA | raid1 | 63963136 | 67108864 | 67108864 | dev2@42991616, dev3@42991616 |

## base: mkfs.btrfs -m raid1c3 -d raid1c3, three devices

Command: `mkfs.btrfs -m raid1c3 -d raid1c3 dev1 dev2 dev3`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. incompat RAID1C34.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid1c3 | 22020096 | 8388608 | 8388608 | dev1@22020096, dev2@1048576, dev3@1048576 |
| METADATA | raid1c3 | 30408704 | 33554432 | 33554432 | dev1@30408704, dev2@9437184, dev3@9437184 |
| DATA | raid1c3 | 63963136 | 67108864 | 67108864 | dev1@63963136, dev2@42991616, dev3@42991616 |

## base: mkfs.btrfs -m raid1c4 -d raid1c4, four devices

Command: `mkfs.btrfs -m raid1c4 -d raid1c4 dev1 dev2 dev3 dev4`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. incompat RAID1C34.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid1c4 | 22020096 | 8388608 | 8388608 | dev1@22020096, dev2@1048576, dev3@1048576, dev4@1048576 |
| METADATA | raid1c4 | 30408704 | 33554432 | 33554432 | dev1@30408704, dev2@9437184, dev3@9437184, dev4@9437184 |
| DATA | raid1c4 | 63963136 | 67108864 | 67108864 | dev1@63963136, dev2@42991616, dev3@42991616, dev4@42991616 |

## base: mkfs.btrfs -m raid10 -d raid10, two devices

Command: `mkfs.btrfs -m raid10 -d raid10 dev1 dev2`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. One mirror pair (sub_stripes 2, num_stripes 2).

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid10 | 22020096 | 8388608 | 8388608 | dev1@22020096, dev2@1048576 |
| METADATA | raid10 | 30408704 | 33554432 | 33554432 | dev1@30408704, dev2@9437184 |
| DATA | raid10 | 63963136 | 67108864 | 67108864 | dev1@63963136, dev2@42991616 |

## base: mkfs.btrfs -m raid10 -d raid10, four devices

Command: `mkfs.btrfs -m raid10 -d raid10 dev1 dev2 dev3 dev4`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. 

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid10 | 22020096 | 16777216 | 8388608 | dev1@22020096, dev2@1048576, dev3@1048576, dev4@1048576 |
| METADATA | raid10 | 38797312 | 67108864 | 33554432 | dev1@30408704, dev2@9437184, dev3@9437184, dev4@9437184 |
| DATA | raid10 | 105906176 | 134217728 | 67108864 | dev1@63963136, dev2@42991616, dev3@42991616, dev4@42991616 |

## base: mkfs.btrfs -m raid5 -d raid5, two devices

Command: `mkfs.btrfs -m raid5 -d raid5 dev1 dev2`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. One data stripe per full stripe; incompat RAID56; warnings only.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid5 | 22020096 | 8388608 | 8388608 | dev1@22020096, dev2@1048576 |
| METADATA | raid5 | 30408704 | 33554432 | 33554432 | dev1@30408704, dev2@9437184 |
| DATA | raid5 | 63963136 | 67108864 | 67108864 | dev1@63963136, dev2@42991616 |

## base: mkfs.btrfs -m raid5 -d raid5, three devices

Command: `mkfs.btrfs -m raid5 -d raid5 dev1 dev2 dev3`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. incompat RAID56. No discard of free space for RAID5/6 metadata.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid5 | 22020096 | 16777216 | 8388608 | dev1@22020096, dev2@1048576, dev3@1048576 |
| METADATA | raid5 | 38797312 | 67108864 | 33554432 | dev1@30408704, dev2@9437184, dev3@9437184 |
| DATA | raid5 | 105906176 | 134217728 | 67108864 | dev1@63963136, dev2@42991616, dev3@42991616 |

## base: mkfs.btrfs -m raid6 -d raid6, three devices

Command: `mkfs.btrfs -m raid6 -d raid6 dev1 dev2 dev3`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. One data stripe; incompat RAID56.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid6 | 22020096 | 8388608 | 8388608 | dev1@22020096, dev2@1048576, dev3@1048576 |
| METADATA | raid6 | 30408704 | 33554432 | 33554432 | dev1@30408704, dev2@9437184, dev3@9437184 |
| DATA | raid6 | 63963136 | 67108864 | 67108864 | dev1@63963136, dev2@42991616, dev3@42991616 |

## base: mkfs.btrfs -m raid6 -d raid6, four devices

Command: `mkfs.btrfs -m raid6 -d raid6 dev1 dev2 dev3 dev4`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. incompat RAID56.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid6 | 22020096 | 16777216 | 8388608 | dev1@22020096, dev2@1048576, dev3@1048576, dev4@1048576 |
| METADATA | raid6 | 38797312 | 67108864 | 33554432 | dev1@30408704, dev2@9437184, dev3@9437184, dev4@9437184 |
| DATA | raid6 | 105906176 | 134217728 | 67108864 | dev1@63963136, dev2@42991616, dev3@42991616, dev4@42991616 |

## base: mkfs.btrfs -m raid1 -d raid0, two devices

Command: `mkfs.btrfs -m raid1 -d raid0 dev1 dev2`, every device the same size. Advertised minimum per device 131072000 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); copy 1 (64 MiB) present. Different profiles per type.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid1 | 22020096 | 8388608 | 8388608 | dev1@22020096, dev2@1048576 |
| METADATA | raid1 | 30408704 | 33554432 | 33554432 | dev1@30408704, dev2@9437184 |
| DATA | raid0 | 63963136 | 134217728 | 67108864 | dev1@63963136, dev2@42991616 |

## base: mkfs.btrfs --mixed, one device

Command: `mkfs.btrfs -M dev1`, every device the same size. Advertised minimum per device 16777216 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); chunks allocate at that size (simulation); no super copy 1 at this size (device below 64 MiB + 4 KiB). Data and metadata single, nodesize = sectorsize 4096, two DATA|METADATA chunks at this size: the temporary one and a second one that the allocator adds (below). incompat MIXED_GROUPS.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | single | 1048576 | 4194304 | 4194304 | dev1@1048576 |
| DATA|METADATA | single | 5242880 | 1638400 | 1638400 | dev1@5242880 |
| DATA|METADATA | single | 6881280 | 1638400 | 1638400 | dev1@6881280 |

This layout was seen on a run of the pinned release (mkfs.btrfs v7.3 built from the tag; the build reports EXPERIMENTAL, not zoned; 16777216-byte image).
Why two: before a block is reserved for the fs tree or the csum tree, `btrfs-progs:kernel-shared/extent-tree.c:2375 btrfs_reserve_extent` asks for the block size
plus 2 MiB, and `btrfs-progs:kernel-shared/extent-tree.c:1719 btrfs_try_chunk_alloc` adds a chunk when used + pinned + reserved + that reaches 70 % of the
space's total. 70 % of one 1638400-byte chunk is less than 2 MiB, so a second chunk is added; with two chunks the request fits. Neither is removed at the end:
both have the requested profile. From the same rule, a much larger device needs only the first chunk (length 10 % of the device, at most 32 MiB); the size
where the second stops appearing was not run.

## base: mkfs.btrfs --mixed -m dup -d dup, one device

Command: `mkfs.btrfs -M -m dup -d dup dev1`, every device the same size. Advertised minimum per device 16777216 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); smallest size at which every chunk can be allocated (simulation): 164626432 bytes; copy 1 (64 MiB) present. At the advertised minimum mkfs fails: a mixed dup chunk needs two 64 MiB stripes.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | dup | 13631488 | 8388608 | 8388608 | dev1@13631488, dev1@22020096 |
| DATA|METADATA | dup | 22020096 | 67108864 | 67108864 | dev1@30408704, dev1@97517568 |

## base: mkfs.btrfs --mixed -m raid1 -d raid1, two devices

Command: `mkfs.btrfs -M -m raid1 -d raid1 dev1 dev2`, every device the same size. Advertised minimum per device 16777216 bytes (`btrfs-progs:mkfs/common.c:826 btrfs_min_dev_size`, `btrfs-progs:mkfs/main.c:2140`); smallest size at which every chunk can be allocated (simulation): 89128960 bytes; copy 1 (64 MiB) present. Same 64 MiB floor per stripe.

| type | profile | logical | length | per-stripe length | stripes (device@byte) |
|---|---|---|---|---|---|
| SYSTEM | raid1 | 13631488 | 8388608 | 8388608 | dev1@13631488, dev2@1048576 |
| DATA|METADATA | raid1 | 22020096 | 67108864 | 67108864 | dev1@22020096, dev2@9437184 |

## mkfs.btrfs:-d

- `btrfs-progs:common/parse-utils.c:304 parse_bg_profile`: names of the profile table, case-insensitive (`single` adds no bit); unknown: `unknown data profile`, exit 1. A repeated `-d` ORs the bits (no check seen here).
- Default: single (one or several devices) (`btrfs-progs:mkfs/common.h:41,44`).
- Refusals: profile needing more devices than given (`btrfs-progs:common/utils.c:305 test_num_disk_vs_raid`, minimums: single, dup, raid0 1; raid1, raid10, raid5 2; raid1c3, raid6 3; raid1c4 4; `btrfs-progs:kernel-shared/volumes.c:280 btrfs_bg_flags_for_device_num`).
- Silent or warned, not refused: dup on several devices (warning); raid5 on 2 and raid6 on 3 (warning); raid5/6 at all (warning, `btrfs-progs:mkfs/main.c:1971`); metadata less redundant than data (warning, `btrfs-progs:mkfs/main.c:2246`).
- Zoned with unsupported profiles is refused (`btrfs-progs:mkfs/main.c:2179`); zoned volumes are held out of scope.

## mkfs.btrfs:-m

- As -d (`btrfs-progs:mkfs/main.c:1643`). Default: dup on one device, raid1 on several (`btrfs-progs:mkfs/common.h:42,45`); no rotational-device exception in v7.3 (`ssd` only feeds a warning and a message, `btrfs-progs:mkfs/main.c:1913`, `btrfs-progs:mkfs/main.c:2584`).
- Also sets the SYSTEM profile. `single` means no new SYSTEM/METADATA chunk (common: order of writes).

## mkfs.btrfs:-M

- `btrfs-progs:mkfs/main.c:1926-1962`: also reached by `-O mixed-bg`. Data and metadata default to single. If either of -d/-m is given, both must resolve to the same bits, else `with mixed block groups data and metadata profiles must be the same`; so `-M -m dup` alone is refused.
- nodesize defaults to the sector size; an explicit `-n` different from it: `illegal nodesize ... for mixed block group` (`btrfs-progs:common/fsfeatures.c:661 btrfs_check_nodesize`).
- remap-tree and zoned are refused with mixed (experimental / out of scope).
- Sets incompat MIXED_GROUPS; minimum size 2*(4 MiB + nodesize*1024) (`btrfs-progs:mkfs/common.c:877`), ignoring the profile.

## mkfs.btrfs:-b

- `btrfs-progs:mkfs/main.c:1711`: rounded down to the sector size (`btrfs-progs:mkfs/main.c:2061`); below the minimum: `size N is too small to make a usable filesystem` (`btrfs-progs:mkfs/main.c:2132`); larger than the device: `is smaller than requested size` (`btrfs-progs:mkfs/main.c:2239`). Applies to each device (`btrfs-progs:common/device-utils.c:249 btrfs_prepare_device`), and turns off zeroing of the device end (`btrfs-progs:mkfs/main.c:1713`). Fs size = sum of the per-device sizes; the image file is not truncated.
- With --rootdir a regular file smaller than the estimate is enlarged to it (`btrfs-progs:mkfs/main.c:2111`).

## mkfs.btrfs:-n

- Default max(sectorsize, 16384) (`btrfs-progs:mkfs/main.c:1794`); mixed: sectorsize.
- Refused: < max(sectorsize, 4096), > 65536, not a multiple of sectorsize (`btrfs-progs:common/fsfeatures.c:661`). This check does not require a power of two (e.g. 12288); whether a later step refuses such a value: **unobserved** (`btrfs-progs:kernel-shared/disk-io.c:1809 btrfs_check_super` checks alignment to 4096).
- Written to super nodesize and the unused leafsize (`btrfs-progs:mkfs/common.c:492`). incompat BIG_METADATA is set for every node size (`btrfs-progs:mkfs/main.c:2055`).
- Changes the advertised minimum only with mixed. Tree block logical addresses are multiples of the node size in the initial layout.

## mkfs.btrfs:-s

- Default 4096 whatever the host page size (`btrfs-progs:mkfs/main.c:1787`). Power of two, 4096..65536 (`btrfs-progs:common/fsfeatures.c:633 btrfs_check_sectorsize`); a size the running kernel does not support only warns. The build host mounts 4096 only (rules section 4).
- Also used as stripesize (`btrfs-progs:mkfs/main.c:1797`), dev item io_align/io_width/sector_size and chunk sector_size.

## mkfs.btrfs:-O

- `btrfs-progs:common/fsfeatures.c:365 parse_one_fs_feature`: comma list, `^name` clears; unknown: `unrecognized filesystem feature`. Table `btrfs-progs:common/fsfeatures.c:108 mkfs_features`; normal build names: mixed-bg, quota, extref, raid56, skinny-metadata, no-holes, fst/free-space-tree, raid1c34, zoned (BTRFS_ZONED builds), bgt/block-group-tree, squota, list-all (prints and exits). extent-tree-v2, rst, remap-tree exist only in experimental builds.
- On by default: extref, skinny-metadata, no-holes, free-space-tree, block-group-tree.

## mkfs.btrfs:-O mixed-bg

- Same as -M (`btrfs-progs:mkfs/main.c:1926`).

## mkfs.btrfs:-O extref

- Default on. `^extref`: a name that no longer fits the INODE_REF item fails with EMLINK instead of going to INODE_EXTREF (`btrfs-progs:kernel-shared/inode-item.c:57 btrfs_insert_inode_ref`), which matters for --rootdir with many hard links.

## mkfs.btrfs:-O no-holes

- Default on. `^no-holes` also drops block-group-tree with a warning (`btrfs-progs:mkfs/main.c:2021`). Hole items written by --rootdir belong to the file unit.

## mkfs.btrfs:-O free-space-tree

- Default on (also `fst`). `^free-space-tree` drops block-group-tree with a warning (`btrfs-progs:mkfs/main.c:2021`), leaves no tree 10 and super cache_generation = -1 as written by `make_btrfs` (`btrfs-progs:mkfs/common.c:497-503`); the final value after open and commit: **unobserved**.

## mkfs.btrfs:-O block-group-tree

- Default on (also `bgt`). `^bgt`: no tree 11; block group items live in the extent tree (`btrfs-progs:mkfs/common.c:436`, `btrfs-progs:mkfs/common.c:540`). `bgt` without no-holes or free-space-tree: warned and dropped.

## mkfs.btrfs:-O raid56

- Only sets the incompat bit (also set automatically by a raid5/6 profile, `btrfs-progs:mkfs/main.c:1971`). raid1c34 likewise (`btrfs-progs:mkfs/main.c:1977`).

## mkfs.btrfs:-O quota and squota

- `btrfs-progs:mkfs/main.c:2542` creates the quota tree after cleanup (`btrfs-progs:mkfs/main.c:963 setup_quota_root`); squota sets incompat SIMPLE_QUOTA. Not needed to list or read files.

## mkfs.btrfs:--rootdir

- One device only (`btrfs-progs:mkfs/main.c:1805`); `--shrink`, `--reflink`, `--subvol`, `--inode-flags`, `--compress` are refused without it (`btrfs-progs:mkfs/main.c:1810-1847`); refused with zoned. The device may be a non-existent file (created, size from the estimate or -b; only the first 1 MiB zeroed then enlarged, `btrfs-progs:mkfs/main.c:517`, `btrfs-progs:mkfs/main.c:2072-2130`; size estimate `btrfs-progs:mkfs/rootdir.c:2301 btrfs_mkfs_size_dir`).
- Filled after the chunk setup, before cleanup (`btrfs-progs:mkfs/main.c:2465`). Walk order: `nftw` (host readdir order, pre-order), sorted only in reproducible mode (`btrfs-progs:mkfs/rootdir.c:2225`); it decides inode numbers (from 257) and DIR_INDEX offsets (from 2, `btrfs-progs:kernel-shared/inode.c:42 btrfs_find_free_dir_index`).
- Each name (`btrfs-progs:kernel-shared/inode.c:221 btrfs_add_link`): INODE_REF (ino, 12, parent) {index, name}, DIR_ITEM (parent, 84, crc32c seed ~1 of name; `btrfs-progs:kernel-shared/ctree.h:893`) and DIR_INDEX (parent, 96, index), location (ino, INODE_ITEM, 0), dir_item transid = the transaction, data_len 0; parent size += 2*name_len; child nlink += 1 (`btrfs-progs:kernel-shared/dir-item.c:135`). Names are the host's raw bytes; no encoding check.
- Hash collision in one directory: both records appended in one DIR_ITEM, separate DIR_INDEX items (`btrfs-progs:kernel-shared/dir-item.c:55 insert_with_overflow`).
- Type byte from the source mode: file, dir, symlink, char, block, FIFO, socket (`btrfs-progs:mkfs/rootdir.c:1708 ftype_to_btrfs_type`).
- Root directory of the fs tree takes mode, owner, times and xattrs of the source directory, nlink 1 (`btrfs-progs:mkfs/rootdir.c:1894-1940 ftw_add_inode`); size grows from the links. Other directories have nlink 1. Inode otime 0, nsec 0 for all times; rdev written 0, so device nodes lose their numbers (`btrfs-progs:mkfs/rootdir.c:276 stat_to_inode_item`; rootdir.c has no other rdev setter).
- Hard links: files with st_nlink > 1 seen again in the same subvolume add a name to the same inode (`btrfs-progs:mkfs/rootdir.c:1945-1990`); names of one parent pack into one INODE_REF item, other parents get their own item; overflow goes to INODE_EXTREF keyed by the extref hash of (parent, name) (`btrfs-progs:kernel-shared/inode-item.c:339`). A link count coming from outside the tree is not copied (nlink = names inside).
- Compression with --compress sets the LZO/ZSTD incompat bit (`btrfs-progs:mkfs/rootdir.c:900`). File data forms belong to the file unit.

## mkfs.btrfs:--subvol

- `btrfs-progs:mkfs/main.c:1234 parse_subvolume`: `TYPE:SUBDIR` with TYPE rw (default), ro, default, default-ro; an unrecognised prefix is taken as part of the path. At most one default (`default subvolume can only be specified once`). Paths are relative to --rootdir, must exist, be directories and be distinct (`btrfs-progs:mkfs/rootdir.c:1403 btrfs_mkfs_validate_subvols`). A path naming the rootdir itself is never matched by the walk (level 0 returns before the subvolume test, `btrfs-progs:mkfs/rootdir.c:1894`): silently no subvolume (hypothesis).
- Ids 256, 257, ... in walk order (`btrfs-progs:mkfs/rootdir.c:160`, `btrfs-progs:mkfs/rootdir.c:1761 ftw_add_subvol`). New tree: inode 256 with `..` ref, root item with random uuid, times, flags RDONLY for ro (`btrfs-progs:common/root-tree-utils.c:72 btrfs_make_subvolume`); uuid tree gets an entry (`btrfs-progs:common/root-tree-utils.c:439`). The top inode takes the source directory's stat and xattrs, nlink 1.
- In the parent (`btrfs-progs:common/root-tree-utils.c:136 btrfs_link_subvolume`): DIR_ITEM and DIR_INDEX with location (subvol id, ROOT_ITEM, offset 0, as found by `btrfs-progs:kernel-shared/root-tree.c:67`), type DIR; parent size += 2*name_len; **no INODE_REF**. Root tree: ROOT_BACKREF (child, 144, parent) and ROOT_REF (parent, 156, child) with dirid, sequence = dir index, name.
- Nested subvolumes work the same way (the walk stacks them). Hard links do not cross subvolumes: each side gets its own inode (`btrfs-progs:mkfs/rootdir.c:1945`).

## mkfs.btrfs:--subvol default

- After the walk the root tree `default` DIR_ITEM location is rewritten to (subvol id, ROOT_ITEM, offset 0) and incompat DEFAULT_SUBVOL is set (`btrfs-progs:mkfs/rootdir.c:2124 set_default_subvolume`). The INODE_REF (5, 12, 6) `default` is left naming tree 5.

## mkfs.btrfs: other guards

- No device: usage. A block device or file with an existing filesystem needs -f; a mounted one is refused (`btrfs-progs:mkfs/common.c:1131 test_dev_for_mkfs`, `:1175`). Each device below the minimum: `is too small to make a usable filesystem` (`btrfs-progs:mkfs/main.c:2140`). Duplicate device arguments are skipped with an error message (`btrfs-progs:mkfs/main.c:2374`).
- `-L` at most 255 bytes; `-U` must parse and, with several devices, be unique; `--device-uuid` only meaningful for one device (`btrfs-progs:mkfs/main.c:1858-1893`). `--checksum` selects crc32c (default), xxhash, sha256, blake2 (`btrfs-progs:mkfs/main.c:1761`). `-K` skips discard. `-R` is deprecated and feeds the same feature set.

## older writers

Stubs name older mkfs.btrfs behaviour (chunk below 1 MiB before 4.15; sub_stripes 0 on non-RAID10 before 5.4; empty single chunks left behind): **unobserved**, no older btrfs-progs source was traced. v7.3 itself never allocates below 1 MiB (`btrfs-progs:kernel-shared/volumes.c:748`), writes sub_stripes from the profile table for chunks it allocates, leaves 0 in the surviving `make_btrfs` SYSTEM chunk (hypothesis, above), and keeps empty chunks of the requested profile (only mismatching temporaries are removed).
