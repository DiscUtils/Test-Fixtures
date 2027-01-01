# Trace: ext4 driver, quota (linux v7.3)

Sources: `linux` = `linux/v7.3`, `e2fsprogs` = `e2fsprogs/v1.47.4`. Pointer form `[source:]path:line symbol`; `fs/ext4/x.c` means `linux:fs/ext4/x.c`.
Marks: `traced` = followed in code; `assumed` = not followed (reason given); `unobserved` = runtime/config, for Phase 2.
Scope note: this tool is the kernel. The quota files, quota inodes and the superblock fields exist before the kernel touches them: they come from
mke2fs / tune2fs / e2fsck (other trace units). Where a base layout needs the starting state, the e2fsprogs code that writes it is pointed at
only for structure offsets (marked), not traced for usage values.
Kernel config assumed on: CONFIG_QUOTA, CONFIG_QFMT_V2 (fs/ext4/super.c:3696-3703: without them a rw mount of a quota/project-feature volume is refused) = `unobserved`.
Sources absent from the tree read: `include/linux/quotaops.h`, `include/linux/dqblk_v2.h` (included by quota_v2.c:9,14; Glob of `include/linux/{dqblk*,quota*}.h` returns only `quota.h`, `dqblk_qtree.h`): macros `sb_has_quota_*`, `DQUOT_*` flag values, `S_NOQUOTA` not read (named in summary).

## 0. Record to section map

| Record | Sections |
|---|---|
| EXT4-QUOTA-001, 004, 006, 019 | 3, 9, 10 (mke2fs side only pointed) |
| EXT4-QUOTA-001, 012, 013, 014 | 2, 4, 6.3, 6.4 |
| a removed case (3 builds), 022, 024, 025, 027, 034 | 3, 5, 6, 7, 12 |
| a removed case, 029 | 5.4, 6.5, 12 |
| a removed case, 031, 032, 4261 | 7, 6.2 |
| a removed case | 2, 4, 6, 12 |
| a removed case | 8.2 |
| a removed case | 8.3 |
| a removed case, 743 | 11 |
| EXT4-R-079 | 9.3 |
| base layouts 020, 022, 027, 028, 029 | 12 |

## 1. Mount options usrquota, grpquota, prjquota, quota, noquota

**Path.** param table `fs/ext4/super.c:1824-1828` (`grpquota`, `quota`, `noquota`, `usrquota`, `prjquota` flags) -> `ext4_mount_opts[]` rows `super.c:1954-1963`
(`quota` = QUOTA|USRQUOTA; `usrquota` = QUOTA|USRQUOTA; `grpquota` = QUOTA|GRPQUOTA; `prjquota` = QUOTA|PRJQUOTA; `noquota` clears all four, MOPT_CLEAR) ->
`ext4_check_quota_consistency` `super.c:2627-2739` -> bits live in `sbi->s_mount_opt`, consumed by `ext4_enable_quotas` `super.c:7297-7301` (`quota_mopt[]`).
Bit values `fs/ext4/ext4.h:1280-1287`. `traced`.

**Guards.**
| Condition | Result | Pointer |
|---|---|---|
| `prjquota` and project feature off | mount refused, -EINVAL "Project quota feature not enabled" | super.c:2643-2648 |
| `usrquota`/`grpquota` with no quota feature | accepted; "legacy quotas in quota files" (needs a visible file, section 4) | super.c:2638-2642 |
| quota already loaded (remount) and quota bits change | -EINVAL "Cannot change quota options when quota turned on" | super.c:2650-2655, 2728-2731 |
| a jquota file name set (usrjquota/grpjquota) and `usrquota`/`grpquota` also set for the same type | the plain bit is cleared for that type (not an error); for a type without a name it is an error: "old and new quota format mixing" -EINVAL | super.c:2697-2716, 2921-2933 |
| any quota option on a kernel without CONFIG_QUOTA | MOPT_NOSUPPORT, option ignored with message | super.c:1891-1895 |

**Effect on disk: none at parse.** The option only sets in-core bits. On a **quota-feature volume** the bits decide only whether limits are enforced:
`ext4_enable_quotas` always enables usage tracking for each type whose `s_*_quota_inum` is non-zero, and adds `DQUOT_LIMITS_ENABLED` only when the matching
`USRQUOTA/GRPQUOTA/PRJQUOTA` bit is set (`super.c:7304-7308`). `noquota` therefore does **not** turn tracking off on a feature volume (it only clears enforcement).
`prjquota` with `s_prj_quota_inum == 0` is silently skipped (`super.c:7305` `if (qf_inums[type])`), no refusal. `traced`.

**Defaults.** s_default_mount_opts is what mke2fs writes from `default_mntopts = acl,user_xattr` (`e2fsprogs:misc/mke2fs.conf.in:3`); no quota bit is a default. `traced` (profile) / `assumed` (mke2fs applies it unchanged).

**Parameter rules.** `quota` is user only (USRQUOTA bit), not group. `noquota` after `usrquota` on the same line wins by order of application (MOPT_CLEAR) `assumed` (order of `fsparam` processing in the VFS not read).

## 2. Journaled quota options usrjquota=, grpjquota=, jqfmt=

**Path.** `usrjquota` `super.c:1820`, `grpjquota` `1822`, `jqfmt` `1823` (enum `ext4_param_jqfmt` `super.c:1765-1768`: `vfsold`=QFMT_VFS_OLD, `vfsv0`=QFMT_VFS_V0, `vfsv1`=QFMT_VFS_V1) ->
`ext4_parse_param` `super.c:2232-2241` (`note_qf_name` `2088-2123`; an empty value calls `unnote_qf_name` `2128-2138`), `Opt_jqfmt` `super.c:2268-2271` ->
`ext4_check_quota_consistency` `super.c:2657-2689` -> `ext4_apply_quota_options` `super.c:2590-2622` -> `sbi->s_qf_names[type]`, `sbi->s_jquota_fmt`.

**Guards.**
| Condition | Result | Pointer |
|---|---|---|
| name contains `/` | -EINVAL "quotafile must be on filesystem root" | super.c:2098-2102 |
| empty name when naming | -EINVAL "Missing quota name" | super.c:2094-2097 |
| a different name already set for that type | -EINVAL "%s quota file already specified" | super.c:2103-2109, 2667-2670, 2736-2739 |
| **quota feature set** | the whole jquota name and jqfmt set is ignored with an info message; `ext4_apply_quota_options` returns at once, `s_qf_names` stay NULL, `s_jquota_fmt` stays 0 | super.c:2673-2678, 2684-2688, 2600-2601 |
| a name set, no `jqfmt` given and no `s_jquota_fmt` | -EINVAL "journaled quota format not specified" | super.c:2719-2723 |
| a name set together with `usrquota`/`grpquota` of the other type | -EINVAL "old and new quota format mixing" | super.c:2712-2717 |
| quota loaded and name or format changes | -EINVAL | super.c:2663-2666, 2682-2683 |
| `usrjquota=` or `grpjquota=` given a name (no feature) | `EXT4_MOUNT_QUOTA` set in apply (so `quotactl(Q_QUOTAON)` is allowed) | super.c:2609-2610, ext4_quota_on guard 7176-7177 |

**What the mount does with it: nothing on disk and no quota is turned on by the mount alone.** `ext4_fill_super` enables quotas only for the feature case
(`super.c:5719-5726`, `ext4_has_feature_quota(sb) && !sb_rdonly(sb)`). The only mount-time use of `s_qf_names` is `ext4_orphan_cleanup`: if the orphan list is
non-empty, it calls `ext4_quota_on_mount` for each named type (`fs/ext4/orphan.c:313-319, 440-452`, which loads `dquot_quota_on_mount` `fs/quota/dquot.c:2514-2531`
with format `s_jquota_fmt`), processes orphans, and **turns quotas off again** at the end (`orphan.c:496-504`, `dquot_quota_off`). The orphan list empty case returns first
(`orphan.c:392-395`). A quota that stays on after mount needs `quotactl(Q_QUOTAON)` by userspace (section 4); `jqfmt` does **not** constrain the format id userspace passes. `traced`.
`ext4_is_quota_journalled` (`ext4.h:3734-3740`) is true when the feature is set or a usr/grp name is set: this makes dquot writes go through the journal at once (section 5.3).

**Format consequences.** A volume mounted with the feature always loads **QFMT_VFS_V1** (`super.c:7306`); `jqfmt=vfsv0` and `vfsold` are never reached there.
The formats exist only for visible files on a volume without the quota feature: see 6.3, 6.4.

## 3. Quota feature, hidden quota inodes, enabling at mount

**Path.** `ext4_fill_super` `super.c:5719-5726` -> `ext4_enable_quotas` `super.c:7289-7322` -> `ext4_quota_enable` `super.c:7248-7286` ->
`ext4_check_quota_inum` `super.c:7234-7246` -> `ext4_iget(..., EXT4_IGET_SPECIAL)` -> `dquot_load_quota_inode` `fs/quota/dquot.c:2445-2457` ->
`vfs_setup_quota_inode` `dquot.c:2314-2359` -> `dquot_load_quota_sb` `dquot.c:2361-2438` -> `v2_check_quota_file`, `v2_read_file_info` `fs/quota/quota_v2.c:75-87, 90-194` -> `add_dquot_ref`.
Remount ro->rw: `super.c:6821-6853` (`dquot_resume` if suspended else `ext4_enable_quotas`); rw->ro: `dquot_suspend` `super.c:6731`. `traced`.

**Guards.**
| Condition | Result | Pointer |
|---|---|---|
| read-only mount | quotas not enabled, quota files never written | super.c:5721 |
| orphan cleanup on a ro mount with feature | quotas turned on temporarily if the orphan list is non-empty | orphan.c:425-438 |
| `s_usr_quota_inum` must be exactly 3; `s_grp_quota_inum` exactly 4; `s_prj_quota_inum` >= 11 (`EXT4_GOOD_OLD_FIRST_INO`) | else ext4_error "Bad quota inum", -EUCLEN, mount fails | super.c:7234-7246, 7264-7268; ext4.h:315-316, 323 |
| inum 0 for a type | type skipped; `ext4_quota_enable` itself would return -EPERM | super.c:7261-7262, 7305 |
| iget of the inode fails | "Bad quota inode", mount fails (err propagates to `failed_mount8`) | super.c:7270-7275, 7309-7318, 5722-5724 |
| not a regular file | -EACCES | dquot.c:2321-2322 |
| bad inode | -EUCLEAN | dquot.c:2319-2320 |
| `IS_ENCRYPTED(inode)` | -EINVAL | dquot.c:2339-2340 |
| type already loaded | -EBUSY | dquot.c:2325-2326, 2392-2395 |
| `sb->s_user_ns != init_user_ns` | -EINVAL | dquot.c:2383-2386 |
| format id unknown | -ESRCH | dquot.c:2374-2376 |
| `check_quota_file`: magic differs from `{0xd9c01f11, 0xd9c01927, 0xd9c03f14}[type]` or header version > 1 | -EINVAL | quota_v2.c:83-85; fs/quota/quotaio_v2.h:15-25; dquot.c:2409-2410 |
| **format V1 required: header version must be exactly 1** (a version-0 file passes the check but fails here) | -EINVAL, mount fails | quota_v2.c:108-112 |
| `dqi_blocks << 10 > i_size` | -EUCLEAN, mount fails | quota_v2.c:164-170 |
| `dqi_free_blk` not 0 and (<= 1 or >= dqi_blocks) | -EUCLEAN | quota_v2.c:171-176 |
| `dqi_free_entry` not 0 and (<= 1 or >= dqi_blocks) | -EUCLEAN | quota_v2.c:177-183 |
| quota inode marked in-core `S_NOQUOTA` (no accounting of the quota file itself) | always | super.c:7277-7278 |

**Reads/writes at mount.** `v2_read_file_info` reads header (8 bytes at 0) and info (24 bytes at 8, `V2_DQINFOOFF` `quotaio_v2.h:73`); it forces in-memory `dqi_flags = 0` (`quota_v2.c:145-146`), sets limit caps 2^63-1 for version 1 and `0xffffffff<<10` / `0xffffffff` for version 0 (`quota_v2.c:130-142`), entry size 72 (v1) or 48 (v0), qtree depth 4 (`include/linux/dqblk_qtree.h:47-56` with usable block size 1024, 256 refs per block). Nothing is written by the load. `add_dquot_ref` takes a dquot for every in-core non-NOQUOTA inode (`dquot.c:1029-1035` region, `traced` for the entry; body `assumed`); `dquot_acquire` (5.1) writes an entry only for an id that has none yet. `traced`.
**Idle mount + unmount leaves the quota file bytes unchanged** unless a dquot is acquired for an id with no entry, or usage changes, or limits/info change. `traced` from 5.1-5.4 (no unconditional write at `ext4_quota_off` for the feature case: `super.c:7338-7340`).

**Inode flags.** For the feature case the kernel does not touch IMMUTABLE/NOATIME on the quota inode (return at `super.c:7339-7340`); the IMMUTABLE flag on hidden inodes comes from e2fsprogs (`e2fsprogs:lib/support/quotaio.c:296-299`).

**Defaults.** Format is hard-coded V1 (`super.c:7306`); jqfmt and jquota names are irrelevant. `traced`.

## 4. Old-style quota (no feature): quotactl Q_QUOTAON / Q_QUOTAOFF, visible files

**Path (on).** userspace `quotactl(Q_QUOTAON, fmt, path)` -> `ext4_qctl_operations.quota_on` (selected when feature is off: `super.c:5505-5508, 1673-1682`) ->
`ext4_quota_on` `super.c:7171-7232` -> `dquot_quota_on` `dquot.c:2493-2507` -> `dquot_load_quota_inode` (as section 3, with `fmt` = the id userspace passed, `DQUOT_USAGE_ENABLED|DQUOT_LIMITS_ENABLED`) -> flags set `super.c:7214-7224`.
No `DQUOT_QUOTA_SYS_FILE` here, so `vfs_setup_quota_inode` sets `S_NOQUOTA` and `dquot_load_quota_sb` first does `sync_filesystem` + `invalidate_bdev` (`dquot.c:2345-2357, 2397-2406`).

**Guards.**
| Condition | Result | Pointer |
|---|---|---|
| `EXT4_MOUNT_QUOTA` not set (no `usrquota`/`grpquota`/`prjquota`/`quota`/jquota name) | -EINVAL | super.c:7176-7177 |
| file on another filesystem | -EXDEV | super.c:7179-7181; dquot.c:2499-2501 |
| file already a quota file (`S_NOQUOTA`) | -EBUSY | super.c:7183-7185 |
| name set (journaled) but file not directly under root | only a warning "Journaled quota will not work" (and `DQUOT_NOLIST_DIRTY` set) | super.c:7188-7194 |
| name not set | `DQUOT_NOLIST_DIRTY` cleared: dirty dquots go on a list and are written by sync (non-journalled) | super.c:7195-7201 |
| the quota file inode has `i_flags` IMMUTABLE or the sb is rdonly | `IS_RDONLY` only checks the sb flag | dquot.c:2323-2324 |
| after success | inode gets `EXT4_NOATIME_FL (0x80) | EXT4_IMMUTABLE_FL (0x10)` in `i_flags` in one 1-credit journal handle; on handle failure success is still returned; on a later error quota is switched off again | super.c:7214-7227; flag values ext4.h:485, 488 |
| `quotactl` for a filesystem with the quota feature | `ext4_qctl_operations` is **not** the table: `dquot_quotactl_sysfile_ops` has no `quota_on`; only `quota_enable`/`quota_disable` (limits only; accounting cannot be switched) | super.c:5505-5506; dquot.c:2534-2595, 2858-2867 |
| format of the file against the format id passed | `check_quota_file`: v1 `quota_v1.c:127-157` (old), v2 `quota_v2.c:75-87`; **then** `read_file_info` requires version 0 for QFMT_VFS_V0, 1 for QFMT_VFS_V1 | quota_v2.c:108-112 |

**Path (off).** `ext4_quota_off` `super.c:7324-7373`, also called at unmount (`ext4_put_super` `super.c:1316`, `ext4_quotas_off` `1189-1196`) and on failed mount (`super.c:5782`).
Without the feature and rw: IMMUTABLE and NOATIME cleared in `i_flags`, **mtime and ctime set to now** (`super.c:7346-7364`). If the fs was remounted ro first: flags are not cleared (`super.c:7346-7347`), the file stays IMMUTABLE|NOATIME on disk. `traced`.
With `DELALLOC`, `sync_filesystem` first (`super.c:7332-7333`).

**Not on at mount.** An image "taken while quota is on" needs `Q_QUOTAON` issued by userspace after mount (quota-tools `quotaon`, outside the writer set) and the image taken while mounted (or after a crash); the `usrjquota=` mount alone leaves quota off (section 2). `traced`.

**Journaled or not (old style).** With a usr/grp name: journaled (`ext4_mark_dquot_dirty` writes each dquot at once through a handle, `super.c:7126-7136`). With plain `usrquota`/`grpquota` and no name: dirty dquots are written by `dquot_writeback_dquots` from `ext4_sync_fs` (`super.c:6489-6492`) and at quota off; quota file blocks are still written through `ext4_quota_write` (journaled metadata if a journal exists). `traced`.

## 5. Per-dquot life: dqget, acquire, write, release, delete

Entry points: `dqget` `dquot.c:950-1021`, `dquot_acquire` `480-521`, `dquot_commit` `527-547`, `dquot_release` `553-579`, `dqput` `880-912`, `quota_release_workfn` `838-875`, `dquot_writeback_dquots` `708-762`; ext4 wrappers `super.c:7044-7136` open a handle (credits `ext4_jbd2.h:86-98`) around each.

### 5.1 Acquire (first reference to an id)
`dqget` -> `ext4_acquire_dquot` `super.c:7066-7084` -> `dquot_acquire`: `v2_read_dquot` -> `qtree_read_dquot` `quota_tree.c:719-778`. If no entry exists: `dq_off = 0`, `DQ_FAKE_B` set, dqb zeroed (`quota_tree.c:735-748`);
then **`commit_dqblk` runs at once** (`dquot.c:497-503`), i.e. `qtree_write_dquot` inserts a zero-usage entry into the tree (section 6.2), then writes the info block if dirty (`dquot.c:500-503`), all in one journal handle (`super.c:7071-7081`). So an id that merely owns an inode gets an entry (usage 0, then updated by the charge). `traced`.
Reading an existing entry also sets `DQ_FAKE_B` when all four limits are 0 (`quota_tree.c:768-772`). Guard: `dqget` returns -ESRCH when the type is not active (`dquot.c:958-966`); `__dquot_initialize` treats -ESRCH as "no dquot" (`dquot.c:1463-1470`).

### 5.2 Charge (dirty)
`dquot_alloc_inode` `dquot.c:1709-1750`, `__dquot_alloc_space` `1638-1703`, `dquot_free_inode` `1895-1926`, `__dquot_free_space` `1838-` (region), `__dquot_transfer` `1941-2076`; each ends in `mark_all_dquot_dirty` (`dquot.c:428-443`) -> `ext4_mark_dquot_dirty` `super.c:7126-7136`.
`inode_quota_active`: no accounting for `IS_NOQUOTA` inodes or when quota is off/suspended (`dquot.c:1397-1404`). `traced`.

### 5.3 Write timing
Journalled (feature set, or a usr/grp name set): `ext4_mark_dquot_dirty` marks and immediately calls `ext4_write_dquot` -> `dquot_commit` -> `qtree_write_dquot` (`super.c:7130-7132`; `quota_tree.c:439-476`): **every charge writes the dquot entry (entry bytes only: `dqi_entry_size` at `dq_off`) inside the operation's transaction**.
Hidden-inode feature volumes set `DQUOT_NOLIST_DIRTY` (`super.c:7303`) so dirtiness is a bit only (`dquot.c:409-410`). Non-journalled (old plain usrquota): written by sync / quota off (`dquot.c:708-762`). `traced`.
The info block (header fields `dqi_blocks`, `dqi_free_blk`, `dqi_free_entry`, grace) is written only when `DQF_INFO_DIRTY` is set: after block allocation/free (`mark_info_dirty` in `quota_tree.c:141, 161, 198, 239, 292`), at acquire/release (`dquot.c:500-503, 567-570`), at quota off (`dquot.c:2258-2259`), and by Q_SETINFO (section 7.2). `traced`.

### 5.4 Release and delete
Last `dqput` queues the dquot (`dquot.c:906-911`); `quota_release_workfn` writes it if dirty, then calls `release_dquot` (`dquot.c:859-868`) -> `ext4_release_dquot` `super.c:7086-7124` -> `dquot_release` -> `v2_release_dquot` -> `qtree_release_dquot` `quota_tree.c:783-789`:
**the entry is deleted iff `DQ_FAKE_B` is set and `dqb_curinodes | dqb_curspace == 0`** (all limits zero and no usage; reserved space is not counted). Same at unmount through `invalidate_dquots` (`dquot.c:599-651`) from `dquot_disable` (`dquot.c:2252-2253`). `DQ_FAKE_B` is cleared only when a limit is non-zero (`dquot.c:2759-2763`).
Consequences: an entry with zero usage and no limits does not survive a clean unmount; ids whose files are all removed lose their entry at last release. `traced`. (Old format v1 has no `release_dqblk`: `quota_v1.c:222-228`, entries are never deleted, an array indexed by id.)
`DQ_FAKE_B` entries with usage > 0 stay.

## 6. Quota file structure written by the kernel (fs/quota/quota_tree.c, quota_v2.c)

### 6.1 File geometry (version 0 and 1 share it)
- Tree block size is **always 1024 bytes** (`V2_DQBLKSIZE_BITS` 10, `quotaio_v2.h:74`; `dqi_usable_bs` `quota_v2.c:152-153`), independent of the filesystem block size. Depth 4 (`dqblk_qtree.h:47-56`). 256 refs per tree block.
- Block 0: `v2_disk_dqheader` (magic u32 LE, version u32 LE) at 0; `v2_disk_dqinfo` at 8: `dqi_bgrace` +0x8, `dqi_igrace` +0xC, `dqi_flags` +0x10, `dqi_blocks` +0x14, `dqi_free_blk` +0x18, `dqi_free_entry` +0x1C (`quotaio_v2.h:28-31, 64-73`). The kernel writes `dqi_flags = 0` always (`quota_v2.c:213`) and `dqi_bgrace/igrace` from memory.
- Block 1 (`QT_TREEOFF`, `quota_tree.h:24`): root. Tree blocks: 256 x u32 LE block numbers; index at level d = `(id / 256^(3-d)) % 256` (`quota_tree.c:32-40`).
- Data block: 16-byte header `qt_disk_dqdbheader` (`dqdh_next_free` +0, `dqdh_prev_free` +4, `dqdh_entries` u16 +8, `dqdh_pad1` u16 +0xA, `dqdh_pad2` u32 +0xC; `quota_tree.h:16-22`), entries from +16.
- Entry v1 (`v2r1_disk_dqblk`, 72 bytes, `quotaio_v2.h:50-61`): id +0, pad +4, ihardlimit +8, isoftlimit +0x10, curinodes +0x18, bhardlimit +0x20 (units of 1024), bsoftlimit +0x28, curspace +0x30 (bytes), btime +0x38, itime +0x40. 14 per block ((1024-16)/72).
- Entry v0 (`v2r0_disk_dqblk`, 48 bytes, `quotaio_v2.h:38-48`): id +0, ihardlimit +4, isoftlimit +8, curinodes +0xC, bhardlimit +0x10, bsoftlimit +0x14 (u32), curspace +0x18 (u64), btime +0x20, itime +0x28. 21 per block. Limits are 32-bit.
- Entry in a data block at `block*1024 + 16 + slot*entry_size` (`quota_tree.c:324-326`). `traced`.
- Escape of the all-zero entry: if the converted entry is all zero (id 0, no usage, no limits) the kernel stores `dqb_itime = 1` (`quota_v2.c:265-266, 319-320`); reading an entry equal to "all zero but itime 1" gives itime 0 (`quota_v2.c:243-246, 296-299`). An entry with a non-zero id is never "unused", so no escape. `dqb_pad` (v1) is written 0 (`quota_v2.c:318`). `dqdh_pad1/pad2` are written back as read (the kernel rewrites the whole 1024-byte block from its read copy: `quota_tree.c:318, 529`). `traced`.

### 6.2 Insert (new entry) algorithm (`qtree_write_dquot`, `dq_insert_tree`, `do_insert_tree`, `find_free_dqentry`)
1. Needs `dqi_blocks > 1` (root allocated) else -EIO (`quota_tree.c:422-426`); depth must be < 6 (`428-431`).
2. Walk from root: at each level, if the child ref is 0 take a block from `get_free_dqblk` (free list head `dqi_free_blk`, else append at `dqi_blocks` by writing a zero block and `dqi_blocks++`: `quota_tree.c:115-146`) and write the ref into the parent.
3. At depth 3 the leaf ref slot (`id % 256`) must be 0 ("Inserting already present quota entry" -EIO, `quota_tree.c:389-399`); then `find_free_dqentry` `259-332`: use the block named by `dqi_free_entry` (the head of the partly-filled list); if 0, take a new block and make it the head (`273-293`). **If the entry will make the block full (`dqdh_entries + 1 >= 14` v1, `>= 21` v0) the block is removed from the free-entry list first** (`295-302`, `remove_free_dqentry` `166-210`). `dqdh_entries++`, first all-zero slot in the block is used, block written (`303-323`).
4. Order of allocation: index blocks (depth 1, 2, 3) are allocated on the way down **before** the data block (`quota_tree.c:346-360, 400`). So for a new file with ids below 256: root 1 -> 2 -> 3 -> 4 -> data 5; `dqi_blocks` 6.
5. Which data block gets an id is decided by the free-entry list, not by the id (`quota_tree.c:273-281`); the id's slot in its leaf-index block points to that data block. A second id below 256 uses slot `id` in the same leaf-index block (blk 4 in the minimal tree). An id >= 256 differs at depth 2 (`(id/256)%256`): it allocates one new leaf-index block (next free block number), its entry goes into the same partly filled data block. `traced` (derivation of block numbers: from do_insert_tree order).
6. Journal credits: acquire reserves `DQUOT_INIT_ALLOC*(SINGLEDATA-3)+3+DQUOT_INIT_REWRITE` (`ext4_jbd2.h:92-94`); constants `QTREE_INIT_ALLOC 4`, `QTREE_INIT_REWRITE 2`, `QTREE_DEL_ALLOC 0`, `QTREE_DEL_REWRITE 6` (`dqblk_qtree.h:13-16`; the `DQUOT_*` macros that use them are in the unread `quotaops.h`/`quota.h`).

### 6.3 Version 0 files (visible, no feature)
Reached only through `quotactl(Q_QUOTAON, QFMT_VFS_V0)` (4). Same tree code; entry size 48; limits u32 (blocks in 1024 units); `dqi_max_spc_limit = 0xffffffff<<10`, `dqi_max_ino_limit = 0xffffffff` (`quota_v2.c:130-133`). **Limits above these are refused with -ERANGE, not capped**: `do_set_dqblk` `dquot.c:2685-2696`. Who writes the version-0 header: the kernel never creates a quota file or rewrites the 8-byte header: only the 24-byte info and blocks (`quota_v2.c:197-227`). The header (magic, version 0) comes from the creator (quotacheck, outside `writers`; e2fsprogs writes only version 1: `e2fsprogs:lib/support/quotaio_v2.c:309`, and its reader accepts 0 and 1: `quotaio_v2.c:229-231`, `unobserved` for 1.46.5 history). `traced`.

### 6.4 Old format (vfsold, QFMT_VFS_OLD)
`fs/quota/quota_v1.c`: no header, no tree: entry for id N at byte `N * sizeof(struct v1_disk_dqblk)` (`quotaio_v1.h:34`), 6 x u32 then two `unsigned long` times: **32 bytes on a 32-bit kernel, 40 on 64-bit** (`quotaio_v1.h:21-32`). Fields in order: bhardlimit, bsoftlimit, curblocks (1024 units), ihardlimit, isoftlimit, curinodes, btime, itime. The grace periods live in the id-0 entry's btime/itime (`quota_v1.c:89-95, 189-211`; read at `159-187`, default `MAX_*_TIME` 604800 if 0). Limit caps 32-bit (`quota_v1.c:177-178`). Entries are never deleted (no `release_dqblk`, `222-228`). `check_quota_file` arithmetic `quota_v1.c:127-157` refuses a file whose magic matches a v2 file of that type. Only user and group (`V2_INITQMAGICS` has 2 entries, `quota_v1.c:116-119`; project type would read past it, `unobserved`). `traced`.

### 6.5 Delete (qtree_delete_dquot) and free lists
`remove_tree` `quota_tree.c:544-604`, `free_dqentry` `479-541`. Data block: `dqdh_entries--`; if 0: `remove_free_dqentry` (block leaves the free-entry list) then `put_free_dqblk` (block pushed on `dqi_free_blk`: header `next_free = old dqi_free_blk`, `prev_free = 0`, `entries = 0`) (`506-514`). Else the slot is zeroed; if the block was full (`entries == in_blk-1`, 13 v1 / 20 v0) it is inserted at the head of the free-entry list via `insert_free_dqentry` (`213-244`: `next_free = old dqi_free_entry`, `prev_free = 0`, old head's `prev_free = blk`), else just written (`515-535`).
Then upward: the ref of that id in the leaf-index block is cleared (`583-585`); a tree block whose 256 refs are all zero is `put_free_dqblk`'d, **except the root** (`586-592`). The file is never truncated: `dqi_blocks` and `i_size` stay. `traced`.
Free-block chain after deleting the only entry of the minimal tree (blocks 2,3,4,5): pushed in the order 5, 4, 3, 2, so `dqi_free_blk = 2`, `2.next_free = 3`, `3.next_free = 4`, `4.next_free = 5`, `5.next_free = 0`; root block 1 stays with all refs zero. `traced` (derivation from remove_tree order).
`get_free_dqblk` reuses the head of `dqi_free_blk` before extending the file (`quota_tree.c:123-132`) and reads its header with range checks (`check_dquot_block_header` `92-112`).

## 7. Setting limits, usage and info through quotactl

### 7.1 Q_SETQUOTA (setquota -u, quota-tools, outside writer set)
`quotactl` -> `quota_setquota` `fs/quota/quota.c:287-310` -> `copy_from_if_dqblk` `261-285` (`dqb_bhardlimit/bsoftlimit` are **1024-byte units shifted left 10**: `qbtos` `177-180`; fields applied only per `dqb_valid` bits QIF_*) -> `dquot_set_dqblk` `dquot.c:2771-2787` -> `do_set_dqblk` `2678-2769`.
| Guard | Result | Pointer |
|---|---|---|
| `fieldmask` has bits outside space/limits/counts/timers | -EINVAL | dquot.c:2685-2686 |
| any given limit > `dqi_max_spc_limit` / `dqi_max_ino_limit` (bytes / counts; V1: 2^63-1, V0 and old: 32-bit caps) | -ERANGE | dquot.c:2688-2696; quota_v2.c:130-142 |
| type not active | -ESRCH from `dqget` | dquot.c:958-959 |
| block limit given in units that overflow the shift | silent wrap: `qbtos` has no check (units above 2^53-1 wrap) | quota.c:177-180 |
Effects: sets `dqb_*`; grace timers recomputed (`dquot.c:2741-2758`: block/inode timer cleared when usage <= soft limit or soft limit 0; else set to now + `dqi_bgrace/igrace` unless the caller supplied a timer); `DQ_FAKE_B` set or cleared by "all four limits zero" (`2759-2763`); then `mark_dquot_dirty` (journalled: written at once). A dquot with all limits zero and zero usage after this is deleted at release (5.4). `traced`.
**Limits are stored whether or not enforcement is enabled** (`do_set_dqblk` does not test `sb_has_quota_limits_enabled`); enforcement (`dquot_add_inodes` `dquot.c:1248-1291`, `dquot_add_space` `1293-1359`) skips limit checks when limits are off or `DQ_FAKE_B` is set. `traced`.
- a removed case: 2^63-1 inode limits pass the range check on a V1 file (equal to the cap, `>` is false). Block limit written as `v2_stoqb(m->dqb_bhardlimit)` (`quota_v2.c:313`): with `dqb_bhardlimit` input 2^53-1 (units) -> bytes 2^63-1024 -> stored 2^53-1. The in-memory type is signed 64-bit, so 2^63-1 itself is the maximum. `dqb_valid` must carry QIF_BLIMITS / QIF_ILIMITS. `traced`.
- a removed case "dqb_pad non-zero ... rewritten as 0": `v2r1_mem2diskdqb` sets `dqb_pad = 0` (`quota_v2.c:318`) but only on a rewrite of that entry; v0 entries have no pad.

### 7.2 Q_SETINFO (setquota -t / edquota -t)
`quota_setinfo` `quota.c:147-175` -> `dquot_set_dqinfo` `dquot.c:2825-2855`: sets `dqi_bgrace` / `dqi_igrace` (`QC_SPC_TIMER`, `QC_INO_TIMER`); the flags field accepts only `DQF_SETINFO_MASK` and ROOT_SQUASH only for the old format (`quota.c:159-165`; `dquot.c:2835-2839`); then `mark_info_dirty` and `write_info` -> `ext4_write_info` `super.c:7138-7152` -> `v2_write_file_info`: **rewrites the 24-byte info at file offset 8** (grace x2, flags 0, `dqi_blocks`, `dqi_free_blk`, `dqi_free_entry` from memory) in a 2-credit handle. Nothing else changes. Needs the type active (`-ESRCH`) and, on a feature volume, works through `dquot_quotactl_sysfile_ops.set_info` (`dquot.c:2863`). `traced`.
Kernel default grace when it reads a V2 file: whatever the file holds (`quota_v2.c:143-144`); e2fsprogs writes 604800 each (`e2fsprogs:lib/support/quotaio_v2.c:315-316`, `quotaio.h:95-96`).

### 7.3 Zero entry (a removed case)
An id-0 entry with zero limits and usage escapes itime=1 (6.1). It is produced by `dquot_acquire` committing a fresh dquot (5.1) and by Q_SETQUOTA zeroing; **it survives only while the dquot is referenced** (mounted image, crash image, or a held reference): at the last `dqput` or unmount `qtree_release_dquot` deletes it (5.4). A cleanly unmounted image does not contain it. `traced`.

## 8. What the driver charges to a dquot

### 8.1 Inodes
`ext4_new_inode`: owner/ids set, `i_projid` from parent if PROJINHERIT (9.3), `dquot_initialize` `fs/ext4/ialloc.c:1004`, then `dquot_alloc_inode` `ialloc.c:1316` (charge 1 inode; failure -EDQUOT unwinds `1364-1374`). Free: `dquot_free_inode` `ialloc.c:274-275`. Chown: `ext4_setattr` -> `dquot_transfer` `inode.c:6039-6062` (`__dquot_transfer` charges `inode_usage = ext4_get_inode_usage` = EA inode references + 1: `xattr.c:866-914`, `dquot.c:1957-1961`). Special inodes (`S_NOQUOTA`: quota files `super.c:7278`, EA inodes `xattr.c:459, 1523`) are never charged. `traced`.
### 8.2 Blocks, bigalloc
Allocation charges `dquot_alloc_block(inode, EXT4_C2B(sbi, ar->len))`: **whole clusters in blocks**, `mballoc.c:6271-6283`; delalloc reserves per cluster `inode.c:1627`; free `mballoc.c:6663`; xattr block `xattr.c:2064-2065`. So on a bigalloc volume `dqb_curspace` is a multiple of the cluster size for data of a new id; a write into an already allocated cluster charges nothing more (cluster reservation logic `inode.c` region, `assumed`). Block size in the charge: `dquot_alloc_block` multiplies by `i_blkbits` (`quotaops.h`, not in tree: `assumed`). a removed case needs bigalloc **and** extents (bigalloc requires extents: check `assumed`, e2fsprogs side). `traced` for the cluster unit, `assumed` for arithmetic.
### 8.3 EA inodes (a removed case)
Value larger than `EXT4_XATTR_SIZE(len) > blocksize - 56` (= `EXT4_XATTR_MIN_LARGE_EA_SIZE`: block - `EXT4_XATTR_LEN(3)` 20 - header 32 - 4; `xattr.h:90-91`) goes to an EA inode when the `ea_inode` feature is set (`xattr.c:2444-2447`; ibody/block first fails: value must be in_inode=1). Each reference charges the **referencing** inode: `ext4_xattr_inode_alloc_quota` = `dquot_alloc_inode(parent)` + `dquot_alloc_space_nodirty(parent, round_up_cluster(len))` (`xattr.c:926-937`), **even when the EA inode is shared** (`xattr.c:1589-1601`, "Account inode & space to quota even if sharing"). The EA inode itself: created, then its own charge undone and `S_NOQUOTA` set (`xattr.c:1516-1524`); reads of an existing one set `S_NOQUOTA` (`459-460`) except old Lustre inodes (`452-456`). Dedup is by the mbcache lookup on hash+value (`xattr.c:1595-1601`) = needs the same value bytes and the cache populated (`mb_cache_entry_create` `1617-1619`), same mount session `unobserved`. Names in `user.` need `user_xattr` (default mount option from the profile, `mke2fs.conf.in:3`). `traced`.

## 9. Project quota and project ids

### 9.1 Where the project id lives
`i_projid` is the last field of `struct ext4_inode` at **offset 0x9C (156), 4 bytes**; `i_extra_isize` at 0x80 (`ext4.h:844-852`); the field exists in an inode iff `EXT4_FITS_IN_INODE` = `156+4 <= 128 + i_extra_isize`, i.e. `i_extra_isize >= 32` (`ext4.h:869-874`).
Read: `ext4_iget` takes it only if the project feature is on, inode size > 128 and it fits (`inode.c:5425-5430`), else 0. Write: `ext4_do_update_inode` writes it only if inode size > 128 and it fits (`inode.c:4870-4872`); a non-zero projid with the feature off makes the update return -EFSCORRUPTED (`4866-4868`). A project id set on a 128-byte-inode volume is therefore kept in core and **lost at write-out**. `traced`.
New inodes get `i_extra_isize = s_want_extra_isize` (`ialloc.c:1308`), which is **32** for any inode size > 128 whatever the features are (`super.c:4624-4626`: `sizeof(struct ext4_inode)` in this tree is 160, since `i_projid` ends at 0x9C+4, so 160-128 = 32), raised by `s_want_extra_isize`/`s_min_extra_isize` of the sb if the `extra_isize` feature is on (`super.c:4627-4648`; > inode_size-128 refuses the mount `4632-4635`). An inode loaded with `i_extra_isize == 0` gets 32 in core (`inode.c:5546-5551`). `traced`.
**Kernel widens extra_isize on any dirtying**: `ext4_mark_inode_dirty` -> `ext4_try_to_expand_extra_isize` when `i_extra_isize < s_want_extra_isize` (`inode.c:6703-6705`), unless !SB_ACTIVE (-EBUSY, `6607-6608`), no journal credits, xattr write lock busy, `EXT4_STATE_NO_EXPAND`, or in-inode xattrs that cannot move (`6619-6624`, `6641-6644`, `6555-6580`). So on v7.3 an old inode with `i_extra_isize` 28 (or 0) that is touched (atime, chown, anything that dirties) while mounted rw is rewritten with 32 and its new bytes zeroed (`inode.c:6557-6561`). a removed case's "inodes with i_extra_isize below 32" cannot be made or kept by the v7.3 driver; they must exist before (older writer, or a field edit of `i_extra_isize` at inode+0x80, 2 bytes, with inode checksum recompute) and stay untouched. `traced`; history of older kernels (sizeof was 156 before i_projid) `unobserved`, no older tree read.

### 9.2 Setting a project id: FS_IOC_FSSETXATTR (no `EXT4_IOC_SETPROJECT` exists in v7.3)
`ioctl(FS_IOC_FSSETXATTR)` -> `vfs fileattr_set` `fs/file_attr.c:184-221` -> `ext4_fileattr_set` `ioctl.c:1011-1039` -> `ext4_ioctl_check_immutable` `534-550` -> `ext4_ioctl_setflags` `596-713` (PROJINHERIT is in `EXT4_FL_USER_MODIFIABLE`, `ext4.h:531`) -> `ext4_ioctl_setproject` `ioctl.c:716-800`. `traced`.
| Guard | Result | Pointer |
|---|---|---|
| `flags & ~EXT4_FL_USER_VISIBLE` | -EOPNOTSUPP | ioctl.c:1018-1019 |
| PROJINHERIT on a non-directory (`ext4_mask_flags` strips `EXT4_REG_FLMASK`/`OTHER`) | -EOPNOTSUPP (the masked flags differ) | ioctl.c:1027-1029; ext4.h:553-575 |
| caller not in init user ns and project id or PROJINHERIT changes | -EINVAL | file_attr.c:207-212 |
| project id invalid (`projid_valid`) | -EINVAL | file_attr.c:218-220 |
| inode immutable and both old and new flags immutable, with other flags or project id changed | -EPERM | ioctl.c:540-547 |
| project feature **off**: id != 0 | -EOPNOTSUPP; id == 0: no-op success | ioctl.c:727-732 |
| `EXT4_INODE_SIZE <= 128` | -EOPNOTSUPP | ioctl.c:734-735 |
| id equals current | no-op | ioctl.c:739-740 |
| inode is a quota file (`IS_NOQUOTA` and not an EA inode) | -EPERM | ioctl.c:743-745; ext4.h:2715-2719 |
| `i_extra_isize < 32` (no room) | `ext4_expand_extra_isize(s_want_extra_isize)`; -EOVERFLOW if `EXT4_STATE_NO_EXPAND`, error when in-inode xattrs cannot move | ioctl.c:756-761; inode.c:6633-6675 |
| project quota not active | **no charge transfer** (`dqget` -ESRCH is not an error here, `IS_ERR` skips), the id is still stored | ioctl.c:776-788; dquot.c:958-959 |
| transfer over a project limit | -EDQUOT, id not changed | ioctl.c:783-787 |
| kernel without CONFIG_QUOTA | any non-zero id -EOPNOTSUPP | ioctl.c:801-807 |
Writes: `i_projid`, ctime, i_version, inode dirty in a handle of `INIT+DEL+3` credits (`ioctl.c:766-798`); no superblock change. The quota feature is **not** required: with only the project feature (EXT4-VAL-INODE-019) ids are stored and no quota inode exists; `ext4_get_projid` returns -EOPNOTSUPP when the feature is off (`inode.c:5224-5230`) so no project dquot is attached then. `traced`.

### 9.3 Inheritance (recipe EXT4-R-079)
`ext4_new_inode`: `if (project feature && PROJINHERIT on dir) ei->i_projid = dir->i_projid else 0` (`ialloc.c:990-994`); done before `dquot_initialize` (`1004`) so the new inode is charged to the inherited project when project quota is active. PROJINHERIT itself is inherited by new directories (it is in `EXT4_FL_INHERITED`, `ext4.h:545-550`; `ialloc.c:1271-1273`) and stripped for regular files (`ext4_mask_flags`, `ext4.h:553-575`). Guards to remember: the dir must carry PROJINHERIT **and** a non-zero id (set both in one `FS_IOC_FSSETXATTR`, 9.2); the volume needs 256-byte inodes or the id never reaches disk (9.1); quota need not be on. link/rename across different project ids with PROJINHERIT on the target dir is refused -EXDEV (`namei.c:3507-3509, 3826-3828, 4070-4075`). `ext4_fileattr_get` hides PROJINHERIT for regular files (`ioctl.c:1001-1002`). `statfs` on a PROJINHERIT dir reports project limits when project limits are enforced (`super.c:7024-7027`). `traced`.

## 10. Writer-side facts the records depend on (pointer only; mke2fs/tune2fs are other units)
- `mke2fs -O quota` default types user+group (`e2fsprogs:misc/mke2fs.c:109-110`); `-O project` or `-E quotatype=...prj` sets the project feature and adds the PRJ bit (`mke2fs.c:2721-2725`); inode size 128 with project is refused, inode size 0 becomes at least 256 (`2726-2738`). `-O project` alone creates **no** quota file (no quota feature, so `create_quota_inodes` `mke2fs.c:3720-3721` does not run). The `[defaults]` inode size is already 256 (`mke2fs.conf.in:6`).
- Quota inode creation: user inode 3, group 4, project: `ext2fs_new_inode(EXT2_ROOT_INO, ...)` = first free inode (`e2fsprogs:lib/support/quotaio.c:317-333`); inode `i_mode = 0100600`, `i_links_count 1`, flags IMMUTABLE (0x10) plus EXTENTS (0x80000) when extents feature (`quotaio.c:289-301`); superblock number set by `quota_set_sb_inum` (`mkquota.c:94-106, 218`). New file: header v1, `dqi_blocks = QT_TREEOFF+1 = 2`, free_blk 0, free_entry 0, grace 604800 (`quotaio_v2.c:304-330`), tree depth 4 (`quotaio_tree.h:13`). Entries inserted by the same algorithm as the kernel (`quotaio_tree.c:194-312`). `traced` for structure; the usage values and which ids appear: `assumed` (`quota_compute_usage`, mke2fs unit).

## 11. Crash recipes (a removed case, 743)
- **Journaled volume (has_journal): the data block write and the info write of one insert are in one handle**: `ext4_acquire_dquot` opens a handle, `dquot_acquire` does `commit_dqblk` (blocks) then `write_file_info` (info) inside it (`super.c:7071-7081`; `dquot.c:497-503`); the quota writes are journaled metadata (`ext4_handle_dirty_metadata`, `super.c:7462`). A power cut cannot leave "block written, info block not written" in the journaled quota file: either the whole transaction commits or none. The state the image holds after a cut is a journal needing recovery, the quota file consistent after replay. For the "new block, stale info" form use a volume without a journal (`^has_journal`) and cut before writeback, or a field edit. `traced`; outcome `unobserved`.
- **No journal (a removed case)**: `ext4_quota_write` runs with the nojournal handle (`ext4_get_nojournal`, `ext4_jbd2.c:33, 121, 160`), blocks and inode (`i_size`, `i_disksize`) are plain dirty buffers (`super.c:7462-7471`): which of them reach the disk before the cut is not decided by the code. `quota_mode` message says "writeback" (`super.c:4347-4360`, feature => "journalled" only when `s_journal` set). On the next mount nothing reconciles usage (the kernel does not recompute it); `needs e2fsck`. `unobserved`.
- Usage is only updated by deltas: stale usage persists after a crash until e2fsck rewrites (`dquot.c:1255, 1306-1356`, no recount at mount). `traced`.

## 12. Base layouts

Common facts for every base below (hidden-inode quota volume: `mke2fs -t ext4 -O quota` then mounted rw by the ext4 driver, quota files V1).
Image size is not named by any record. Layout depends on it only through geometry; the quota-specific structures do not. Block size: profile `[defaults] blocksize = 4096`; size type `floppy` (< 3 MiB) or `small` (< 512 MiB) switch to **1024** (`mke2fs.conf.in:16-23`; `mke2fs.c:1489-1495`), so any image under 512 MiB built with `-t ext4` is 1 KiB-block, 256-byte inodes (`inode_size = 256`, `mke2fs.conf.in:6`), `inode_ratio` 4096 (small) or 8192 (floppy) `assumed` (order in which the profile types override: mke2fs unit). Smallest size is set by the journal (mke2fs unit): `assumed`, not followed.

| Structure | Where | Size | Value / checksum | Mark |
|---|---|---|---|---|
| superblock | byte 1024 | 1024 | magic 0xEF53 at +0x38; `s_feature_ro_compat` +0x64 has QUOTA 0x0100 (+ PROJECT 0x2000); `s_first_ino` +0x54 = 11; `s_inode_size` +0x58 = 256; `s_usr_quota_inum` +0x240 = 3; `s_grp_quota_inum` +0x244 = 4; `s_prj_quota_inum` +0x26C = 0, or an inode >= 11 when project; `s_checksum` +0x3FC crc32c(superblock) (metadata_csum from profile, `mke2fs.conf.in:14`) | traced offsets (`ext4.h:1369-1500, 2205, 2215`); values `assumed` (mke2fs) |
| group descriptor table | block `s_first_data_block + 1`: 1 KiB fs: byte 2048; 4 KiB fs: byte 4096 | 64 per group (64bit, `EXT4_MIN_DESC_SIZE_64BIT` `ext4.h:454`) | `bg_block_bitmap_lo` +0, `bg_inode_bitmap_lo` +4, `bg_inode_table_lo` +8, `bg_flags` +0x12, `bg_block_bitmap_csum_lo` +0x18, `bg_inode_bitmap_csum_lo` +0x1A, `bg_itable_unused_lo` +0x1C, `bg_checksum` +0x1E (`ext4.h:402-427`) | traced offsets; placement `assumed` |
| block/inode bitmaps, inode table | per group descriptor (flex_bg packs them in group 0, `mke2fs.conf.in:14`) | bitmap 1 block each; inode table `inodes_per_group*256` | bitmap checksums in the descriptor | `assumed` (mke2fs allocation not followed) |
| quota inode 3 (user), 4 (group), prj N | `itable*bs + (ino-1)*256` | 256 | `i_mode` +0 = 0x8180; `i_links_count` +0x1A = 1; `i_flags` +0x20 = 0x80010 (IMMUTABLE|EXTENTS); `i_size_lo` +4 = `dqi_blocks*1024` once all blocks written; `i_blocks_lo` +0x1C in 512-byte units; `i_block` +0x28: extent header `eh_magic` 0xF30A, `eh_entries`, `eh_max` 4, `eh_depth` 0 (`ext4_extents.h:78-86`); `i_checksum_lo` +0x7C, `i_checksum_hi` +0x82; `i_extra_isize` +0x80 = 32; uid/gid 0; times = mke2fs time | traced structure (`ext4.h:795-852`, `quotaio.c:289-301`); extent physical block numbers `assumed`/`unobserved` (allocator) |
| quota file as the kernel leaves it | inode's data | 1024-byte tree blocks (6.1), i_size = `dqi_blocks*1024` (a multiple of 1024, not of a 4 KiB fs block: 6144 on 4 KiB blocks occupies 2 fs blocks, `i_blocks_lo` 16; on 1 KiB blocks 6 blocks, `i_blocks_lo` 12) | no checksum on quota blocks | traced (`super.c:7465-7470`, `quota_tree.c:136-139`) |
| journal | inode 8, size per mke2fs, has_journal per profile | - | commit blocks carry the jbd2 csum | `assumed` (journal unit) |
| file length | `blocks_count * block_size` | - | - | `assumed` |

**Quota file content, offsets inside the quota file** (1024-byte tree blocks, V1, 72-byte entries): magic at 0 (user 0xd9c01f11, group 0xd9c01927, project 0xd9c03f14); version +4 = 1; `dqi_bgrace` +8, `dqi_igrace` +0xC (604800 each, e2fsprogs), `dqi_flags` +0x10 = 0, `dqi_blocks` +0x14, `dqi_free_blk` +0x18, `dqi_free_entry` +0x1C. `traced` (6.1, 10).

### Base a removed case (id 0 only; also the starting state of 020 and 027)
After `mke2fs -O quota` (single id 0 per type; **`assumed` from `quota_compute_usage`: every inode of a fresh fs is owned by uid/gid 0 and project 0**, `e2fsprogs:misc/mke2fs.c:3160`) and any rw mount/unmount of the ext4 driver that does not change an owner:
- `dqi_blocks` 6, `dqi_free_blk` 0, `dqi_free_entry` 5, `i_size` 6144. `traced` from `do_insert_tree`/`find_free_dqentry` (6.2, `quotaio_tree.c:252-302`).
- block 1 (0x400): u32 ref[0] = 2; block 2 (0x800): ref[0] = 3; block 3 (0xC00): ref[0] = 4; block 4 (0x1000): ref[0] = 5 (all other refs 0). `traced`.
- block 5 (0x1400): header `next_free` 0, `prev_free` 0, `dqdh_entries` = 1 (at 0x1408); entry 0 at 0x1410 (id 0). Usage in the entry (`curinodes`, `curspace`) = the creator's count at mkfs, then driver deltas: `assumed`/`unobserved`.
- Group file: same shape, magic 0xd9c01927. Project file (when project): same, magic 0xd9c03f14, id 0 `assumed`.
- Unmount with the driver idle: unchanged (section 3). A kernel that changes ownership or adds an id: see 6.2.

### Base a removed case (info block)
The same file as 022; the info block (offset 8..31) is rewritten by the driver only through `Q_SETINFO` (7.2) or when block allocation/free marks it dirty (6.2, 6.5). A rewrite changes `dqi_bgrace` +8 and `dqi_igrace` +0xC and re-emits `dqi_blocks/free_blk/free_entry` from memory; `dqi_flags` is forced 0. The three builds listed in the base_layout (mke2fs, tune2fs, e2fsck, driver mount, driver Q_SETINFO) leave the same geometry except: **the driver's `jqfmt=vfsv0` is ignored on a feature volume** (2), so a 020 variant "visible vfsv1 file" needs a volume with the quota feature **off**, a file made by quota-tools (`quotacheck -F vfsv1`) and `Q_QUOTAON` with `QFMT_VFS_V1` (4); then the file lives in the root directory, `s_*_quota_inum` = 0, and the inode flags are IMMUTABLE|NOATIME while on (4). `traced`.

### Base a removed case (partly filled data block)
Same as 022: `dqi_free_entry = 5` and `dqdh_entries = 1` of 14 (v1). With the driver: ids added below 256 raise `dqdh_entries` at 0x1408 and append entries at 0x1410 + n*72 (v1) (or *48 v0, only on a visible v0 file). The block is dropped from the free list when it reaches 14 (v1) / 21 (v0) entries (`find_free_dqentry` `quota_tree.c:295-302`): `dqi_free_entry` becomes 0, then the next insert opens block 6 (`dqi_blocks` 7). `traced`.

### Base a removed case (two data blocks, one id released from each)
Start: 022. Add ids below 256: entries 2..14 fill block 5 (block 5 leaves the free list at the 14th), the 15th opens block 6 (`dqi_blocks` 7, `dqi_free_entry` 6, `5.next_free` 0). Remove files of one id in block 5 and one in block 6, then unmount:
- Release of the id in block 5 (full: 14 -> 13 entries): slot zeroed, `dqdh_entries` 13, block 5 inserted at the head of the free-entry list (`next_free` = old head, `prev_free` 0, old head's `prev_free` 5); leaf-index slot of that id cleared in block 4.
- Release of the id in block 6: if block 6 has 2+ entries: slot zeroed, entries--. If it was the only entry (15 ids): block 6 is unlinked from the free-entry list and pushed on `dqi_free_blk` (`dqi_free_blk` 6, `6.next_free` 0, `dqdh_entries` 0).
- Order of the two releases and of unmount ordering of dquots: `unobserved` (workqueue/hash order, `dquot.c:838-875`, `599-651`). `dqi_blocks` stays 7 and `i_size` 7168. **Requires the ids to have no limits: limits keep `DQ_FAKE_B` clear and the entry stays** (5.4). `traced`.
- The record's `jqfmt=vfsv0` does not apply to the feature volume (2): 14 entries/block (V1), not 21.

### Base a removed case (freed data block chain)
Start: 028 state with 15 ids (block 6 has 1 entry: the 15th id). Remove everything owned by that id and unmount: `free_dqentry` (block 6 entries 1 -> 0): `remove_free_dqentry(6)` (`dqi_free_entry` = old next = 0, since block 5 is full), `put_free_dqblk(6)`: `dqi_free_blk` = 6, block 6 header `next_free` 0, `prev_free` 0, `entries` 0; the id's slot in block 4 cleared, block 4 still has id 0's ref so it stays. `dqi_blocks` 7, `i_size` 7168. For a chain of several freed blocks: each `put_free_dqblk` pushes on the head (`next_free` = previous head), so the last freed block is `dqi_free_blk`. All dquots deleted (6.5): root block 1 stays with all-zero refs, blocks 2-5 chained 2->3->4->5 (order of pushing 5,4,3,2), `dqi_free_blk` 2. Note the clean-unmount deletion applies to zero-usage ids only (5.4): id 0 normally keeps usage because the root directory is owned by it, so "all dquots deleted" needs a base where even id 0 has no usage: not reachable on a mounted fs (`unobserved`). `traced`.

### Variation by block size (a removed case)
Quota tree geometry does not change with the fs block size. Only the number of fs blocks and i_size granularity: 1 KiB fs: one tree block per fs block; 2 KiB: 2; 4 KiB: 4 (6 tree blocks = 6144 bytes in 2 fs blocks; the second fs block holds tree blocks 4, 5 and two unwritten (zero) tree blocks; zeroing of a new block by `ext4_bread` `assumed`); 64 KiB: up to 64 tree blocks per fs block. `ext4_quota_write` refuses a write that crosses an fs block boundary (-EIO), which cannot happen for aligned 1024-byte writes (`super.c:7431-7440`). `traced`/`assumed` as marked.

## 13. Per-record check of the builds against the code

| Record | Verdict from the code | Why |
|---|---|---|
| 001 | `mke2fs -O quota` yields hidden user+group files; driver rewrites content at use | 3, 10 |
| 004 | needs `-O quota,project` and inode size >= 256; the `-I 256` is also the profile default; project file is not allocated by plain `-O quota` | 10, 9.1 |
| 006 | `-O project` alone: ids storable only with extra_isize >= 32, set by `FS_IOC_FSSETXATTR` (chattr/xfs_io), no quota inode | 9.2 |
| 011 | `usrjquota=aquota.user,jqfmt=vfsv0` is **ignored** if the quota feature is on, so the build must keep the feature off; mount alone does not turn quota on, `quotactl Q_QUOTAON` with QFMT_VFS_V0 is needed; limits above `0xffffffff` KiB are refused (-ERANGE), not capped; `requires` lacks the feature being off | 2, 4, 6.3, 7.1 |
| 012 | same; the file name in `how` (`quota.user`) differs from `requires` (`aquota.user`); QFMT_VFS_OLD only user/group, entry 32/40 bytes by `unsigned long` of the **kernel** | 6.4 |
| 013 | feature off, `Q_QUOTAON` with QFMT_VFS_V1 (file header version 1); legacy `usrquota` w/o names allowed | 4 |
| 014 | needs `Q_QUOTAON` issued after mount and an image taken while mounted/crashed; flags set IMMUTABLE|NOATIME; mount option alone leaves them unset | 2, 4 |
| 019 | the driver widens extra_isize of any inode it dirties; cannot be produced with the driver | 9.1 |
| 020 (3 builds) | feature volume: V1 only, `jqfmt` ignored; `Q_SETINFO` rewrites offset 8..31 | 2, 7.2 |
| 022, 027 | `jqfmt=vfsv0` in `Option:` is a no-op on feature volumes: entries/block is 14 | 2, 6.1 |
| 024, 025 | 14 entries/block V1; ids placed by free-entry list; the 15th id opens block 6 | 6.2 |
| 028, 029 | release rules 5.4/6.5; needs zero limits and zero usage; V1 (14/block); `vfsv0` ignored | 12 |
| 030 | itime=1 escape entry is deleted at release; present only in a mounted/crash image | 7.3 |
| 031 | -ERANGE above caps; `dqb_pad` rewritten 0 | 7.1 |
| 032 | V1 caps 2^63-1; limit in KiB units must be <= 2^53-1 before the `<<10` | 7.1 |
| 034 | tree blocks stay 1024 bytes; i_size = `dqi_blocks*1024` | 6.1, 12 |
| 4261 | accepted on V1; units rule | 7.1 |
| 4262 | feature off, `Q_QUOTAON` V0; "dqi_blocks 5" start file cannot hold a depth-4 tree entry (needs blocks 0..5 => 6); entries 1..21 fill one 21-entry block, the 22nd opens the next (`dqi_blocks` +1); the path argument "uids below 256 share one leaf index" holds (6.2) | 6.2 |
| 685 | cluster-granular charges | 8.2 |
| 7062 | one inode + rounded value per reference to the referencing inode, EA inode skipped | 8.3 |
| 707 | not producible on a journaled volume | 11 |
| 743 | no journal: untraced | 11 |
| R-082 | 9.3 | 9.3 |

## 14. Traps

1. With the quota feature on, every `usrjquota=`, `grpjquota=`, `jqfmt=` is ignored (message only) and the format is always V1 (`super.c:2673-2688, 7306`). Records pairing `-O quota` with `jqfmt=vfsv0` / `vfsold` cannot produce v0/old forms; those need the feature **off** and a userspace `Q_QUOTAON`.
2. A jquota mount alone turns nothing on; quota is on only after `quotactl(Q_QUOTAON)` (or temporarily in orphan cleanup, then off again, `orphan.c:440-452, 496-504`).
3. `noquota` does not disable accounting on a feature volume; `prjquota` without the project feature fails the mount; `prjquota` without `s_prj_quota_inum` is silently skipped.
4. Hidden quota inodes must be exactly 3 / 4 (project >= 11); header version must be exactly 1; `dqi_blocks*1024 <= i_size`; otherwise the **mount fails** (not a degraded mount).
5. Entries with zero usage and no limits are deleted at the last release / unmount; escape form `itime 1`, free-block chains, all-zero root are visible only in an image taken while the dquot is held, unless made by e2fsprogs.
6. A new id gets its entry at first reference (acquire writes it before any charge).
7. Limits above the format cap are refused, not capped; Q_SETQUOTA block limits are in 1024-byte units and shift without a check.
8. Project ids: 128-byte inodes drop them at write; `i_extra_isize >= 32` needed; the driver widens `i_extra_isize` of any dirtied inode, so pre-project inodes with small extra_isize do not survive a mount that touches them; `FS_IOC_FSSETXATTR` is the only setter, the feature (not quota) is the gate, quota inode not needed; PROJINHERIT only on directories; without the feature id 0 is accepted silently, other ids -EOPNOTSUPP.
9. Quota tree blocks are 1024 bytes whatever the fs block size; the quota file is never truncated; allocation is by free list head, so block numbers after deletes are reused LIFO.
10. Idle mount/unmount does not recount usage; stale usage from mkfs stays until e2fsck/tune2fs.
11. Journaled quota writes data block and info block in one handle: no torn "block written, info not" image on a journaled volume.
12. The kernel clears IMMUTABLE|NOATIME only without the feature and on a rw unmount; an ro-remounted unmount leaves them set.
13. The kernel never creates a quota file and never converts formats; all initial files come from e2fsprogs (V1 only) or quota-tools (outside writers).
14. `unobserved` for Phase 2: dquot release order at unmount, journal commit timing, extent block placement of the quota file, which ids mke2fs counts, bigalloc cluster accounting with partial clusters, mbcache-based EA inode sharing, kernel config options.
