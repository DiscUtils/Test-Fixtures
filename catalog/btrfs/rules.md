# Rules for `btrfs` records

**Version:** 2, 2026-12-28; version 1 was frozen 2026-12-27 after the pilot (SI-132). **Record format:** version 6. **Changes:** 1: the scope answers, the defaults of section 4 and the rulings of section 7. 2: two answers of the user before the audit (volumes with unlike leaf and node sizes; `btrfs-convert`).

The record, its vocabulary, placement and the general rulings are in `.claude/skills/_shared/record-format.md`, at the version
above. This file holds only what is specific to `btrfs`. A rule marked (user, date) is a user decision and is not reopened by a
worker, reviewer or settler.

## 0. Run facts

- Sources: `linux` v7.3 and `btrfs-progs` v7.3 under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>`. Authority: `linux`
  (fs/btrfs), class `reference-implementation`; the format documentation (btrfs-progs `Documentation/dev/On-disk-format.rst`) describes
  it and does not overrule it.
- `winbtrfs` v1.10 and `ntfs2btrfs` 20260810 are pinned only for the forms that these writers alone make (`traces/winbtrfs.md`,
  `traces/ntfs2btrfs.md`); they decide nothing about the format.
- There is no specification: Linux decides what is valid (user, 2026-12-27), its driver and checker together as record-format section 8 says; the documentation does not overrule them.
- Cut-off: volumes of linux `v2.6.31` and later (user, 2026-12-27): v7.3 has no code for the extent records of v2.6.29 and v2.6.30.
- Areas (the `area` field) and the features they own:
  - `volume`: `BTRFS-SB` (super block, its copies, geometry, feature bits, backup roots).
  - `tree`: `BTRFS-TREE` (tree block header, leaves, nodes, levels, keys and item order, generations, the root tree).
  - `chunk`: `BTRFS-CHUNK` (the system chunk array of the super block, chunk items, logical to physical mapping, block group types, mixed groups, several profiles at once),
    `BTRFS-RAID` (each profile's stripe layout, copies, parity, degraded reads), `BTRFS-DEV` (device items, several devices,
    missing, stale, seed and replaced devices, the metadata UUID and the device fields of the super block).
  - `dir`: `BTRFS-DIR` (directory entry items by hash and by index, hash collisions, names, entry types, order),
    `BTRFS-LINK` (inode references, extended references, hard links, parent lookup).
  - `inode`: `BTRFS-INODE` (inode items, times, flags, special files, orphans), `BTRFS-SYMLINK`, `BTRFS-XATTR` (attributes, ACLs,
    properties).
  - `file`: `BTRFS-FILE` (inline, regular and preallocated extents, holes with and without items, shared and partly used extents),
    `BTRFS-COMP` (compressed extents per algorithm, their framing), `BTRFS-VERITY`.
  - `subvol`: `BTRFS-SUBVOL` (root items, root references, default subvolume, read-only, snapshots, deleted subvolumes, UUID tree).
  - `csum`: `BTRFS-CSUM` (checksum types, the checksum tree, files without checksums, mismatches).
  - `log`: `BTRFS-LOG` (log trees and their replay).
  - `space`: `BTRFS-SPACE` (extent tree, block group items, free space cache and tree, quota items): only as far as a volume with
    them must still open (section 1).
  Invariant areas: `BTRFS-INV-<FEATURE>` with the same feature names. Cross-area owners: the checksum of a tree block belongs to
  `BTRFS-CSUM`; a key's order in a leaf belongs to `BTRFS-TREE`; the entry of a subvolume in a directory belongs to
  `BTRFS-SUBVOL`; which copy or stripe is read belongs to `BTRFS-RAID`, that its checksum decides belongs to `BTRFS-CSUM`.
- Audit wave limit: 3 whole-catalog waves, plus one targeted wave on what each fix round touched (corpus-audit).

## 1. Scope

The default scope is conventions section 7, and the goal and its limit are at the top of the conventions.

What is valid (record-format section 8): the programs decide, that is the Linux driver and its checker together (user, 2026-12-27).

Starting scope (user, 2026-12-27):

- In: trees, files, subvolumes and snapshots, compression, checksum types, each RAID layout with a few simple files, missing
  devices, log replay.
- Out: send streams; balance and other operations as cases; RAID layouts multiplied by file cases.
- Components, not combinations: file, directory, inode and subvolume forms are cases once, on a single-device volume; a RAID layout
  is a case with a few simple files. A pair is a case only when a reader that gets both parts right alone can get the pair wrong.

Settled after the pilot (user, 2026-12-27, SI-132):

- Out: features that a v7.3 kernel mounts only with `CONFIG_BTRFS_EXPERIMENTAL` (extent tree v2, raid stripe tree, remap tree); one rule says that an
  unknown feature bit is refused. Zoned volumes: out, a known gap. Volumes of linux before v2.6.31: out.
- Structures only a writer needs: one valid case and one rule for each, no more. They are the extent tree with the block group items, device extents, the free
  space tree and the old free space cache, quota items, the UUID tree, balance and relocation items, device statistics, the old inode cache. A
  second rule on such a structure, or on an accounting field elsewhere, is dropped.
- Sector sizes: 4 KiB everywhere, and one volume with 64 KiB sectors, observed on the arm64 kernel with 64 KiB pages.
- In: verity (2 cases, 1 rule); volumes made by `btrfs-convert` (two cases, BTRFS-VAL-EXTENT-013 and BTRFS-VAL-TREE-010, which are enough (user, 2026-12-28): the layout it leaves, nothing on the source filesystem's content); forms that only
  WinBtrfs or ntfs2btrfs write, where a reader mistake can be named (section 2).
- Damage in a RAID layout: one case for each way of recovering (a copy, RAID5 parity, RAID6 parity), the layouts as its variants, each variant with its own disk.
- The five cases of a set with a device that does not belong (BTRFS-VAL-DEVICE-004, BTRFS-VAL-DEVICE-005, BTRFS-VAL-DEVICE-006, BTRFS-VAL-DEVICE-007, BTRFS-VAL-DEVICE-019) stay; no further ones.

## 2. Writers

Record-format section 9. The entries are `writers` in `catalog/btrfs/sources.json`.

- Common writers: `WinBtrfs` (driver and formatter), `ntfs2btrfs`. Forms that only they write are built by a field edit. Those that the Linux driver
  and checker both accept are cases; those that either refuses or calls an error are rules (user, 2026-12-27) (`traces/winbtrfs.md`, `traces/ntfs2btrfs.md`).
- Reference writers: `btrfs driver`, `mkfs.btrfs`, `btrfstune`, `btrfs-convert`, `btrfs check` (when it repairs).
- Reference reader: `btrfs driver reader`.
- Debugging tools of this format (never writers; build methods): `btrfs-corrupt-block`, `btrfs-map-logical`,
  `btrfs inspect-internal`, `btrfs-image`.

## 3. Checker and verdict mapping

Record-format sections 7 and 10. From the sources, and from the trial runs of the pilot (`traces/pilot-runs.md`).

- Checker: `btrfs check`. Phase 2 runs, with every device of the set present (or the missing one left out, for a missing-device case):
  1. `btrfs check --readonly --check-data-csum <dev>`; 2. when that is not 0, on a copy of all devices `btrfs check --repair --force
  <dev>` with `y` on its input; 3. run 1 again on that copy. The exit code of run 2 decides nothing.

| Verdict | `btrfs check` result |
|---|---|
| clean | run 1 exits 0 |
| fixed | run 1 not 0, run 3 exits 0 |
| problem left | run 3 not 0, with its closing `found ... error(s) found` line |
| aborted | a run ends without its closing `found` line (cannot open the file system, a crash, a refused prompt) |

- Edges: a data checksum that does not match is reported and never repaired by `btrfs check` (problem left); each copy is read, so one
  bad copy beside a good one is reported too, for data; for metadata one good copy hides the bad one. On RAID5 and RAID6 a bad data sector is
  named and run 1 still exits 0: clean, `no-change`, the message quoted. A RAID6 tree block that needs a rebuild is not read: aborted. Damage of the super block or of the
  chunk tree has its own tools (`btrfs rescue`), which are not the checker.
- The log: the log trees (super block `log_root`). The reader replays them at every mount without `rescue=nologreplay`, `ro`
  included; a replay by the reader counts as a write. The checker does not replay: run 1 reads the log, `--repair` throws it away. A log
  that replays normally is `reads-as-valid`.
- The reader's open step and read: `btrfs device scan` of all images of the set, then `mount -t btrfs -o ro,subvolid=5[,degraded]`
  and directory listing, file reads in 4 KiB blocks (a longer read of a RAID5 range that cannot be rebuilt returns zeros and no error on v7.3), `stat`, `readlink`, `getfattr`, `lsattr`. A missing device needs `degraded`; a case says so in
  `reader_parameters`. Offline: `btrfs inspect-internal dump-super`, `dump-tree`.
- Authority and reference reader: one and the same (linux fs/btrfs). Known disagreements: none; where the format documentation
  differs from the driver, `notes` say so.

## 4. Key mapping and build host

- Option keys: `<tool>:<option>` for mkfs.btrfs, btrfstune, btrfs-convert, btrfs check and the `btrfs` subcommands; a feature or
  profile name is a value of its option key (`mkfs.btrfs:-O` with `no-holes`). Mount options: `mount:<option>`. Rows of
  `catalog/btrfs/keys.tsv`.
- Standard build host: the corpus build VM, `vm-run.sh --kernel 7.3-btrfs` (Linux v7.3 with `CONFIG_BTRFS_FS=y`, without `CONFIG_BTRFS_EXPERIMENTAL`), btrfs-progs v7.3
  (a normal, not experimental build), 4 KiB pages. It mounts 4 KiB sectors only.
- Defaults when a record does not say otherwise: every device is 1 GiB; one device; the defaults of `mkfs.btrfs` v7.3 (user, 2026-12-27).
- A record whose counts or thresholds depend on the node size fixes it: `mkfs.btrfs -n 16384`, in `options` and `requires` (user, 2026-12-27).
- Closed-writer base dumps: none.

## 5. Reference kinds

Record-format section 5. The closed list of references a field edit may use to locate an allocator-placed structure:

- the super block (byte 65536 of a device) and super block copy 1 or 2; an entry of the system chunk array; backup root n
- the root block of tree T; the tree block at level l, index n, of tree T
- the item of key (objectid, type, offset) of tree T: its item header, or its data
- the inode item, inode reference, directory item or directory index item of path P in subvolume S; the attribute A of path P
- the file extent item of path P that covers file offset O; the data of that extent; its checksum entry
- the chunk item that covers logical address L; stripe n of that chunk; the device item of device n
- copy n of the block at logical address L; the parity (P or Q) of the full stripe that holds L
- the root item or root reference of subvolume S; the log root tree; the log tree of subvolume S

Locators: `catalog/btrfs/locators.tsv`. A logical address becomes (device, byte) through the chunk map. An edit of a block that has
copies names the copy, or says `all copies`. Edit values: little-endian integers written as numbers with the field width of the
struct list; byte strings as hex; fills as `fill <byte> <length>`. Checksums: a tree block and a super block carry their own (first 32
bytes), a data sector has its entry in the checksum tree; each edit says `recompute` or `leave-stale`. Expressions of named fields of
the base are allowed for derived offsets. No metadata is ever compressed; file data is stored uncompressed unless asked for.

## 6. Objects and granularity

Record-format section 11.

- Objects: volume (super block, its copies, system chunk array); tree block (header, leaf, node); chunk map (chunk and device
  items); RAID layout; device set; directory; inode reference; inode; symlink; extended attribute; file data; compressed extent;
  subvolume; checksum; log; space accounting.
- Granularity: one case per on-disk form that changes how a reader interprets the structure (an item layout, an extent type, a
  profile's mapping, a threshold). A checksum type is one case each with one small volume; every other case uses crc32c. A value the
  reader does not branch on (node size, stripe count within a profile) is a variant, not a case.

## 7. Format-specific rulings

All of 2026-12-27, by the user (SI-132).

- **Missing device.** Where the data can still be had, reading it is the right answer: the files that copies or parity cover, and an error for exactly
  the lost data. That Linux refuses the mount without `degraded` is a choice of its mount and no form of the disk: no case or rule rests on it, and
  the record has `degraded` in `reader_parameters`. A sprout without its seed stays refused.
- **Devices that do not belong.** `logical_effect` states the content only. The order in which images are given, and the messages, are no part of a record.
- **Where the listing starts.** At the top level (subvolume 5), every subvolume a folder. The default subvolume is a value of the volume, not the root of
  the listing; Linux is run with `subvolid=5`.
- **Reader test.** A rule stays only when a program that only reads can meet the break: it reads something wrong, reads outside a structure, or must stop at a
  value it does not know. A break that only the driver's own check refuses, or that only a writer meets, is no rule; the one rule for each writers' structure (section 1) is the exception. Of
  two rules that catch the same mistake one stays.
- **Encryption bit** of the entry type (BTRFS-VAL-DIR-007): one case, no more.
- **A tree block across a stripe boundary**: a rule for striped chunks (BTRFS-VAL-TREE-010). `btrfs-convert` before v4.2 made such blocks in single and DUP
  chunks, where they change nothing.
- **Unlike leaf and node sizes** (`mkfs.btrfs -l`, about 2009 to 2014): a damage rule (BTRFS-INV-SB-011), though an old Linux wrote such volumes: Linux v7.3
  refuses them, and Linux decides (user, 2026-12-28).
- **Interrupted replace**: made by stopping a real, slowed-down replace; a field edit only where that cannot reach the state.

## 8. Scoped view keys

Written by `make-designs.py registry` from `REGISTRY` in the plug-in's phase2.py; do not edit by hand. The disk's own values are the tally's
facts (`facts.md`).

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `btrfs:statx_attributes` | Entry: statx stx_attributes (masked by stx_attributes_mask) | named | list of STATX_ATTR_* names, lowercase | reader |
| `btrfs:blocks` | Entry: statx stx_blocks (inode.c btrfs_getattr: nbytes rounded up to sectors); pairs with the fact btrfs:inode.nbytes | number | 512-byte units | reader |
| `btrfs:blksize` | Entry: statx stx_blksize | number | bytes | reader |
| `btrfs:rdev` | Entry: statx rdev major and minor, for a device node; null otherwise; pairs with the facts btrfs:inode.major and minor | number | [major, minor] | reader |
| `btrfs:flags` | Entry: FS_IOC_GETFLAGS (ioctl.c btrfs_inode_flags_to_fsflags); file and dir only; pairs with the fact btrfs:inode.flags | named | list of FS_*_FL names without prefix and suffix, lowercase; unknown_0x<bit> | reader |
| `btrfs:generation` | Entry: FS_IOC_GETVERSION (the inode's generation); file and dir only | number | u32 | reader |
| `btrfs:xflags` | Entry: FS_IOC_FSGETXATTR fsx_xflags; file and dir only | named | list of FS_XFLAG_* names, lowercase | reader |
| `btrfs:projid` | Entry: FS_IOC_FSGETXATTR fsx_projid, always 0 | number | u32 | reader |
| `btrfs:fsx_extsize` | Entry: FS_IOC_FSGETXATTR fsx_extsize, always 0 | number | bytes | reader |
| `btrfs:fsx_nextents` | Entry: FS_IOC_FSGETXATTR fsx_nextents, always 0 | number | count | reader |
| `btrfs:fsx_cowextsize` | Entry: FS_IOC_FSGETXATTR fsx_cowextsize, always 0 | number | bytes | reader |
| `btrfs:fiemap` | Entry: FS_IOC_FIEMAP of the data; file only. `physical` is a logical address of the volume, not a byte of a device; the driver joins neighbours; pairs with the facts btrfs:ext.* | object | list of {logical, physical, length} in bytes with flags (FIEMAP_EXTENT_* names, lowercase) | reader |
| `btrfs:tree` | Entry: ioctl BTRFS_IOC_INO_LOOKUP: the subvolume that the object lies in; file and dir only; pairs with the fact btrfs:inode.tree | number | tree id | reader |
| `btrfs:label_error` | Volume: the error that ioctl FS_IOC_GETFSLABEL ends with, only when it does | named | errno name | reader |
| `btrfs:statfs_bsize` | Volume: statfs f_bsize; pairs with the fact btrfs:super.sectorsize | number | bytes | reader |
| `btrfs:statfs_frsize` | Volume: statfs f_frsize | number | bytes | reader |
| `btrfs:statfs_blocks` | Volume: statfs f_blocks (super.c btrfs_statfs: total_bytes of the super block over the copies that data has) | number | blocks | reader |
| `btrfs:statfs_bfree` | Volume: statfs f_bfree, estimated | number | blocks | reader |
| `btrfs:statfs_bavail` | Volume: statfs f_bavail, estimated | number | blocks | reader |
| `btrfs:statfs_files` | Volume: statfs f_files, always 0 | number | count | reader |
| `btrfs:statfs_ffree` | Volume: statfs f_ffree, always 0 | number | count | reader |
| `btrfs:statfs_namemax` | Volume: statfs f_namemax | number | bytes | reader |
| `btrfs:statfs_flags` | Volume: statfs f_flag of the read-only view mount | named | list of ST_* names, lowercase | reader |
| `btrfs:mount_options` | Volume: the superblock options /proc/self/mountinfo shows for the view mount (super.c btrfs_show_options) | named | list of option words as the driver prints them | reader |
| `btrfs:fs_info` | Volume: ioctl BTRFS_IOC_FS_INFO; pairs with the facts btrfs:super.* of these names | object | {max_id, num_devices, nodesize, sectorsize, csum_type, generation, metadata_uuid} | reader |
| `btrfs:features` | Volume: ioctl BTRFS_IOC_GET_FEATURES: the feature words of the super block in memory; pairs with the facts btrfs:super.compat, compat_ro and incompat | object | {compat, compat_ro, incompat}, hex | reader |
