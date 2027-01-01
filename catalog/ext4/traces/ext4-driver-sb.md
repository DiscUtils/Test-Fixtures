# Trace: ext4 driver, superblock, groups, allocation and checksums (linux v7.3)

Scope: what the in-kernel ext4 driver writes into the superblock (primary and backups), group descriptors, bitmaps, inode tables and
the MMP block through mount, unmount, remount, the superblock ioctls and online resize; where allocation puts things; which
checksum covers what. Extent mapping, fallocate and `EXT4_IOC_MIGRATE` are in `ext4-driver-extents.md`; quota in
`ext4-driver-quota.md`; mke2fs layouts in `mke2fs.md` (section 12: G1 = `-t ext4` 64 MiB, 1024-byte blocks; G2 = `-t ext4 -b 4096`
64 MiB). Those are reused by reference. The journal itself (jbd2 commit, recovery, descriptor/commit blocks) is another unit.

Pointers: `S`=linux:fs/ext4/super.c, `IO`=ioctl.c, `R`=resize.c, `B`=balloc.c, `IA`=ialloc.c, `MB`=mballoc.c, `BM`=bitmap.c, `MM`=mmp.c,
`E`=ext4.h, `F`=file.c, `I`=inode.c, `X`=extents.c, `XA`=xattr.c, `MG`=migrate.c, `UA`=include/uapi/linux/ext4.h, all `linux v7.3`
(`path:line symbol`). An older tag is written `@vX.Y`. Marks: **traced** = followed in the code (and the line is given);
**documented** = a comment or commit message says it; **unobserved** = the code does not settle it (runtime state, timing, kernel
config, a path not followed); the reason is given. Arithmetic done by hand on traced rules is marked **traced (derived)**: it was not run.
Superblock and descriptor offsets are taken from `struct ext4_super_block` (E:1380-1500) and `struct ext4_group_desc` (E:402-427).

## 0. Which function writes what (map)

| Operation | Entry | Writes to disk | Section |
|---|---|---|---|
| rw mount | `ext4_fill_super` S:5845 -> `__ext4_fill_super` S:5366 -> `ext4_setup_super` S:3131 | superblock (sync, FUA if barrier), MMP block, journal sb | 1 |
| first open of a file | `ext4_file_open` F:962 -> `ext4_sample_last_mounted` F:911 | `s_last_mounted` | 1.4 |
| commit of the superblock | `ext4_commit_super` S:6335, `update_super_work` S:751 | wtime, kbytes, counts, errors | 2 |
| unmount | `ext4_put_super` S:1290 | superblock, MMP clean, group descriptors/bitmaps via journal destroy | 1.6 |
| allocation | `ext4_new_inode` IA:933, `ext4_mb_new_blocks` MB:6230 -> `ext4_mb_mark_context` MB:4089 | bitmaps, descriptor counters, flags, checksums | 4, 5 |
| lazy itable init | `ext4_lazyinit_thread` S:3855 -> `ext4_init_inode_table` IA:1523 | zeroed inode tables, `INODE_ZEROED` | 6 |
| superblock ioctls | `ext4_ioctl` IO:1929 | all superblock copies | 7 |
| online resize | `ext4_resize_fs` R:1996, `ext4_group_add` R:1700, `ext4_group_extend` R:1834 | new groups, descriptors, backups, resize inode | 8 |

## 1. Mount, remount, unmount (superblock fields)

### 1.1 Order inside a read-write mount (`__ext4_fill_super`)

| Step | What | Pointer | Mark |
|---|---|---|---|
| 1 | primary superblock read at `s_sb_block` (default 1, in 1 KiB units); `-o sb=N` sets it (ignored on remount with a warning) | S:5861-5863, S:2243-2250, S:5152-5260 | traced |
| 2 | `s_kbytes_written` copied to memory; `sbi->s_csum_seed` set: `csum_seed` feature -> `s_checksum_seed`; else `metadata_csum` or `ea_inode` -> `crc32c(~0, s_uuid)`; else stays **0** | S:5391, S:4702-4735 | traced |
| 3 | mount options from the superblock `s_default_mount_opts` and `s_mount_opts`, then the command line | S:4412-4467, S:5417 | traced |
| 4 | features checked; rev 0 + feature bits only warns; unknown incompat refuses | S:4738-4840 | traced |
| 5 | descriptors read from `descriptor_loc` (primary location, or the backup's location when `sb=` is used, S:3576-3602) and checked: bitmap/table inside group, no overlap with sb/GDT, **descriptor checksum mismatch refuses a rw mount** (ro mount only warns) | S:4921-4979, S:3333-3450 | traced |
| 6 | `first_not_zeroed` = first group without `INODE_ZEROED` | S:3361-3363, 3447-3448 | traced |
| 7 | MMP (`mmp` feature, not ro) | S:5530-5534, MM:274 | traced, see 1.5 |
| 8 | journal load unless `noload`; else journal-less mode (see 1.7) | S:5541-5570 | traced |
| 9 | `s_overhead` in memory: on-disk `s_overhead_clusters` kept only for bigalloc and only if <= blocks count; otherwise recomputed | S:5596-5611, S:4257-4315 | traced |
| 10 | root inode loaded; fails with "corrupt root inode" if not a dir / no blocks / size 0 | S:5630-5642 | traced |
| 11 | `ext4_setup_super` (1.2) | S:5652 | traced |
| 12 | `ext4_percpu_param_init`: **`s_free_blocks_count` (primary) and `s_free_inodes_count` are overwritten in memory with the sums of the group descriptor counts**; counters initialised from them | S:5684, S:1215-1246 | traced |
| 13 | lazy itable request registered (section 6) | S:5712 | traced |
| 14 | orphan processing, then `ext4_superblock_csum_set` | S:5735-5744 | traced |
| 15 | `ext4_mark_recovery_complete` if the mount needed recovery | S:5745-5750 | traced |
| 16 | after the mount succeeded: `ext4_update_overhead(sb,false)` | S:5886 | traced, see 1.3 |

### 1.2 `ext4_setup_super` (S:3131-3187)

| Condition | Effect on the superblock | Pointer | Mark |
|---|---|---|---|
| `s_rev_level` > 1 | mount forced read-only, nothing written | S:3137-3142 | traced |
| read-only mount | return before any field is touched: `s_mnt_count`, `s_mtime`, `s_state` unchanged on disk | S:3143-3144 | traced |
| rw, no journal (`sbi->s_journal == NULL`, includes `noload` on a journaled fs) | `s_state &= ~EXT4_VALID_FS`; restored only by `ext4_put_super` or remount-ro | S:3164-3165, S:1336-1343 | traced |
| rw, `(__s16)s_max_mnt_count == 0` | `s_max_mnt_count = 20`; a value of -1 (mke2fs default, `enable_periodic_fsck 0`) is left alone | S:3166-3167, E:1350 | traced |
| rw | `s_mnt_count += 1` (16-bit wrap), never reset by the driver (only the ioctl 7.3 and e2fsck/tune2fs write it) | S:3168; grep `s_mnt_count` in fs/ext4 | traced |
| rw | `s_mtime` = `ktime_get_real_seconds()` clamped to 0..2^40-1: low 32 bits at 0x2C, high 8 bits at **0x275** (`s_mtime_hi`) | S:3169, S:440-446 | traced |
| rw, journal | `INCOMPAT_RECOVER` (0x4, offset 0x60) set; with `orphan_file` also `RO_COMPAT_ORPHAN_PRESENT` (0x10000, offset 0x64); each setter first runs `ext4_update_dynamic_rev` | S:3170-3174, E:2257-2283, E:2222, E:2217 | traced |
| rw | `ext4_commit_super` (1.3 / section 2) | S:3176 | traced |
| warnings only | not valid / error state / max mount count reached / check interval reached: message, nothing written | S:3145-3163 | traced |

Time past 2106-02-07: `s_mtime` low word wraps and `s_mtime_hi` becomes 1 (and `s_wtime_hi` likewise); clamp at 2^40-1 (S:440-446). The clock is
`ktime_get_real_seconds`, so the build needs the system clock (or a time namespace) set; **unobserved** whether a VM clock past 2106 behaves.

### 1.3 `s_overhead_clusters` and `ext4_update_overhead` (EXT4-ALLOC-013)

- `ext4_update_overhead(sb, force)` IO:2017-2028: does nothing on a read-only or emergency fs; with `force` false also nothing when `sbi->s_overhead == 0`
  or it equals the on-disk value; otherwise writes `s_overhead_clusters` (0x248) into the primary and **every backup superblock** through
  `ext4_update_superblocks_fn` (section 7.1). traced.
- Called with `false` at the end of every rw mount (S:5886) and with `true` from `ext4_resize_end(sb, true)` (R:98-105). traced.
- For a non-bigalloc volume `sbi->s_overhead` is recomputed at every mount (S:5605-5611), so a stored value that differs from `ext4_calculate_overhead`
  (S:4257: first_data_block clusters + per-group `count_overhead` + journal clusters) is **replaced at the first rw mount**, including in the backups. For bigalloc the stored value
  is trusted (S:5605-5606). traced. Whether mke2fs's number equals the kernel's: **unobserved** (needs both runs).
- Past forms: the mount-time update exists from v5.18-rc4 (commit eb7054212eac `ext4: update the cached overhead value in the superblock`, traced via `git describe --contains`
  and `@v5.19 ioctl.c:1602`); online resize writes it from v6.0-rc1 (de394a86658f primary; 827891a38acc backups, RESIZE_FS only). Before v5.18 neither mount nor resize touches the field. traced.
  `EXT4_IOC_GROUP_EXTEND` and `EXT4_IOC_GROUP_ADD` call `ext4_resize_end(sb, false)` (IO:1633, IO:989): they never write it; but the **mount** that precedes them on v5.18 or later may (rw mount, S:5886).

### 1.4 `s_last_mounted` (EXT4-VAL-SUPER-016, EXT4-VAL-SUPER-016)

- Written by the **first `open` of a regular file** (and anything using `ext4_file_operations.open`, F:962-973) after a rw mount, not by the mount: `ext4_sample_last_mounted` F:911.
- Guards: already sampled (flag `EXT4_MF_MNTDIR_SAMPLED`), emergency state, read-only, or `sb_start_intwrite_trylock` failing -> return, nothing written. The flag is set **before** `d_path`, so a failed `d_path` is never retried. F:920-927. traced.
- Value: `d_path` of the mount root into `char buf[64]`, relative to the **opening task's root and mount namespace**; `-ENAMETOOLONG` (path of 64 bytes or more including the NUL) -> field untouched; else `strtomem_pad(s_last_mounted, cp, 0)` (zero padded to 64 bytes). No byte validation, so non-ASCII bytes are stored as given. F:934-951. traced. Chroot/namespace results: **unobserved**.
- Written inside a one-credit journal handle with `ext4_superblock_csum_set`, dirtied as metadata (not the synchronous commit path): F:941-954. traced.
- Directory opens use the directory open op, not this one (F:962 is `ext4_file_open` only): **traced for the function, unobserved for which `file_operations` a directory uses** (not followed).

### 1.5 MMP block (a removed case, EXT4-VAL-SUPER-003)

`ext4_multi_mount_protect` MM:274-403, called from mount (S:5530) and ro->rw remount (S:6815); stopped by `ext4_stop_mmpd` (MM:253; at unmount S:1382, at rw->ro remount S:6873).

| Item | Value | Pointer | Mark |
|---|---|---|---|
| guards | `mmp_block` outside `[s_first_data_block, blocks_count)` -> EINVAL; magic != `0x004D4D50` -> EFSCORRUPTED; checksum mismatch (metadata_csum) -> EFSBADCRC; `seq == 0xE24D4D50` (fsck) -> EBUSY; any other non-clean `seq` waits `min(2*check+1, check+60)` s then fails EBUSY if it moved | MM:285-341, E:2805-2808 | traced |
| check interval | `max(s_mmp_update_interval, 5)`, raised to the block's own `mmp_check_interval` if larger; the clean case has `wait_time = 0`, so no sleep | MM:281-306, 318 | traced |
| mount write | new random `mmp_seq` in `[0, 0xE24D4D4F]` written synchronously, then re-read; `mmp_bdevname` = `"%pg"` of the bdev (32 bytes) | MM:347-382 | traced |
| kmmpd | first loop writes `mmp_seq = 1`, `mmp_time = now`, `mmp_check_interval = max(2*s_mmp_update_interval, 5)`, `mmp_nodename` = `init_utsname()->nodename` (64 bytes); then `seq` 2, 3, ... every `s_mmp_update_interval` s; `mmp_check_interval = clamp(2*diff, 5, 300)` is rewritten into the in-memory block each loop | MM:131-233 | traced |
| clean unmount | last write: `mmp_seq = 0xFF4D4D50` (CLEAN), `mmp_time = now` | MM:235-241 | traced |
| layout | magic 0, seq 4, time 8 (u64), nodename 0x10 (64), bdevname 0x50 (32), check_interval 0x70, pad1 0x72, pad2 0x74..0x3FB, checksum 0x3FC; `crc32c(s_csum_seed, block[0..0x3FC))` with `metadata_csum`, none otherwise | E:2810-2831, MM:11-36 | traced |
| snapshot of a live mount | `mmp_seq` is a small running count (1, 2, ...), not CLEAN; the superblock holds `RECOVER` (journal) | MM:166-169 | traced; the count at capture time **unobserved** |

### 1.6 Unmount, freeze, remount

| Event | Writes | Pointer | Mark |
|---|---|---|---|
| unmount (`ext4_put_super`) | stop lazyinit request (S:1313); quotas off; `ext4_journal_destroy` (journal checkpoint, journal sb cleaned); then if not emergency/ro and not aborted: clear `RECOVER` and `ORPHAN_PRESENT`, `s_state = sbi->s_mount_state` (the state read at mount), `ext4_commit_super` | S:1313-1343 | traced |
| consequence | a journaled volume mounted from a state-1 image ends with `s_state == 1` and no `RECOVER`; a volume mounted with errors flagged keeps `EXT4_ERROR_FS`; a **backup** mounted with `sb=` (state 0 in backups) ends with state 0 | S:1340, S:5347 | traced |
| freeze (`FIFREEZE`/LVM) | journal flush, `RECOVER` and (if the orphan file is empty) `ORPHAN_PRESENT` cleared, `ext4_commit_super`; unfreeze sets them again and commits | S:6529-6578 | traced |
| remount rw->ro | `s_state = s_mount_state` if VALID was cleared, `ext4_mark_recovery_complete` (clears RECOVER/ORPHAN_PRESENT with the orphan file empty, commit) | S:6741-6756, S:6385-6418 | traced |
| remount ro->rw | requires feature set OK, **all descriptor checksums valid** (else EFSBADCRC), no orphan list; re-reads `s_state`, calls `ext4_setup_super` (so the mount count and mtime change again); re-registers lazyinit | S:6757-6824, S:6865-6871 | traced |
| journal-less remount | `ext4_commit_super` when the old state was rw | S:6838-6842 | traced |
| `sb=` on remount | ignored with a warning | S:2244-2246 | traced |

### 1.7 Journal-related superblock effects at mount

- `ext4_load_journal` (S:6126): `journal_dev=<devnum>` or `journal_path=<path>` (path -> `new_encode_dev(i_rdev)`, S:2358-2381) set `ctx->journal_devnum`; both refused on remount (S:2350-2354, 2364-2368). `s_journal_inum != 0` together with a journal device number -> EINVAL ("both journal inode and journal device", S:6148-6152). The external device is checked: magic, `JOURNAL_DEV` incompat, superblock checksum, **`s_journal_uuid` of the filesystem equals the device's `s_uuid`**, `s_nr_users == 1` (S:6052-6073, 6107-6113). traced.
  The write: only `if (!really_read_only && journal_devnum && journal_devnum != s_journal_dev)` -> `s_journal_dev = journal_devnum` then `ext4_commit_super`; likewise `s_journal_inum` (S:6241-6250). The kernel never writes `s_journal_uuid`. traced.
- `s_state` error bit and the error-info block are restored after `jbd2_journal_load` (S:6200-6226); `ext4_clear_journal_err` sets `EXT4_ERROR_FS` if the journal carries an error (S:6425-6463). traced.
- Journal superblock features set at mount (`ext4_load_and_init_journal` S:4981): `JBD2_FEATURE_INCOMPAT_64BIT` if the fs has `64bit` (S:4992); fast commit if the opt is on (S:5005); checksum set by `set_journal_csum_feature_set` S:4140-4177: clears `COMPAT_CHECKSUM`, `CSUM_V2`, `CSUM_V3`, then `metadata_csum` -> `CSUM_V3` else `COMPAT_CHECKSUM` (v1); `journal_async_commit` also sets `ASYNC_COMMIT`; applied only when the matching option is on, and `metadata_csum` turns `JOURNAL_CHECKSUM` on by default (S:4434-4435, v3.18 onward per the base notes: documented in the record, not re-traced at an older tag). When the journal superblock block is written: **unobserved** (jbd2, other unit).
- `-o journal=update` is not an option: `("journal", Opt_removed)` is `fsparam_u32` (S:1881), so a numeric value is accepted and ignored with a warning (S:2252-2255); a non-numeric value fails conversion in `fs_parse` (`fs/fs_parser.c` not read: **unobserved**). The ext3 `journal=update` has no effect on the journal superblock.
- A journal-less mount: `!test_opt(NOLOAD) && has_journal` takes the journal path; `noload` with `has_journal` and **no** `RECOVER` falls to the journal-less branch (S:5547-5570): `s_journal = NULL`, `JOURNAL_CHECKSUM` and data flags cleared; the fs keeps `has_journal`. With `RECOVER` and rw: mount refused (S:5547-5551). traced.
- There is **no** `nojournal` mount option: `ext4_param_specs` S:1795-1881 has none (`nojournal_checksum` only); an unknown key reaches `vfs_parse_fs_param` and ends in `invalf "Unknown parameter"` (`fs/fs_context.c:144`, traced by `git grep`). A journal-less volume is made by mke2fs (`^has_journal`), not by a mount option.

### 1.8 Other superblock writes at mount (traced)

- `ext4_hash_info_init` S:5262: with `dir_index` and neither `SIGNED_HASH` (0x1) nor `UNSIGNED_HASH` (0x2) in `s_flags`: sets signed (x86 `char`) or unsigned (`__CHAR_UNSIGNED__`) in the in-memory superblock (rw only), written by the next commit (S:5283-5298). Invalid `s_def_hash_version` (> `DX_HASH_LAST`, or SIPHASH) refuses the mount (S:5270-5278).
- `ext4_inode_info_init`/`ext4_set_resv_clusters`: no on-disk write; the reserve is **in memory** (section 5.4).
- Errors: `ext4_update_super` copies the in-memory error info into `s_error_count`, `s_first_error_*`, `s_last_error_*` and sets `EXT4_ERROR_FS` when `s_add_error_count > 0` (S:6291-6329). Only after an `ext4_error`; not part of a normal build.

## 2. Superblock commit: what `ext4_update_super` / `ext4_commit_super` write

| Field (offset) | Value | Pointer | Mark |
|---|---|---|---|
| `s_wtime` (0x30) + `s_wtime_hi` (0x274) | now (40-bit clamp), **only if the mount is not read-only** | S:6277-6278 | traced |
| `s_kbytes_written` (0x178) | `sbi->s_kbytes_written (value at mount) + (sectors written to the block device since mount) / 2`; `STAT_WRITE` of `sb->s_bdev` | S:6279-6282, S:5383-5391 | traced; the number is **unobserved** (device I/O counters) |
| `s_free_blocks_count` (0x0C lo, 0x158 hi) | `C2B(sum of s_freeclusters_counter)`; **skipped while the counter is not initialised** (the commit inside `ext4_setup_super` happens before `ext4_percpu_param_init`, so that first commit does not refresh it) | S:6283-6286, S:5652 vs S:5684 | traced |
| `s_free_inodes_count` (0x10) | sum of `s_freeinodes_counter`, same guard | S:6287-6290 | traced |
| error block | only when `s_add_error_count > 0` | S:6291-6329 | traced |
| `s_checksum` (0x3FC) | `crc32c(~0, sb[0..0x3FC))` when `metadata_csum`; no seed involved | S:299-326, E:1499 | traced |

- The write: `bh_submit` REQ_WRITE|REQ_SYNC (+ `REQ_FUA` with `barrier`), waited (S:6367-6369). A journaled fs also writes the superblock **through the journal** from `update_super_work` (S:751-808) when `ext4_maybe_update_superblock` (S:472) fires from a journal commit callback: more than `s_sb_update_sec` (3600 s) since `s_wtime`, **and** more than `s_sb_update_kb` (16384 KB) written beyond the on-disk `s_kbytes_written` (S:490-506, E:2486-2487). traced.
- Consequence: with a journal the on-disk superblock counts, `s_wtime` and `s_kbytes_written` are refreshed only at: mount (without counts, see above), unmount/freeze/remount, the hourly+16 MB work, errors, and online resize. A power cut between commits leaves descriptors/bitmaps (journaled) newer than the superblock counts. (EXT4-ALLOC-013) traced for the paths; the timing of a given capture **unobserved**.
- Without a journal there is no journalling of descriptors or bitmaps: `__ext4_handle_dirty_metadata` falls to `mark_buffer_dirty` (ext4_jbd2.c:414-421), written back asynchronously by the page cache in any order; the superblock is written only by the same commit points (a removed case, EXT4-ALLOC-013). traced. Which of descriptor, bitmap, superblock reaches the device first is **unobserved** (writeback timing, a race).
- A journal-less rw mount leaves `s_state` without `VALID_FS` from the first commit until unmount (S:3164-3165): a snapshot of such a volume has state 0 (traced) and `e2fsck` will check it (not traced here).

## 3. Superblock words changed outside mount: features, revision, flags

| Change | Trigger | Writes | Pointer | Mark |
|---|---|---|---|---|
| `ext4_set_feature_*` | any in-kernel setter | `ext4_update_dynamic_rev` first (rev 0 -> `s_first_ino = 11`, `s_inode_size = 128`, `s_rev_level = 1`; "leave es->s_feature_*compat flags alone"), then ORs the bit | E:2239-2291, S:1138-1161 | traced |
| `large_file` | inode written with `i_disksize > 0x7fffffff` while `!large_file` **or `s_rev_level == 0`** | `ext4_set_feature_large_file`, `ext4_superblock_csum_set`, handle made synchronous, sb dirtied through the journal | I:5792-5796, 5814-5828 | traced |
| `dir_nlink` | **no longer set by the driver**; `ext4_inc_count` only sets `i_nlink = 1` | namei.c:2761-2767 `ext4_inc_count`; `EXT4_DIR_LINK_MAX` E:2642-2643 | traced (v7.3) |
| past form | v3.16 set `RO_COMPAT_DIR_NLINK` at runtime when a dx directory reached the link limit or nlink became 2; removed by c74148920672 "ext4: fix dir_nlink behaviour" (Aug 2017, `git describe`: v4.13-rc4) | `@v3.16 namei.c:2185-2199` | traced |
| `resize_inode` cleared, `meta_bg` set, `s_first_meta_bg = num_desc_blocks(groups)` | online resize when the reserved GDT is used up (8.5) | R:1954-1960 | traced |
| `orphan_present`, `needs_recovery` | mount/freeze (1.2, 1.6) | S:3170-3174 | traced |
| `EXT4_IOC_SET_TUNE_SB_PARAM` feature edits | **bit OR/AND-NOT directly; no revision update, no feature-dependency check** | IO:1366-1385 | traced (section 7.3) |

Nothing else in `fs/ext4` calls `ext4_set_feature_*` at run time: grep over `fs/ext4/*.c` finds only `large_file` (I:5822), `resize_inode`/`meta_bg` (R:1955-56), `journal_needs_recovery`/`orphan_present` (S). traced.

## 4. Group descriptors and bitmaps: what an allocation writes

### 4.1 Gate: `ext4_has_group_desc_csum` = `gdt_csum` **or** `metadata_csum` (E:3482-3486)

Without it the flags `BLOCK_UNINIT`/`INODE_UNINIT`/`INODE_ZEROED` and `bg_itable_unused` are **never read nor written** by the driver: bitmaps are read from disk, `bg_itable_unused` is not maintained, no descriptor checksum is set. traced for each site below.

### 4.2 Reading a bitmap (state machine)

| Bitmap | Condition | Result | Pointer | Mark |
|---|---|---|---|---|
| block | group has `BLOCK_UNINIT`, group 0 | `ext4_error` "marked uninitialized", EFSCORRUPTED | B:517-523 | traced |
| block | `BLOCK_UNINIT`, other group, descriptor checksum OK | **zero-filled in memory**, bits set for: `ext4_num_base_meta_clusters` (sb + GDT + reserved GDT, or the meta_bg block), the bitmap and inode-table blocks **that lie in this group**, and the padding `[clusters_in_group, 8*BS)`; marked uptodate+verified; not written until dirtied | B:181-234, B:524-538 | traced |
| block | else | read from disk; on first verify: checksum (metadata_csum), bitmap/table bits set (skipped with `flex_bg`), padding set | B:403-454 | traced |
| inode | `INODE_UNINIT` (csum fs), group 0 | error EFSCORRUPTED | IA:163-172 | traced |
| inode | `INODE_UNINIT`, other group | `memset 0` of `(ipg+7)/8` bytes, `ext4_mark_bitmap_end(ipg, 8*BS)` sets the padding bits | IA:173-181, IA:55-67 | traced |
| inode | else | read; checksum verified | IA:81-116 | traced |

### 4.3 Writes when an inode is created (`__ext4_new_inode`, IA:933-1330)

| Step | Write | Pointer | Mark |
|---|---|---|---|
| group choice | goal / `find_group_orlov` (dirs) / `find_group_other` (others) (5.1) | IA:1017-1031 | traced |
| bit | lowest zero bit of the group's inode bitmap (`find_inode_bit`); with **no journal** a recently deleted inode (dtime within 60 s, +300 s if the itable block is dirty) is skipped unless nothing else is free | IA:727-759, IA:674-725 | traced |
| bitmap | bit set, `ext4_handle_dirty_metadata` | IA:1107-1135 | traced |
| `BLOCK_UNINIT` | if set (csum fs): block bitmap read (initialised in memory), flag cleared, `bg_free_blocks_count = ext4_free_clusters_after_init` (= clusters in group - `ext4_num_overhead_clusters`), block-bitmap checksum and descriptor checksum set | IA:1149-1188, B:239-245 | traced |
| `INODE_UNINIT` | cleared; `free = 0` | IA:1209-1212 | traced |
| `bg_itable_unused` | `free = ipg - itable_unused` (0 if the flag was set); **if `ino > free`** (1-based position in the group) `itable_unused = ipg - ino` | IA:1207-1220 | traced |
| counters | `bg_free_inodes_count -= 1`; directories `bg_used_dirs_count += 1` | IA:1227-1229 | traced |
| checksums | inode-bitmap checksum (metadata_csum) then descriptor checksum, only when `ext4_has_group_desc_csum` | IA:1237-1240 | traced |
| inode | `i_generation = get_random_u32()`; `metadata_csum`: `i_csum_seed = crc32c(crc32c(s_csum_seed, le32 ino), le32 gen)`; `i_extra_isize = s_want_extra_isize`; crtime = creation time | IA:1260-1308 | traced |

`ext4_free_inode` (IA:237): clears the bit, `bg_free_inodes_count += 1`, dirs `-= 1`, inode-bitmap + descriptor checksums; **does not touch `INODE_UNINIT` or `bg_itable_unused`**; the freed inode keeps `i_dtime` (written by the delete path, not here). traced.

### 4.4 Writes when blocks are allocated or freed (`ext4_mb_mark_context`, MB:4089-4190)

Both directions: read bitmap (4.2), `get_write_access` on bitmap and descriptor buffers; under the group lock: **if `BLOCK_UNINIT` (csum fs) clear it and set `bg_free_blocks_count = ext4_free_clusters_after_init`**; set/clear `len` bits; `bg_free_blocks_count -= / += changed`; `ext4_block_bitmap_csum_set`; `ext4_group_desc_csum_set`; flex group counters; dirty both buffers. Allocation calls it with `state=true` (MB:4241); free paths with `false` (MB:6516, 6597, 6837). traced.
`INODE_ZEROED` and `bg_itable_unused` are not touched by block paths. traced. `ext4_group_add_blocks` (used by online resize of the last group) shares the function (MB:6795-6857).
**Observation (unobserved, needs a last group with `BLOCK_UNINIT`)**: `ext4_group_extend_no_check` updates the superblock block count first (R:1796), then `ext4_group_add_blocks` runs `ext4_mb_mark_context(state=false)`; if the last group is still `BLOCK_UNINIT`, the flag branch sets the free count from the **new** size and the free branch then adds the added clusters again. mke2fs never leaves the last group uninitialised (B:168-172 comment), so only another tool or a field edit reaches it.

### 4.5 Checksums (all traced)

| Structure | Algorithm | Seed | Stored | Pointer |
|---|---|---|---|---|
| superblock | crc32c over bytes `[0, 0x3FC)` | `~0` (no seed) | `s_checksum` 0x3FC | S:299-326 |
| group descriptor, `metadata_csum` | crc32c(`s_csum_seed`, le32 group) -> bytes `[0,0x1E)` -> two zero bytes -> bytes `[0x20, s_desc_size)`; low 16 bits | `s_csum_seed` | `bg_checksum` 0x1E | S:3270-3295 |
| group descriptor, `gdt_csum` only | crc16(`~0`, `s_uuid`) -> le32 group -> bytes `[0,0x1E)` -> (**only if `64bit`**) bytes `[0x20, s_desc_size)` | `s_uuid` | `bg_checksum` | S:3297-3308 |
| neither | `ext4_group_desc_csum_set` returns without writing | | | S:3324-3330 |
| block bitmap | crc32c(`s_csum_seed`, first `clusters_per_group/8` bytes of the bitmap block) | `s_csum_seed` | `bg_block_bitmap_csum_lo` 0x18, `_hi` 0x38 only when `s_desc_size >= 0x3A` | BM:84-99, E:432-434 |
| inode bitmap | same, first `inodes_per_group/8` bytes | | `bg_inode_bitmap_csum_lo` 0x1A, `_hi` 0x3A only when `s_desc_size >= 0x3C` | BM:43-59, E:429-431 |
| inode | crc32c(`i_csum_seed`, inode with the checksum words as zero); 128-byte inodes: low 16 bits only; larger: `i_checksum_hi` (0x82) added only when `i_extra_isize` covers it | `i_csum_seed` per inode (above) | `i_checksum_lo` 0x7C, `_hi` 0x82 | I:60-126 |
| extent block | crc32c(`i_csum_seed`, header through the last entry slot) | `i_csum_seed` | `et_checksum` after `12 + eh_max*12` | X:48-83 |
| xattr block | crc32c(`s_csum_seed`, le64 block number) -> header with checksum as zero -> rest of block | `s_csum_seed` | `h_checksum` | XA:128-147 |
| MMP | crc32c(`s_csum_seed`, bytes `[0,0x3FC)`) | `s_csum_seed` | 0x3FC | MM:11-36 |
| dir block, dx node | `i_csum_seed` over the block up to the tail | | dirent tail / dx_tail | `namei.c:352, 451` (**unobserved**: lines read by grep only, algorithm not followed) |

Seed rules (S:4728-4734): `csum_seed` feature: the stored `s_checksum_seed` is used (so the UUID can change); `metadata_csum` or `ea_inode` without it: `crc32c(~0, uuid)`; otherwise `s_csum_seed` stays 0. `s_checksum_seed` is **never written by mount**; mke2fs or the tune ioctl writes it (7.3). The descriptor setters/getters write and read the `_hi` halves when `s_desc_size >= 64` (not when the feature is set), S:352-438; the superblock count setters write the `_hi` words **unconditionally** (E:3508-3527), the getters read them only with `64bit` (E:3488-3496). A non-64bit fs therefore has `s_blocks_count_hi`, `s_r_blocks_count_hi`, `s_free_blocks_count_hi` written as 0 (or the upper bits) after resize/tune. traced.

## 5. Allocation placement

### 5.1 Inode placement (`__ext4_new_inode`, `find_group_orlov`, `find_group_other`)

| Case | Rule | Pointer | Mark |
|---|---|---|---|
| goal given (migrate, `s_inode_goal`) | that group/bit | IA:1017-1025 | traced |
| directory whose parent is the root or has `TOPDIR`; `flex_bg` | flex groups = `ceil(groups / flexsize)`; start `hash(name) % flexgroups` (`qstr` present) or random; take the flex group with `used_dirs < best`, `free_inodes >= average`, `free_clusters >= average`; inside it, the **first group with a free inode** | IA:457-511 | traced; the hash start **unobserved** (needs the name hash seed) |
| other directory | `max_dirs = ndirs/ngroups + ipg*flex/16`, `min_inodes`, `min_clusters` windows, starting at the parent's `i_last_alloc_group` | IA:513-541 | traced |
| non-directory, `flex_bg` | the parent's flex group, first group with a free inode; else Orlov | IA:587-616 | traced |
| non-directory, no flex | parent's group if it has a free inode **and** free clusters; else quadratic hash probe, then linear | IA:618-666 | traced |
| volumes with one flex group (e.g. G1: 8 groups, flex size 16) | every inode lands in **group 0** until its inodes run out | IA:444-446, 501-509, 595-600 | traced (derived) |

### 5.2 Data block placement

| Rule | Pointer | Mark |
|---|---|---|
| goal block = `ext4_inode_to_goal_block`: group of the inode; with `flex_size >= 4` (E:2493) the group is the first of the flex group and **regular files take the second group** (`block_group++`); delalloc: goal = group start, no colouring; else colour by pid | B:966-1006 | traced |
| `ext4_mb_new_blocks`: claims clusters (`ext4_claim_free_clusters`, halving the request until it fits, `ENOSPC` if none), preallocation lookup, `ext4_mb_normalize_request`, `ext4_mb_regular_allocator`, `ext4_mb_mark_diskspace_used` | MB:6230-6360 | traced |
| small files (size, in blocks, `<= s_mb_stream_request = 16`) use the per-CPU **locality-group preallocation** of `s_mb_group_prealloc = 512` blocks (scaled by block size, MB:3806); larger: inode preallocation: 16 KiB minimum, next power of two up to 1 MiB, then 2/4/8 MiB aligned windows | MB:5831-5881, MB:4519-4600, MB:3790-3817 | traced; the exact blocks chosen **unobserved** (delalloc writeback timing, CPU, `mb_optimize_scan`) |
| `mb_optimize_scan` default on when groups >= 16 | S:5677-5682, mballoc.h:86 | traced |
| metadata blocks (extent index, htree, xattr, indirect) have no hint-data flag: no preallocation | MB:4529-4532 | traced |
| the first group-wide scan skips groups not yet initialised unless `BLOCK_UNINIT` (those are initialised cheaply) or the first group of a flex group | MB:2812-2836 | traced |

### 5.3 Bigalloc

Cluster = `2^s_log_cluster_size` blocks. Bitmaps, `bg_free_blocks_count`, `s_clusters_per_group` count clusters; `s_blocks_per_group = clusters_per_group * ratio`. `ext4_free_blocks_count_set` stays in blocks (`C2B`), S:6284. `ext4_num_overhead_clusters` B:88-160 rounds table ranges to clusters and avoids double counting. `EXT4_IOC_GROUP_EXTEND` / `GROUP_ADD` refuse bigalloc (IO:964-969, 1610-1615: EOPNOTSUPP); `EXT4_IOC_RESIZE_FS` does not refuse it and trims the target size to a cluster multiple silently (R:2030-2031). Stripe not a multiple of the cluster size is disabled (S:5481-5488). traced.

### 5.4 The reserve that stops a "fill the disk" build (EXT4-ALLOC-013)

`ext4_has_free_clusters` (B:624-670): an ordinary allocation needs `free >= nclusters + dirty + r_blocks_clusters + s_resv_clusters`; root (uid == `s_resuid`, gid, `CAP_SYS_RESOURCE`, or `EXT4_MB_USE_ROOT_BLOCKS`) needs `free >= nclusters + dirty + s_resv_clusters`; only `EXT4_MB_USE_RESERVED` callers may use `free >= nclusters + dirty`.
`s_resv_clusters = min(blocks_count / cluster / 50, 4096)` **when the `extent` feature is on** (S:4317-4345), else 0. It is in memory only. So with `-m 0` and extents a plain `dd` stops with ENOSPC while about 2 % of the clusters (4096 at most) are still free: on an 8 MiB, 1024-byte-block image 8192/50 = 163 clusters stay free (derived). Every cluster of every group in use is **not** reachable by `write()`; it needs the reserved-pool callers or a non-extent volume (reserve 0), or a field edit. traced (derived arithmetic); which callers set `EXT4_MB_USE_RESERVED`: **unobserved** (not followed).

## 6. Lazy inode table initialisation (`init_itable`, `ext4lazyinit`; EXT4-ALLOC-009)

| Item | Rule | Pointer | Mark |
|---|---|---|---|
| default | `INIT_INODE_TABLE` is **on** (`ext4_set_def_opts`); `-o noinit_itable` clears it; `-o init_itable[=N]` sets it and `s_li_wait_mult = N` (default 10) | S:4419, S:1940, S:2320-2326, E:2764 | traced |
| precondition | `ext4_has_group_desc_csum`; the request needs a group without `INODE_ZEROED` (`first_not_zeroed != ngroups`) and a rw mount | S:4083-4086, S:3776-3780, S:4000-4018 | traced |
| thread | `ext4lazyinit` started on first request; request starts `jiffies + random(0 .. 5 s)`; mode `PREFETCH_BBITMAP` first (reads block bitmaps, no writes; skipped by `no_prefetch_block_bitmaps`), then `ITABLE` | S:4038-4063, S:3759-3814, E:2765 | traced |
| work per group | `ext4_init_inode_table`: skip if `ZEROED`; if `INODE_UNINIT` clear: `used_blks = ceil((ipg - itable_unused) / inodes_per_block)` blocks are kept; **zeroes the rest of the table** (`sb_issue_zeroout`), barrier on the first group, then sets `INODE_ZEROED`, descriptor checksum, journalled | IA:1523-1632 | traced |
| bogus counts | `used_blks > itb_per_group`, or a group with unused inodes before `first_ino`: `ext4_error`, request dropped | IA:1563-1588 | traced |
| next run | `lr_timeout = elapsed * s_li_wait_mult`, one group per run | S:3801-3811 | traced |
| unmount before the thread ran | `ext4_unregister_li_request` (S:1313) removes the request; `INODE_ZEROED` stays unset | S:3830-3842 | traced; whether the thread ran in a given short mount: **unobserved** (random 0-5 s delay, scheduler) |
| ro->rw remount | `ext4_has_uninit_itable` + `ext4_register_li_request` | S:6865-6871 | traced |
| resize | `ext4_register_li_request(sb, first_new_group)` after `RESIZE_FS` and `GROUP_ADD` when csum and `INIT_INODE_TABLE` | IO:1763-1766, IO:985-987 | traced |

Trap: the zeroing writes real zeros over inode-table bytes that a **field edit made before the mount** placed beyond `s_inodes_per_group - bg_itable_unused` (or anywhere in a group still marked `INODE_UNINIT`). A base for a field edit should be taken after the thread finished or with `-o noinit_itable`, or built with `lazy_itable_init=0` (mke2fs sets `INODE_ZEROED`, mke2fs trace section 3).

## 7. Superblock ioctls

### 7.1 `ext4_update_superblocks_fn` (IO:188-279), used by label, UUID, tune, overhead

- Refuses with EBUSY while an online resize runs (`EXT4_FLAGS_RESIZING`). Updates the primary (`ext4_update_primary_sb`, IO:59-96: journalled, `sync_dirty_buffer`), then walks the **backup groups** from group 0 with `ext4_list_backups` (1, 3, 5, 7, 9, 25, 27, 49, ... for `sparse_super`; every group without it; `s_backup_bgs[]` for `sparse_super2`, R:732-769), skipping the primary's own group. Each backup is read, **its checksum verified when `metadata_csum` (bad backup: message, skipped)**, the callback applied, checksum recomputed, `sync_dirty_buffer`. Only the primary and the first two backups are journalled; the rest are plain synchronous writes. traced.
- The callback receives the on-disk copy `es`; the in-memory `sbi` is not updated by label/UUID/overhead (tune updates `s_def_hash_version` after). traced.

### 7.2 `FS_IOC_SETFSLABEL` (EXT4-VAL-SUPER-008/023/024/4000)

`ext4_ioctl_setlabel` IO:1117-1152: `CAP_SYS_ADMIN`; copies **17 bytes** from user space (`EXT4_LABEL_MAX + 1`, so the user buffer must have 17 readable bytes); `strnlen > 16` -> EINVAL; pads the rest with zeros; `mnt_want_write_file`; callback `memcpy(es->s_volume_name, label, 16)` (IO:39-46), all 16 bytes, **no NUL terminator when the label has 16 bytes, no character validation**. An empty string zeroes the field. All superblock copies (7.1). traced.

### 7.3 `EXT4_IOC_SET_TUNE_SB_PARAM` (v6.18+; EXT4-SB-025/062/067/068/069/094, EXT4-VAL-CSUM-014, EXT4-VAL-SUPER-017)

Checks (IO:1390-1536): `CAP_SYS_ADMIN`; `mount_opts` must contain a NUL (E2BIG otherwise); `set_flags & ~TUNE_OPS_SUPPORTED` -> EOPNOTSUPP; `errors_behavior > 3` -> EINVAL; `reserved_blocks > blocks_count/2` -> EINVAL; `def_hash_alg > DX_HASH_LAST` or SIPHASH -> EINVAL; `FL_FEATURES` and `FL_EDIT_FEATURES` together -> EINVAL; `FL_FEATURES` is converted to set/clear masks against the current words; masks outside `EXT4_TUNE_SET_*_SUPP` -> EOPNOTSUPP (**clear masks must be empty**: all three `CLEAR_*_SUPP` are 0): set-able compat `dir_index`, `stable_inodes`; incompat `extents`, `ea_inode`, `encrypt`, `csum_seed`, `largedir`, `casefold`; ro_compat `large_file`, `dir_nlink`, `extra_isize`, `project`, `verity` (IO:1257-1276). Bits already set are filtered out; `casefold` requires/defaults `s_encoding` 1 (utf8-12.1) and flags; `FL_ENCODING*` without enabling casefold -> EINVAL. traced.

`ext4_sb_setparams` (IO:1319-1388) writes, per flag:

| Flag (UA:145-162) | Field written | Value / quirk | Mark |
|---|---|---|---|
| ERRORS_BEHAVIOR | `s_errors` 0x3C | any 0..3 (0 accepted: the next mount treats `!= PANIC, != CONTINUE` as remount-ro, S:4444-4449) | traced |
| MNT_COUNT / MAX_MNT_COUNT / CHECKINTRVAL / LAST_CHECK_TIME | `s_mnt_count` 0x34 / `s_max_mnt_count` 0x36 / `s_checkinterval` 0x44 / `s_lastcheck` 0x40 (32-bit store of a `u64` argument; `s_lastcheck_hi` untouched) | no range test | traced |
| RESERVED_BLOCKS | `s_r_blocks_count_lo` 0x8 and `_hi` 0x154 | hi written **regardless of `64bit`**; limit `blocks_count/2` (integer) | traced |
| RESERVED_UID / GID | `s_def_resuid` 0x50 = low 16, `s_def_resuid_hi` 0x284 = `uid >> 16` (gid: 0x52 / 0x286) | `70000` -> lo `0x1170`, hi `1`; no range test | traced |
| DEFAULT_MNT_OPTS | `s_default_mount_opts` 0x100 | no mask | traced |
| DEF_HASH_ALG | `s_def_hash_version` 0xFC | | traced |
| RAID_STRIDE / RAID_STRIPE_WIDTH | `s_raid_stride` 0x164 (u16) / `s_raid_stripe_width` 0x170 | no alignment test | traced |
| ENCODING / ENCODING_FLAGS | `s_encoding` 0x27C / `s_encoding_flags` 0x27E | only with casefold being enabled | traced |
| **always** | `strscpy_pad(es->s_mount_opts, params->mount_opts)` 0x200 | **written on every call, with or without `FL_MOUNT_OPTS`**: a call that leaves `mount_opts` zero wipes the stored mount options; content is not parsed or validated | traced |
| EDIT_FEATURES | `s_feature_compat/incompat/ro_compat` OR set masks, AND-NOT clear masks | **no `ext4_update_dynamic_rev`**, so `s_rev_level` stays 0 on a rev-0 volume; no check that the volume has the dependencies (e.g. `csum_seed` without `metadata_csum`); `dir_index` also sets `s_def_hash_version = sbi->s_def_hash_version` | traced |
| EDIT_FEATURES with `csum_seed` | `s_checksum_seed` 0x270 = `sbi->s_csum_seed` (the in-memory seed, 4.5): **crc32c(~0, uuid) if the volume has `metadata_csum` or `ea_inode`, else 0** (`csum_seed` itself already set: the stored value) | traced |
| EDIT_FEATURES with `dir_index` | in memory only: if `sbi->s_hash_seed` is all zero a random seed is generated into **`sbi->s_hash_seed`; nothing in `fs/ext4` stores it into `es->s_hash_seed`** (grep over `s_hash_seed`: reads at S:5281, writes at IO:1493 only into `sbi`), so the on-disk 0xEC seed is unchanged; `s_flags` hash-signedness set in memory only (committed with the next `ext4_commit_super`) | IO:1486-1508 | traced |
| FORCE_FSCK | `s_state |= EXT4_ERROR_FS` | | traced |

After the callback: every superblock copy gets the new checksum (7.1). Traced for v7.3 only. The records say the ioctl exists "from v6.18" (documented in the record text); the code of v6.18 to v7.2 and of earlier kernels was not read, so any difference there is **unobserved**.

### 7.4 `EXT4_IOC_SETFSUUID` (EXT4-SB-013, EXT4-VAL-CSUM-006)

IO:1205-1243: `CAP_SYS_ADMIN`; **EOPNOTSUPP when (`gdt_csum` or `metadata_csum`) and not `csum_seed`, or `stable_inodes`**; `fsu_len == 16`, `fsu_flags == 0`; callback `memcpy(es->s_uuid, uuid, 16)` into primary + all backups (7.1). `s_checksum_seed` unchanged; no descriptor or bitmap checksum is recomputed (none depends on the UUID with `csum_seed`); the `ea_inode` feature, which derives the seed from the UUID when `csum_seed` is off, is not tested (E-guard gap: **unobserved** effect). The journal superblock's UUID is not touched. traced.

### 7.5 `EXT4_IOC_SWAP_BOOT` (a removed case)

IO:375-527: opens inode 5 (`EXT4_BOOT_LOADER_INO`, `IGET_BAD` allowed); target must be a regular file with `i_nlink == 1`, not swapfile, not encrypted, not `JOURNAL_DATA_FL`, no inline data (else EINVAL), writable, not append/immutable, owner or capable and `CAP_SYS_ADMIN` (else EPERM). If inode 5 "has never been used" (bad inode or not regular): `nlink 1, uid 0, gid 0, flags 0, size 0, mode S_IFREG`, and with `extents` the extent flag plus an empty tree, else zeroed `i_block`. `swap_inode_data` swaps `i_data`, `i_flags & EXT4_FL_SHOULD_SWAP`, `i_disksize`, size, atime, mtime, i_version; both inodes get `ctime = now`, a new random `i_generation`, a new `i_csum_seed`; `i_blocks`/`i_bytes` are exchanged and the quota is adjusted (bootloader inode is not counted). IO:313-348, 456-515. traced. No superblock field is written.

## 8. Online resize

### 8.1 Entry guards

| Entry | Guard | Pointer | Mark |
|---|---|---|---|
| all (`ext4_resize_begin`) | `CAP_SYS_RESOURCE`; `s_reserved_gdt_blocks != 0` without `resize_inode` -> EFSCORRUPTED; mounted from a backup superblock (`sb=`) -> EPERM; `EXT4_ERROR_FS` in the mount state -> EPERM; `sparse_super2` -> EOPNOTSUPP; a resize already running -> EBUSY | R:46-96 | traced |
| `EXT4_IOC_RESIZE_FS` | 64-bit block count; last block must be readable (`ENOSPC`); runs `ext4_resize_fs`; afterwards flushes the journal; registers lazyinit; `ext4_resize_end(true)` | IO:1735-1773, R:2015-2021 | traced |
| `EXT4_IOC_GROUP_EXTEND` | 32-bit target; bigalloc -> EOPNOTSUPP; `ext4_group_extend` | IO:1597-1637 | traced |
| `EXT4_IOC_GROUP_ADD` | bigalloc -> EOPNOTSUPP; caller supplies `block_bitmap`, `inode_bitmap`, `inode_table`, `blocks_count`, `reserved_blocks`; `verify_group_input` | IO:954-993, R:120-210 | traced |
| `ext4_group_extend` | shrink -> EINVAL; same size -> 0; last group already full -> EPERM ("need to use ext2online"); adds only up to the end of the **last** group; the last new block must be readable | R:1850-1895 | traced |
| `ext4_group_add` | non-sparse fs at a GDT-block boundary -> EPERM; overflow checks; needs `resize_inode` with `s_reserved_gdt_blocks != 0` when the group has backups or starts a new GDT block; **group number must equal `s_groups_count`** | R:1700-1760, R:135-139 | traced |
| `ext4_resize_fs` | shrink -> EINVAL; equal -> 0; `n_group >= 0xFFFFFFFF / ipg` -> EINVAL (inode count overflow) | R:2039-2053 | traced |

### 8.2 `ext4_resize_fs` size logic (R:1996-2192), in order

1. bigalloc: target rounded **down** to a cluster multiple, silently (R:2030-2031).
2. `resize_inode` present with `meta_bg`: EINVAL. If the descriptor blocks needed exceed `o_desc_blocks + s_reserved_gdt_blocks`, the target is **clamped** to that many descriptor blocks of groups and the real target is kept for a retry (R:2061-2077).
3. `(!resize_inode && !meta_bg && more descriptor blocks needed) || clamped target == current size` -> **`ext4_convert_meta_bg`** (8.5), then retry the original target.
4. The last group is kept only if `target - group_start > overhead + 2 + itb_per_group + cluster_ratio`; otherwise it is **dropped** and the target becomes the start of that group, silently (R:2110-2121).
5. If the old last group is partial, `ext4_group_extend_no_check` extends it (to the end of the group, or to the target when it is the same group), updating `s_blocks_count`, `s_free_blocks_count`, clearing the new bits in its bitmap, then `update_backups` (R:1770-1822, 2124-2132).
6. Then flex-groups of new groups are added one `ext4_new_flex_group_data` at a time (R:2154-2167): `ext4_setup_next_flex_gd` (R:1625-1685), `ext4_alloc_group_tables` (R:303-420), `ext4_flex_group_add` (R:1535-1623).
traced. The final size can therefore be **smaller than requested** (steps 2 and 4) and the call still returns 0 (step 4) or leaves a partial result with an error code.

### 8.3 New groups (`ext4_setup_next_flex_gd`, R:1625-1685)

- Group count per flex-gd: groups from the first new group up to the end of that flex group (`group | (resize_bg - 1)`), at most `min(flexbg_size, 16384)`; **`flexbg_size = 1 << s_log_groups_per_flex`, 1 without `flex_bg`** (E:3565-3567).
- Per group: `blocks_count = blocks_per_group`; `free_clusters = clusters_per_group - overhead`, `overhead = ext4_group_overhead_blocks` = `ext4_bg_num_gdb(group)` + (`1 + s_reserved_gdt_blocks` if the group carries a backup) (R:107-115; `ext4_bg_num_gdb` uses the **old** `s_gdb_count`, B:893-925).
- Flags: with `ext4_has_group_desc_csum`: `BLOCK_UNINIT | INODE_UNINIT`, plus **`INODE_ZEROED` only if the mount has `noinit_itable`**; without it: `INODE_ZEROED` only. The last group: `BLOCK_UNINIT` cleared (csum fs) so its bitmap is written. A partial last group: `blocks_count = last + 1` blocks, `free_clusters` reduced by the missing clusters. R:1665-1682. traced. (EXT4-ALLOC-001's "only without a group descriptor checksum" is true for the default mount options; `-o noinit_itable` adds `INODE_ZEROED` with a checksum too.)

### 8.4 Where the tables of new groups go (`ext4_alloc_group_tables`, R:303-420; EXT4-VAL-GROUP-008, EXT4-VAL-GROUP-002)

- Start at the first new group of the flex-gd: `start = first block of src_group + overhead(src_group)`, `last = start + blocks` of that group; following groups **with zero overhead** (no backup) extend the region; a group that has overhead ends it (R:331-346).
- Inside one region, **back to back with no gaps**: `block_bitmap[0..n-1]` at `start .. start+n-1`, then `inode_bitmap[0..n-1]`, then `inode_table[i]` at `start + i*itb`, each `itb = s_itb_per_group`; a table that crosses the end of a group is **split across the group boundary** (the next group's metadata count grows, R:382-390, EXT4-VAL-GROUP-002). When the region is too small the next backup-free region is used (`goto next_group`, R:350-351, 361-362, 375-376). This differs from mke2fs, which spaces each kind by the flex size (mke2fs trace section 4): after a resize the first new flex group has **no unused gaps**. traced.
- `flexbg_size > 1`: every group that received a bitmap or table has `BLOCK_UNINIT` cleared (R:317, 356, 367, 383, 390). Without `flex_bg` (`flexbg_size == 1`) the mask is a no-op and all new groups stay `BLOCK_UNINIT` with their tables inside the group (R:317). traced.
- Free-cluster count of each group is reduced by `mdata_blocks` (R:395-399). traced.

`setup_new_flex_group_blocks` (R:530-723) then writes, per new group: for groups with a backup (not `meta_bg`): **a copy of the current in-memory GDT blocks** (without the new descriptors yet) at `start + has_super`, and **zeroes the reserved GDT blocks** (R:565-614); the inode table is zeroed only if the group has `INODE_ZEROED` (R:618-628); the block bitmap is written (zeroed, overhead bits set, padding marked with `ext4_mark_bitmap_end`) only if the group is not `BLOCK_UNINIT` (R:631-657); the inode bitmap is written (zeroed, padding marked) only if not `INODE_UNINIT` (R:660-679); finally the bitmap/table runs are marked in the block bitmaps of the groups that hold them (`set_flexbg_block_bitmap`, skipped for `BLOCK_UNINIT` groups, R:459-514, 684-715). With `meta_bg` the backup-GDT copy and zeroing are skipped (R:568-569). traced.
For a csum fs with default options this means: **no inode-table zeroing, no inode bitmap, no block bitmap for groups other than the ones that hold the tables and the last group**. traced.

### 8.5 Descriptors, superblock, resize inode, backups

| Step | What | Pointer | Mark |
|---|---|---|---|
| `ext4_add_new_descs` | `gdb_off != 0`: get write access on the GDT block, and for a backup group `reserve_backup_gdb` (append `group*bpg + primary_reserved_block` to each reserved primary GDT block's list in the resize inode; `i_blocks` grows by `reserved_gdb` blocks); `gdb_off == 0` and `meta_bg`: `add_new_gdb_meta_bg` (reads the block at group start + `has_super` **as it is on disk, stale content included**); `gdb_off == 0`, resize inode: `add_new_gdb` (consumes one reserved GDT block: zeroes it, removes it from the resize inode's double-indirect block, `i_blocks -= (gdbackups+1)` blocks, **`s_reserved_gdt_blocks -= 1`**) | R:1252-1294, R:1018-1112, R:819-950, R:961-1003 | traced |
| `ext4_setup_new_descs` | `memset(gdp, 0, desc_size)`, bitmap and table block numbers (hi words when `desc_size >= 64`), bitmap checksums computed from the **current content of the bitmap blocks on disk** (`ext4_get_bitmap` reads them: for `BLOCK_UNINIT`/`INODE_UNINIT` groups that is stale or zero content), `free_clusters`, `free_inodes = ipg`, `itable_unused = ipg` (csum fs), flags, descriptor checksum | R:1338-1398, R:1296-1333 | traced |
| `ext4_update_super` (resize) | `s_blocks_count += added`, `s_free_blocks_count += free`, `s_inodes_count += ipg*n`, `s_free_inodes_count += ipg*n`; **`s_r_blocks_count += (r_blocks*100 / old_blocks) * added / 100`** with the percentage truncated to an integer (R:1445-1448, 1486); overhead: bigalloc with `s_overhead != 0` adds `(added - free)` clusters, else `ext4_calculate_overhead`; `s_overhead_clusters` set; superblock checksum | R:1418-1529 | traced |
| `update_backups` | **the whole 1024-byte in-memory superblock** (`sizeof(struct ext4_super_block)`) is copied to every backup group (new and old) at `group*bpg + first_data_block` (4096-byte blocks: offset 0 of the block; 1024-byte blocks: block `group*bpg + 1`), then `s_block_group_nr = group`, then the checksum if `metadata_csum`; the GDT blocks are copied to `group*bpg + (primary block number)`; `meta_bg`: to the 2nd and last group of the metagroup at `group_start + has_super` | R:1140-1218, R:1610-1619 | traced |
| consequence | backups of an online-grown volume carry the **live** `s_state`, `INCOMPAT_RECOVER` (journal mounted), `ORPHAN_PRESENT`, `s_last_orphan`, `s_mnt_count`, `s_mtime`, `s_wtime`, free counts, `s_kbytes_written`, `s_last_mounted` of that moment, unlike mke2fs backups (`s_state` cleared, no `RECOVER`; mke2fs trace 12.1). EXT4-BG-001, a removed case, a removed case | R:1199-1204 (only block_group_nr and checksum are changed) | traced; the superblock values at that moment **unobserved** |
| failure of the backup update | `s_state &= ~VALID_FS` in memory, "forcing fsck" | R:1232-1239 | traced |
| `ext4_resize_end(true)` | `ext4_update_overhead(force)` rewrites `s_overhead_clusters` in all copies (RESIZE_FS only) | R:98-105 | traced |

`ext4_convert_meta_bg` (R:1909-1988): requires `s_reserved_gdt_blocks == 0` and a resize inode that is exactly one block with only the double-indirect pointer (else EINVAL / EPERM); clears `resize_inode`, sets `meta_bg`, **`s_first_meta_bg = ceil(groups / desc_per_block)`**, frees the double-indirect block, zeroes `i_blocks`/`i_data[DIND]` of inode 7. Triggered by `EXT4_IOC_RESIZE_FS` when the reservation is used up or absent (8.2 step 3). So an online-grown volume can end with `meta_bg` and no `resize_inode` although mke2fs made it with `resize_inode`. traced.

### 8.6 Records that use these paths

| Record | What the code does for it |
|---|---|
| EXT4-ALLOC-001, ALLOC-012, EXT4-BG-001, SB-1049, SB-087, SB-091, SB-901, SB-7100, SB-7101, BG-014 | grow with `RESIZE_FS`; **step 4 may shorten the target**; the partial last group has `blocks_count = last+1`, free count reduced, `BLOCK_UNINIT` cleared, padding of its bitmap marked (R:1674-1682, R:652-653). A backup in group 78125 (= 5^7; `test_root`, B:837-879) needs 78126 groups: with 64-byte descriptors that is 1221 descriptor blocks at 4096-byte blocks (4883 at 1024) against a reserved-GDT cap of `BS/4` (mke2fs trace section 3: 1024 and 256), so a volume made by mke2fs reaches it only through the online `meta_bg` conversion (8.5) or with a smaller descriptor (derived) |
| EXT4-ALLOC-001, BG-014, BG-017, ALLOC-049 | new-group flags and counters 8.3-8.5 |
| EXT4-VAL-GROUP-008, BG-1001 | table placement 8.4 |
| EXT4-VAL-GROUP-005, BG-921, EXT4-VAL-SUPER-014 (resize) | `meta_bg` volumes: new groups' descriptor blocks are at `group_start + has_super` of the first, second and last group of each metagroup (`ext4_bg_num_gdb_meta`, B:881-891; `descriptor_loc`, S:3576-3602); `ext4_bg_num_gdb` returns 1 for those groups and 0 for the others; no reserved GDT in a metagroup group (`ext4_num_base_meta_blocks`, B:931-951) |
| EXT4-RESIZE-001 | bigalloc + `resize_inode`: `RESIZE_FS` is allowed (no bigalloc refusal), target rounded to clusters, `s_overhead` handled by `ext4_add_overhead` (R:1400-1409, 1516-1518); `GROUP_ADD`/`GROUP_EXTEND` refuse |
| EXT4-ALLOC-013 routes 1, 2, 5 | 1.3 |
| EXT4-ALLOC-001 | online `resize2fs` of a `flex_bg,uninit_bg` volume: 8.3-8.4; the tool uses `EXT4_IOC_RESIZE_FS` (tool code: other unit) |

## 9. Mount-option and runtime knobs the inputs name

| Option / name | Effect in the driver | Pointer | Mark |
|---|---|---|---|
| `-o sb=<N>` (1 KiB units) | the **backup superblock** at `N*1024` becomes `s_sbh`; descriptors are read from the backup GDT; all `ext4_commit_super` writes (mount count, mtime, wtime, state, counts) go to that backup block and descriptor/bitmap updates to the **backup GDT** (the primary stays unchanged); a backup has `s_state` 0 (mke2fs clears it), so the mount warns "unchecked fs" and unmount leaves state 0; `ext4_resize_begin` refuses; superblock ioctls update the primary (`s_sbh`'s group is skipped by number) and all other copies, starting from group 0 | S:5174-5180, S:3576-3602, S:1340, R:69-74, IO:229-267 | traced; whether the backup's descriptors are current: **unobserved** (stale unless a resize or e2fsck refreshed them) |
| `-o init_itable[=N]` / `noinit_itable` | section 6 | | traced |
| `-o journal_dev=<devnum>`, `-o journal_path=<path>` | 1.7: write `s_journal_dev` only when it differs and the mount is not really read-only | S:6240-6250 | traced |
| `-o nojournal` | not an option (1.7) | S:1795-1881 | traced |
| `-o noload` | journal-less mode (1.7) | S:5547-5570 | traced |
| `-o journal_checksum`, `journal_async_commit` | journal superblock features (1.7); refused without a journal ("fs mounted w/o journal") | S:5555-5563, S:5099-5115 | traced |
| `-o acl`, `user_xattr` | set by default (`ext4_set_def_opts`: `XATTR_USER`, `POSIX_ACL` if `CONFIG_EXT4_FS_POSIX_ACL`); no superblock write | S:4426-4430 | traced; kernel config **unobserved** |
| `-o test_dummy_encryption[=v1|v2]` | refused without the `encrypt` feature ("requires encrypt feature"); value parsing is in fscrypt (not read) | S:2141-2160, S:2756 | traced / unobserved |
| `-o usrjquota=, jqfmt=` | ignored with a message when the `quota` feature is on (record notes); quota trace covers it | | documented (ext4-driver-quota) |
| `-o data=...`, `commit=` | not superblock writes | | not followed |
| `{"mount": "rw"}` / `mount=rw` | rw mount (1.1-1.2); the only mount flag that makes the driver write the superblock | S:3143 | traced |

## 10. Base layouts (bases whose last writer is the ext4 driver)

Rule: the base image is the mke2fs image (layouts in mke2fs trace section 12, formulas not repeated) plus the **driver delta** below. The `bases.jsonl` lines with writer `ext4 driver` fall into the classes of 10.2; for every class the starting image is the mke2fs form the record's `requires` name (ext4 profile unless the record says otherwise). Sizes that the record leaves open: G1 (64 MiB, 1024-byte blocks, 8 groups) and G2 (64 MiB, 4096-byte blocks, 1 group) of the mke2fs trace; the choice is the builder's.

### 10.1 Driver delta of one rw mount, some file activity, clean unmount (every class)

| Structure | Where | Change | Mark |
|---|---|---|---|
| superblock | byte 1024 | `s_mnt_count` +1 (0x34); `s_mtime` (0x2C, hi 0x275) and `s_wtime` (0x30, hi 0x274) = now; `s_kbytes_written` (0x178) += sectors written / 2; `s_free_blocks_count` (0x0C, hi 0x158) and `s_free_inodes_count` (0x10) = descriptor sums at the **last commit** (unmount); `s_state` = value read at mount (1); `INCOMPAT_RECOVER` and `ORPHAN_PRESENT` cleared at unmount; `s_last_mounted` (0x88, 64 bytes) = mount path if a regular file was opened; `s_flags` (0x160) signed-hash bit 0x1 if none set and `dir_index` on; `s_overhead_clusters` (0x248) if it differs from the kernel's; `s_checksum` (0x3FC) recomputed | traced |
| backup superblocks | group 0,1,3,5,7,9,25,... | **not touched** by mount/unmount (a plain mount writes only the primary); they keep the mke2fs values (state 0) | traced (grep: only `ext4_update_superblocks_fn` and resize write backups) |
| group descriptors | block after the superblock (`first_data_block + 1`), `s_desc_size` (32 or 64) each | per touched group: `bg_free_blocks_count`, `bg_free_inodes_count`, `bg_used_dirs_count`, `bg_itable_unused` (4.3), `bg_flags` (`INODE_UNINIT` / `BLOCK_UNINIT` cleared on first use), bitmap checksums (0x18/0x1A, hi 0x38/0x3A), `bg_checksum` (0x1E) | traced |
| block bitmap | per descriptor (`flex_bg`: in group 0 for all groups of the flex group) | rewritten whole when a `BLOCK_UNINIT` group is first used (zero + base meta + tables of this group + padding) | traced |
| inode bitmap | per descriptor | bit set/cleared; rewritten whole (first `ipg/8` bytes zero + padding) when an `INODE_UNINIT` group is first used | traced |
| inode table | per descriptor, `ceil(ipg*isize/BS)` blocks | inode N at `itable + ((N-1) % ipg) * isize` gets mode/size/times/`i_generation`/`i_extra_isize`/checksum; **if lazyinit ran, the unused part of the tables of other groups is zeroed** (section 6) | traced / unobserved (timing) |
| journal | journal inode 8 | superblock `s_sequence`/`s_start` after commits and the checkpoint at unmount (jbd2, other unit) | not followed |
| MMP block | `s_mmp_block` | 1.5 | traced |
| file length | whole image | unchanged (the driver never extends the backing file) | traced (no extend path in the files read) |

### 10.2 Classes of the driver bases (each: starting image from mke2fs, then 10.1)

| Class | Bases (`bases.jsonl`, writer `ext4 driver`) | Image before the driver | Driver-specific delta |
|---|---|---|---|
| A. default ext4 profile | ALLOC-001/011/018/022, CSUM-008, DIR-002/003, EXT4-CHK-EXTENT-022..004/007, EXT4-VAL-INODE-004/007, INODE-002/029, LINK-001/004, NAME-001/006/007/010/011, EXT4-VAL-SPECIAL-001, EXT4-VAL-SYMLINK-001, TIME-015, ORPHAN-933, SB-072, EXT4-CHK-JOURNAL-058/014/027/041/042/043/757 | `mkfs.ext4` (journal, extents, flex_bg, metadata_csum, metadata_csum_seed, 64bit, huge_file, dir_nlink, extra_isize, orphan_file) | 10.1; `JOURNAL-*` rows: journal superblock features at mount (1.7: `CSUM_V3` + `64BIT`) |
| B. csum variants | ALLOC-006/007/014 (`uninit_bg`), CSUM-001 (`^uninit_bg,^metadata_csum`), EXT4-VAL-CSUM-005 (`^metadata_csum_seed`), EXT4-VAL-CSUM-007 (`-I 128`), CSUM-015, EXT4-VAL-CSUM-011, DIR-010/011/021, HTREE-002/003/004/010, EXTENTS-013/029 | as named | `uninit_bg` without `metadata_csum`: crc16 descriptor checksum, **no bitmap checksums**, `bg_checksum` over uuid+group+desc; `^uninit_bg,^metadata_csum`: descriptors carry no flags in use, `bg_itable_unused` unmaintained (4.1); `-I 128`: inode checksum low 16 bits only |
| C. block-mapped | BLOCKMAP-001/002, EXT4-VAL-INODE-001, EXT4-VAL-SYMLINK-004, EXTENTS-983 (extent flag set after) | `-O ^extent` (and `^64bit`, mke2fs trace sec. 2) | no `s_resv_clusters` (5.4); indirect blocks come from the same allocator (section 5) |
| D. xattr / ea_inode | XATTR-001/003/004/005/011/012/014/016/018/019/020/021/028, EXT4-VAL-ACL-001 | `-I 256` unless noted; `ea_inode` ones `-O ea_inode` | `ea_inode`: `s_csum_seed` derived from the UUID even without `metadata_csum` (S:4731-4734) |
| E. inline_data | INLINE-001/003/005/010/011 | `-O inline_data -I 256` | none beyond 10.1 |
| F. crypt/casefold/verity | CRYPT-005/007/009/011/012/015/030/032, CASEFOLD-004/012, VERITY-001/002/010/039 | `-O encrypt` / `casefold` / `verity` (+ `extent`) | `test_dummy_encryption` mount (section 9) |
| G. journal/orphan/fast-commit | FC-012/014/020/024/025/030/046/070, EXT4-VAL-SUPER-004/002/003/006/018, JOURNAL-017/020/021/025/031/033, MMP-014 | has_journal (+ fast_commit / orphan_file / `^orphan_file` / mmp) | `RECOVER` and `ORPHAN_PRESENT` stay set if the image is taken without unmount (1.2) |
| H. quota | QUOTA-001/020/022/027/028/029 | `-O quota` | see `ext4-driver-quota.md` |
| I. grown by online resize | EXT4-VAL-GROUP-008, BG-014, BG-017 | `mkfs.ext4` small image | 10.3 |

(Directory block, htree, xattr block, extent block and inline-data layouts are written by the other areas' code; only their checksum rules are in 4.5.)

### 10.3 Worked deltas (derived, not run)

**G2 after mount, `touch f` (open, write 5000 bytes), unmount** (4096-byte blocks, 1 group, ipg 16384, `-t ext4 -b 4096`, orphan file inode 12):
- first inode in the group: new inode number 13 (1..11 reserved, 12 orphan file); group 0 has `INODE_UNINIT` cleared already by mke2fs (it allocated 1..12), so `free = ipg - itable_unused`; `ino 13 > free` iff mke2fs left `itable_unused = ipg - 12`: then `bg_itable_unused = 16384 - 13 = 16371`. The mke2fs value is **assumed** in the mke2fs trace; the formula `itable_unused = ipg - ino` is traced (IA:1218-1220).
- data: file of 5000 bytes = 2 blocks at writeback; goal group 0 (one group); first free block after the orphan file (mke2fs trace 12.2: the journal and quota/orphan files come first; first-fit); exact block **unobserved**.
- superblock: `s_free_blocks_count` = sum of descriptors at unmount; `s_mnt_count 1`.

**G1 after mount, `touch f`, unmount** (1024-byte blocks, 8 groups, one flex group of 16):
- the inode lands in group 0 (5.1, one flex group); groups 1..7 keep `INODE_UNINIT | BLOCK_UNINIT` unless data lands there;
- (group 1 is `BLOCK_UNINIT` after mke2fs: the flag state left by mke2fs is **assumed**, mke2fs trace section 12.4 did not follow it)
- regular file data goal = group 1 start (block 8193): `flex_size 16 >= 4` -> `block_group++` (B:985-987); group 1 holds a backup superblock + GDT + 256 reserved GDT blocks (blocks 8193..8451), so the data goes at the first free extent found from the goal in group 1 (mballoc, exact blocks **unobserved**); group 1 then has **`BLOCK_UNINIT` cleared**, `bg_free_blocks_count = ext4_free_clusters_after_init` = `8192 - (1 + 1 + 256) = 7934` (group 1's tables are in group 0 with `flex_bg`, so they do not count: B:136-157 only counts bitmaps/table blocks lying in the group) minus the blocks allocated, its block-bitmap block (block 260 of mke2fs trace 12.3: first bitmap is block 259 for group 0, so group 1's is 260) is written whole, bitmap checksum in descriptor 1;
- the descriptor block at block 2 of 1 KiB blocks holds the 8 descriptors (64 bytes each, 512 bytes).

**Online grow of G2 to 1 GiB (262144 blocks, 8 groups of 32768)** (EXT4-ALLOC-009/017/008 style; `RESIZE_FS`, journal, `metadata_csum`, `flex_bg` 16, `resize_inode`, 7 reserved GDT blocks):
- step 5: old group 0 holds 16384 blocks: extended by `32768 - 16384 = 16384` blocks (R:2127), padding bits in its bitmap cleared.
- flex-gd: groups 1..7 (count 7, `resize_bg = 8`, R:253-258, 1651-1655). Overhead: groups 1, 3, 5, 7 = `1 + 1 + 7 = 9` blocks (backup sb, 1 GDT block, 7 reserved), groups 2, 4, 6 = 0.
- region: group 1 from block `32768 + 9 = 32777`, groups 2 joined (zero overhead), stops at group 3. Block bitmaps of groups 1..7: blocks 32777..32783; inode bitmaps 32784..32790; inode tables (1024 blocks each at ipg 16384 and 256-byte inodes) 32791, 33815, 34839, ... (+1024), last table ends at block 39958. All of it inside group 1 (32768..65535). `mdata_blocks` of group 1 = 9 + 7 + 7 + 7168 = 7191.
- flags: groups 2..6 `BLOCK_UNINIT|INODE_UNINIT`; group 1 `INODE_UNINIT` (block bitmap holds tables: `BLOCK_UNINIT` cleared); group 7 `INODE_UNINIT` (last group: `BLOCK_UNINIT` cleared); no `INODE_ZEROED` (default `init_itable`).
- superblock: `s_blocks_count 262144`; `s_inodes_count += 7*16384`; `s_r_blocks_count`: mke2fs 819 at 16384 blocks (5 %); `819*100/32768 = 2` (integer, 2.49 truncated), `2 * 229376 / 100 = 4587`, so `819 + 4587 = 5406` (5 % of 262144 would be 13107) (R:1445-1448); `s_reserved_gdt_blocks` stays 7 (the 8 descriptors fit in the existing GDT block, `gdb_off != 0` path).
- backups (sparse): groups 1, 3, 5, 7 at blocks 32768, 98304, 163840, 229376 (offset 0 of the 4096-byte block); GDT copy at +1; reserved GDT blocks +2..+8 zero, listed in the resize inode (primary reserved GDT blocks 2..8 each gain entries `32768 + 2`, ...). Each backup superblock = copy of the live primary with `s_block_group_nr = group` (R:1199-1204).
- then `ext4_update_overhead(force)` rewrites `s_overhead_clusters` in all 5 superblocks; lazyinit request registered from group 1 (IO:1763-1766).

## 11. Parameter rules (combinations, overrides)

| Rule | Pointer | Mark |
|---|---|---|
| `gdt_csum` and `metadata_csum` together: descriptor checksum is the crc32c form; a warning at mount | S:3278, S:4706-4710 | traced |
| `metadata_csum_seed` without `metadata_csum`: not refused by the driver (no check in `S:4702-4735` or ioctl) | S:4728-4735, IO:1257-1266 | traced |
| `UUID` change needs `csum_seed` when any checksum feature is on | IO:1220-1224 | traced |
| `GROUP_ADD`/`GROUP_EXTEND` refuse bigalloc; `RESIZE_FS` accepts it | IO:964, 1610, 1735 | traced |
| any online resize refuses `sparse_super2`, error state, backup-sb mounts | R:69-89 | traced |
| resize with `meta_bg` and `resize_inode` both on: EINVAL | R:2062-2066 | traced |
| `lazy_itable_init` thread needs csum + rw + `INIT_INODE_TABLE` | S:4083-4086 | traced |
| `-o journal_checksum` / `async_commit` need a journal | S:5555-5563 | traced |
| `ext4_ext_migrate`/`ext4_ind_migrate` guards: see `ext4-driver-extents.md` section 7 | MG:410-440 | traced elsewhere |

## 12. Traps (a build from what an option is for would miss these)

1. **`-o nojournal` does not exist.** The mount fails with "Unknown parameter". A journal-less volume is `mkfs.ext4 -O ^has_journal` (or `noload` on a journaled fs with a clean journal). (S:1795-1881, fs_context.c:144)
2. **`s_last_mounted` is set by the first file open, not by the mount**, and not at all if the path is 64 bytes or longer. (F:911-960)
3. **A read-only mount writes nothing** into the superblock (mount count, mtime, wtime): `ext4_setup_super` returns at once for ro (S:3143), `s_wtime` is guarded by `!sb_rdonly` (S:6277). A base that needs `s_mnt_count > 0` needs a rw mount.
4. **The superblock counts are refreshed at unmount, not by every commit**; the first commit of a mount does not refresh them; a snapshot of a live volume has old counts and `RECOVER` (journal) or state 0 (no journal). (S:6283-6290, S:3164)
5. **Backups are not maintained by a plain mount**; only the label/UUID/tune/overhead ioctls and online resize touch them, and resize copies the *live* superblock (with `RECOVER`, state, mtime). (IO:188-279, R:1140-1240)
6. **Online resize may build a smaller volume than asked and may switch it to `meta_bg`** (reserved GDT exhausted), and it spaces the new tables with no gaps; the mke2fs spacing rule does not apply. (R:2061-2121, R:331-392)
7. **`init_itable` zeroes inode-table blocks** that a pre-mount field edit put beyond the used part of a group; the thread starts 0-5 s after the mount. (IA:1523-1632, S:4061)
8. **`EXT4_IOC_SET_TUNE_SB_PARAM` rewrites `s_mount_opts` on every call**, sets `s_checksum_seed` from the in-memory seed (0 without `metadata_csum`/`ea_inode`), writes the `_hi` words regardless of features, never updates `s_rev_level`, and does not store a generated hash seed. (IO:1319-1388, 1486-1508)
9. **`EXT4_IOC_SETFSUUID` is refused on a checksummed volume without `metadata_csum_seed`** (EOPNOTSUPP). (IO:1220-1224)
10. **`SETFSLABEL` reads 17 bytes** from the caller and stores 16 raw bytes; a 16-byte label has no NUL. (IO:1117-1152, 39-46)
11. **Reserved pool**: with `extent` on, a plain write stops about 2 % (at most 4096 clusters) before the disk is full even with `-m 0`. (B:624-670, S:4317-4345)
12. **Descriptor checksum failure refuses a rw mount and a ro->rw remount**; a ro mount only warns. A field edit of a descriptor must recompute `bg_checksum` (crc16 for `gdt_csum`-only, crc32c for `metadata_csum`) unless the edit is the point. (S:3433-3442, S:6768-6779)
13. **BLOCK_UNINIT groups have no on-disk block bitmap to speak of**: the kernel builds it in memory and writes it whole at first use; `INODE_UNINIT` likewise for the inode bitmap. A base that edits an uninitialised group's bitmap block is ignored until the flag is cleared. (B:524-538, IA:163-181)
14. **Without a group-descriptor checksum feature the uninit flags and `bg_itable_unused` are ignored**; bitmaps are trusted from disk. (E:3482)
15. **`ext4_free_inode` leaves `bg_itable_unused` and `INODE_UNINIT` alone**; only allocation moves them, and only upward (`ino > free`). (IA:237-364, 1218-1220)
16. **Mounting with `sb=<backup>` changes the backup copy, not the primary**, and starts from state 0. (S:5174-5180, S:3576-3602)
17. **`dir_nlink` is no longer set at runtime (v4.13+)**; `large_file` is (also on a rev-0 volume, which then becomes rev 1 through `ext4_update_dynamic_rev`). (I:5792-5828, c74148920672)
18. **The first mount after v5.18 may rewrite `s_overhead_clusters` in all superblock copies.** (S:5886, IO:2017)
19. **A time past 2106** needs the `_hi` bytes: `s_mtime`/`s_wtime` low words wrap. (S:440-446)
20. The journal-checksum feature flags in the journal superblock change at every mount from the mount options (cleared then set), so a journal made with csum v3 loses it on a mount with `nojournal_checksum` and `metadata_csum`. (S:4140-4177)

## 13. Coverage of the inputs (`ext4-driver-sb.options.tsv`)

| Option key | Section |
|---|---|
| `mkfs.ext4:-O` metadata_csum, uninit_bg, ^uninit_bg,^metadata_csum, ^metadata_csum, metadata_csum_seed, ^metadata_csum_seed | 4.1, 4.5, 10.2 B |
| 64bit, ^64bit | 4.5 (setters), 8.5 |
| extent, ^extent, bigalloc, bigalloc,extent | 5.3, 5.4, 10.2 C |
| resize_inode, ^resize_inode, meta_bg(,^resize_inode,sparse_super), ^sparse_super | 8.2, 8.5, 8.6 |
| has_journal, ^has_journal, ^orphan_file, orphan_file | 1.2, 1.6, 1.7, 2 |
| flex_bg, ^flex_bg | 5.1, 8.4 |
| dir_index, mmp | 1.5, 3, 4.5 |
| `-m=50`, `-L=`, `-b=4096`, `-I=128/256`, `-J=device`, `-E lazy_itable_init=0`, mke2fs/tune2fs flags | (writer is mke2fs/tune2fs; driver side) 6, 7.2, 7.3, 9, 10 |
| `-o`, `init_itable`, `nojournal`, `{"mount": "rw"}`, `mount=rw`, `mount=sb=<n>`, `-o sb=...`, `-o journal_dev=`, `-o journal_path=` | 1, 6, 9 |
| `-O ^has_journal` (BG-1024) | 2 |
| `EXT4_IOC_MIGRATE` | 11 (see extents trace) |
| `EXT4_IOC_SET_TUNE_SB_PARAM` (with and without `EDIT_FEATURES`) | 7.3 |
| `{"ioctl": "FS_IOC_SETFSLABEL"}` | 7.2 |
| `tune2fs:-c`, `-C` (record EXT4-SB-025) | the driver has no `-c` option; mount count 1.2; `s_mnt_count` writer list 1.2 |
| Route texts not tied to an option key: online resize, EXT4_IOC_GROUP_EXTEND/ADD/RESIZE_FS, EXT4_IOC_SETFSUUID, EXT4_IOC_SWAP_BOOT, ext4_update_dynamic_rev | 8, 7.4, 7.5, 3 |
| What was not followed | `ext4_ext_migrate` internals (other trace), `namei.c` directory checksums, `fs/crypto` dummy-encryption parsing, `fs/fs_parser.c` conversion errors, jbd2, the exact block placement of data writes, kernels before v5.18 for the tune ioctl, the origin of `EXT4_MB_USE_RESERVED` callers |
