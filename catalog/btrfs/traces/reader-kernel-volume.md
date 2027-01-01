# Reader trace: Linux v7.3 up to a finished mount (volume)

`L:` = `linux:fs/btrfs/`. Read from code, nothing run. Chunk map, scan, devices, degraded and mapping: `reader-kernel-chunk.md`
(sections "order of a mount", "check: scan and device registration", "check: duplicate and stale device", "check: device extents and
block groups", "check: mount options device= and degraded"). Errors below are what `open_ctree` or the helper returns.

## check: which super block is read [BTRFS-SB]

- Scan and mount read only copy 0 (byte 65536) `L:volumes.c:1508 btrfs_scan_one_device`, `L:disk-io.c:3376 open_ctree` (from the device with the highest generation, `L:volumes.c:1262 open_fs_devices`). Copies 1 (64 MiB) and 2 (256 GiB) are never consulted: not as a fallback, not by generation, whatever their fsid. No rescue option changes that.
- `L:volumes.c:1366 btrfs_read_disk_super`: the device must be larger than offset + 4096, magic `_BHRfS_M` and `bytenr` == the copy's offset, else -EINVAL (not a volume). So a wiped or wrong-`bytenr` primary refuses, even with good copies.
- In the same function, if `label[0] != 0 && label[255] != 0`, byte `label[255]` is set to 0 in the buffer before anyone uses it.

## check: super checksum [BTRFS-SB BTRFS-CSUM]

Order in `L:disk-io.c:3376 open_ctree`:

- `csum_type` not crc32c/xxhash/sha256/blake2b: "unsupported checksum algorithm", -EINVAL.
- `L:disk-io.c:156 btrfs_check_super_csum` over bytes 32-4095: "superblock checksum mismatch", -EINVAL (`L:disk-io.c:3439`). No rescue option skips it (`ignoremetacsums` is tree blocks only, `L:disk-io.c:370`); no fallback.
- **256-byte label (no NUL in the field):** the zeroing above happens before this check, on the same buffer, so by the code the computed checksum differs from the stored one and the mount is refused with "superblock checksum mismatch". This contradicts "Linux shows the first 255 bytes"; Phase 2 must observe it.

## check: btrfs_validate_super [BTRFS-SB]

`L:disk-io.c:2399`, called at mount with mirror 0. All checks run; any failure gives "superblock contains fatal errors", -EINVAL. In order:

| Check | Message | Outcome |
|---|---|---|
| magic `_BHRfS_M` | "no valid FS found" | refuse |
| `flags` within WRITTEN (bit 0), RELOC (1), ERROR (2), SEEDING (32), METADUMP (33), METADUMP_V2 (34) `L:disk-io.c:54` | "unrecognized or unsupported super flag" | refuse; with `rescue=ignoresuperflags` info, goes on |
| `root_level`, `chunk_root_level`, `log_root_level` < 8 | "... level too big" | refuse |
| `sectorsize` power of two, 4096..65536 | "invalid sectorsize" | refuse |
| `sectorsize` supported for the page size (`btrfs_supported_blocksize`) | "sectorsize %u not yet supported for page size" | refuse |
| `nodesize` power of two, >= sectorsize, <= 65536 | "invalid nodesize" | refuse |
| `__unused_leafsize` == `nodesize` | "invalid leafsize" | refuse |
| `root`, `chunk_root`, `log_root` aligned to sectorsize | "... block unaligned" | refuse |
| `fsid` == fsid of the device group (skipped with temp_fsid) | "superblock fsid doesn't match" | refuse |
| metadata uuid (`fsid`, or `metadata_uuid` with METADATA_UUID) == group's | "metadata_uuid doesn't match" | refuse |
| `dev_item.fsid` == metadata uuid | "dev_item UUID does not match" | refuse |
| BLOCK_GROUP_TREE needs FREE_SPACE_TREE_VALID and NO_HOLES | "block-group-tree feature requires ..." | refuse |
| `bytes_used` >= 6 * nodesize | "bytes_used is too small" | refuse |
| `stripesize` power of two | "invalid stripesize" | refuse |
| `num_devices` != 0 (> 2^31 only warns) | "number of devices is 0" | refuse |
| `bytenr` == 65536 | "super offset mismatch" | refuse |
| system chunk array: size <= 2048 and >= key + chunk, only CHUNK_ITEM keys, SYSTEM type, chunk valid `L:disk-io.c:2311` | "system chunk array ..." | refuse (-EUCLEAN) |
| `generation` < `chunk_root_generation`, or < `cache_generation` (not -1) | "suspicious: ..." | warn only |

- After it: `root` == 0 refuses "invalid superblock tree root bytenr", -EINVAL (`L:disk-io.c:3466`). `csum_type` and incompat bits are not rechecked here.
- `chunk_root_generation` lower than `generation` is normal: the chunk root is read with `chunk_root_generation` and `chunk_root_level` as parent check, the root tree with `generation` and `root_level` (`L:disk-io.c:2669 load_important_roots`). A header generation or level that differs from the pointer fails that read.

## check: super flags [BTRFS-SB]

- ERROR (bit 2): `fs_error = -EUCLEAN`; the mount goes on, reads work `L:disk-io.c:3472`.
- SEEDING: the device is not writable `L:volumes.c:690`; `ro` mount works.
- METADUMP, METADUMP_V2: accepted, no effect on the open checks.
- CHANGING_FSID (35), CHANGING_FSID_V2 (36), CHANGING_BG_TREE (38), CHANGING_DATA_CSUM (39), CHANGING_META_CSUM (40): not supported, refused by the table above (`rescue=ignoresuperflags` overrides). CHANGING_FSID_V2 is also refused at scan with -EAGAIN, which no option overrides `L:volumes.c:804 device_list_add`.

## check: feature bits, ro and rw [BTRFS-SB]

`L:disk-io.c:3207 btrfs_check_features` (mount and ro-to-rw remount); supported masks `L:fs.h:303`.

| Condition | ro mount | rw mount |
|---|---|---|
| unknown incompat bit (in a non-experimental build also EXTENT_TREE_V2, RAID_STRIPE_TREE, REMAP_TREE) | refuse -EINVAL "unknown incompat features" | same |
| unknown `compat_ro` bit (known: FREE_SPACE_TREE, FREE_SPACE_TREE_VALID, VERITY, BLOCK_GROUP_TREE) | mounts; block group items not read | refuse |
| unknown `compat_ro` bit and `log_root != 0` | refuse unless `rescue=nologreplay` | refuse |
| any `compat_flags` bit | not examined | not examined |
| MIXED_GROUPS with nodesize != sectorsize | refuse | refuse |
| BLOCK_GROUP_TREE without NO_HOLES, or free space tree option off | refuse | refuse |
| sectorsize != page size and v1 space cache option set | refuse | refuse (the option is normally replaced by the free space tree first, `L:super.c:729 btrfs_set_free_space_cache_settings`) |

- MIXED_BACKREF is ORed in always; BIG_METADATA when nodesize > page; no mount check reads either on disk. SIMPLE_QUOTA changes only quota loading. DEFAULT_SUBVOL has no mount check.
- Mount options against FREE_SPACE_TREE: turning it off is refused "cannot disable free-space-tree" `L:super.c:678 btrfs_check_options`.

## option: rescue= [BTRFS-SB]

- `usebackuproot`, `nologreplay`, `ignorebadroots`, `ignoredatacsums`, `ignoremetacsums`, `ignoresuperflags`, `all` (all six) `L:super.c:585 btrfs_parse_param`. Each needs `ro`, else refused `L:super.c:678`. Any of them forbids transactions (-EROFS) `L:disk-io.c:3472`.
- `ignorebadroots`: unreadable global roots, block group root, device tree, data reloc, UUID tree are tolerated. `ignoredatacsums`: csum tree not loaded `L:disk-io.c:2093`.
- None helps a bad primary super or a bad chunk root.

## check: order of trees [BTRFS-SB BTRFS-TREE]

1. System chunk array, chunk root, chunk tree (`L:disk-io.c:3562`-`3595`; `L:volumes.c:8108`).
2. Root tree from `root` (`L:disk-io.c:2698 init_tree_roots`), then `L:disk-io.c:2184 btrfs_read_roots`: all extent roots, csum roots, free space tree roots (only with FREE_SPACE_TREE) `L:disk-io.c:2078`; block group tree (only with BLOCK_GROUP_TREE); device tree; data reloc tree; quota tree (any failure ignored); UUID tree (absent is fine, unreadable refuses).
3. Missing extent, csum, free space, block group, device or data reloc root refuses, unless `ignorebadroots`.
4. Device items and extents checks, balance item, device stats, dev replace, block groups, qgroup config, log replay (`log_root != 0`, not with `nologreplay`; runs on `ro` too), fs tree (id 5; unreadable refuses) `L:disk-io.c:3630`-`3765`.
5. `ro` mount returns here. Orphan cleanup, relocation recovery, free space tree rebuild, balance and replace resume run only for rw `L:disk-io.c:3063 btrfs_start_pre_rw_mount`.
6. With no `subvol`/`subvolid` option, the "default" dir item of root-tree directory `root_dir_objectid` picks the subvolume; item absent gives id 5 `L:super.c:911 get_default_subvol_objectid`.

## option: rescue=usebackuproot (backup roots) [BTRFS-SB]

- Without a failure the option does nothing. Without the option, the first failure in step 2 refuses `L:disk-io.c:2698`.
- "Failure" = root tree read (bytenr, generation, level), its free objectid scan, or any root in `btrfs_read_roots`. Chunk tree, fs tree, block group and later failures do not trigger backups.
- Newest slot = the slot whose `tree_root_gen` equals `super.generation`; none: -EINVAL, mount fails `L:disk-io.c:1602`, `L:disk-io.c:1725 read_backup_root`. The array is a ring of 4, so the newest slot can be any index.
- Up to 3 older slots are tried. From a slot only tree root, its generation and level, `bytes_used`, `total_bytes`, `num_devices` replace super fields; chunk root does not. `log_root` is zeroed (the log is dropped).
- Because the newest slot is found again from the overwritten generation, the order when several fail is n-1, n-3, n-2 (from code arithmetic).
- Without the option the backup array is not validated.

## check: sizes and geometry [BTRFS-SB]

- `total_bytes` below the sum of the device items' `total_bytes` of writable devices: refuse -EINVAL "super_total_bytes ... mismatch" `L:volumes.c:8219`.
- A device item `total_bytes` above the block device size: refuse "device total_bytes should be at most" `L:volumes.c:7958`. A device or image larger than `total_bytes` is fine (shrunk filesystem).
- `num_devices` differing from the DEV_ITEM count: warn, goes on `L:volumes.c:8108 btrfs_read_chunk_tree`.
- statfs: blocks = super `total_bytes` / profile factor; free = that minus block group `used` `L:super.c:1720 btrfs_statfs`.
- 64 KiB sectorsize: mounts where the page size is 64 KiB; on 4 KiB pages only an experimental build takes it; larger than the page only in an experimental build (preflight facts (g)).

## operation: label ioctl [BTRFS-SB]

- FS_IOC_GETFSLABEL returns the bytes up to the first NUL (stale bytes after it are not shown) `L:ioctl.c:4078 btrfs_ioctl_get_fslabel`. Its 256-byte clamp is not reached from disk (see "super checksum").
- FS_IOC_SETFSLABEL: needs CAP_SYS_ADMIN, more than 255 bytes is -EINVAL, a `ro` mount gives -EROFS `L:ioctl.c:4102`. No UTF-8 check.

## check: extent tree and block group items at a ro mount [BTRFS-SPACE]

- Root: extent root required (step 3). Items are read from the block group tree with BLOCK_GROUP_TREE, else from extent tree 2 `L:block-group.c:1080`.
- `L:block-group.c:2663 btrfs_read_block_groups`: reads only block group items; extent items and back references are not walked. The tree checker still checks every item of each leaf it reads (so a bad extent item sharing such a leaf refuses).
- Chunk and block group mismatch refuses `L:block-group.c:2447`. Dummy block groups (no items read) with no root or unknown compat_ro `L:block-group.c:2663`; `ignorebadroots` falls back to them on error `L:block-group.c:2778`.
- Extent items are needed only for allocation, delete and some ioctls; file reads do not use them.

## check: free space tree at a ro mount [BTRFS-SPACE]

- Only the root is read (`L:disk-io.c:2078`). Info, extent and bitmap items are loaded at block group caching, which is allocation-driven `L:block-group.c:892 caching_thread`; a `ro` mount does not reach it. Damaged items then mark the block group errored; they do not affect reads.
- FREE_SPACE_TREE without FREE_SPACE_TREE_VALID: ignored at `ro`; rebuilt at rw `L:disk-io.c:3063`.

## check: free space cache v1 at a ro mount [BTRFS-SPACE]

- Option chosen when `cache_generation != 0` and no free space tree `L:super.c:729`, `L:free-space-cache.c:4150`. `cache_generation != generation` marks caches to be cleared (in memory) `L:block-group.c:2663`.
- The cache files (nameless inodes in the root tree, located by FREE_SPACE header items) are read only at caching `L:free-space-cache.c:989`; not by a `ro` mount. A bad cache is warned and rebuilt, never refuses `L:free-space-cache.c:1057`.

## check: quota tree [BTRFS-SPACE]

- Unreadable or absent quota root: quota silently off `L:disk-io.c:2184`.
- `L:qgroup.c:420 btrfs_read_qgroup_config`: no status item = off; status version != 1: "old qgroup version, quota disabled", mount goes on; status generation != fs generation: marked inconsistent (not for simple quota); RESCAN flag only initialises in memory at `ro`; a relation naming a missing qgroup is warned and ignored. Counts and limits are not verified. A search or allocation error refuses (`L:disk-io.c:3740`).

## check: balance item and relocation trees [BTRFS-SPACE]

- `L:volumes.c:5158 btrfs_recover_balance`: looks up (BALANCE, TEMPORARY_ITEM, 0) in the root tree; absent is fine. Present: the three argument blocks are loaded and the balance is held paused; nothing is written at `ro`. A search error refuses the mount. No tree-checker rule for the item body.
- Relocation trees (TREE_RELOC root items) are processed only by `btrfs_recover_relocation`, rw only `L:relocation.c:5620`, `L:disk-io.c:3063`. A `ro` mount reads the subvolume trees as they are. Data reloc tree: loaded as a root (step 2).
- Root tree keys are checked by the tree checker when the leaf is read (`L:tree-checker.c:505 check_root_key`).

## check: device statistics [BTRFS-SPACE]

- `L:volumes.c:8279 btrfs_device_init_dev_stats`: per device (seeds too), (DEV_STATS, PERSISTENT_ITEM, devid) in the device tree. Absent: all five zero. Item shorter than five u64: missing ones zero. Non-zero values are logged, no effect on reads. A search error refuses the mount; skipped when there is no device tree (`ignorebadroots`).

## check: old inode cache [BTRFS-SPACE]

- v7.3 has no code that loads or removes the inode cache. Its inode objectid (FREE_INO) is accepted by the tree checker `L:tree-checker.c:455`; it has no directory entry, so listing and file reads are unaffected. The mount options history and progs `rescue clear-ino-cache` are not traced here: unobserved.
