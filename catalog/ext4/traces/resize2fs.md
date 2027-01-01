# Trace of `resize2fs`, `e2undo`, `e4defrag` builds (e2fsprogs v1.47.4, linux v7.3)

Scope: e2fsprogs `resize/` (offline and the userspace half of online), `misc/e2undo.c` and the undo file (`lib/ext2fs/undo_io.c`),
`misc/e4defrag.c` with `fs/ext4/move_extent.c`, and the kernel half of online resize (`fs/ext4/resize.c`, `ioctl.c`) because the
inputs route "resize2fs on a mounted volume" to the ext4 driver. Reuse, not repeated: mke2fs trace (layouts, G1/G2), tune2fs trace
(`-I`, undo for tune2fs), e2fsck trace, ext4-driver-extents trace. Marks: `traced` = followed in the code; `documented` = from a
comment or usage text; `unobserved` = the code does not settle it (reason given). All pointers are v1.47.4 / v7.3 unless `@tag`.
Older e2fsprogs releases and kernels (`v3.2..v5.19`, the trees `linux/v2.6.28 v3.1 v3.16 v5.2` are empty folders on this machine) were **not** read:
every "since v1.46.0" or "kernel v3.2..v5.19" statement in a route is `unobserved` here.

Notation: `R:` = `e2fsprogs:resize/`, `L:` = `e2fsprogs:lib/ext2fs/`, `K:` = `linux:fs/ext4/`.

## 0. One resize2fs run (offline), in the order that decides the bytes

| Step | Where | What | Mark |
|---|---|---|---|
| 1 | R:main.c:291-337 | getopt `d:fFhMPpS:bsz:`; `device [size]`; `?io_options` split off the name | traced |
| 2 | R:main.c:348-365 | `ext2fs_check_mount_point` decides online vs offline (mounted anywhere) | traced |
| 3 | R:main.c:367-375 | `-P`: open `O_RDONLY`, no RW flags; else `O_RDWR` | traced |
| 4 | R:main.c:408-413 | not mounted and not `-P`: `EXT2_FLAG_RW|EXCLUSIVE`; always `64BITS|THREADS`; mounted: `DIRECT_IO` | traced |
| 5 | R:main.c:400-406 | `TEST_IO_FLAGS` or `TEST_IO_BLOCK` set (and `CONFIG_TESTIO_DEBUG`, on by default: `configure.ac:423-440`): io manager = `test_io_manager` over unix | traced |
| 6 | R:main.c:414-418 | `-z`: undo_io wraps the manager (section 11) | traced |
| 7 | L:openfs.c:149 | `fs->flags |= EXT2_FLAG_MASTER_SB_ONLY` on every open (backups are not rewritten unless a tool clears it) | traced |
| 8 | R:main.c:439-467 | unmounted, no `-f`: refuse unless state clean (section 2) | traced |
| 9 | R:main.c:479 | `min_size = calculate_minimum_resize_size` (also for `-P`) | traced |
| 10 | R:main.c:515-575 | new size, clamps, limits (section 3) | traced |
| 11 | R:main.c:576-585 | stride: `-S n` or `determine_fs_stride`; **marks the superblock dirty** (R:main.c:151-152, 583) | traced |
| 12 | R:main.c:592-601 | regular file shorter than the new size: extended by writing one byte `"0"` (0x30) at `new_size*bs-1` | traced |
| 13 | R:main.c:602-657 | late guards: partition size, 64bit flags, "nothing to do", `stable_inodes` | traced |
| 14 | R:main.c:658-674 | mounted: `online_resize_fs`; else `bigalloc_check`, then `resize_fs` | traced |
| 15 | R:resize2fs.c:123-130 | read bitmaps; `s_state |= ERROR_FS`; `ext2fs_flush` of the old handle (primary superblock and primary descriptors only) | traced |
| 16 | R:resize2fs.c:133-170 | `fix_uninit_block_bitmaps`; `ext2fs_dup_handle` (new_fs); `resize_group_descriptors` (-b/-s); `move_bg_metadata`; `zero_high_bits_in_inodes`; `adjust_superblock`; `fix_uninit_block_bitmaps(new_fs)`; **last group's BLOCK_UNINIT cleared** (resize2fs.c:167) | traced |
| 17 | R:resize2fs.c:173-208 | `blocks_to_move`, `block_mover`, `inode_scan_and_fix`, `inode_ref_fix`, `move_itables` | traced |
| 18 | R:resize2fs.c:210-236 | `clear_sparse_super2_last_group`, `resize2fs_calculate_summary_stats`, `fix_resize_inode`, `fix_orphan_file_inode`, `fix_sb_journal_backup` | traced |
| 19 | R:resize2fs.c:238-246 | `ext2fs_set_gdt_csum`; `s_state &= ~ERROR_FS`; **`MASTER_SB_ONLY` cleared on new_fs**; `ext2fs_close_free(new_fs)` (the one flush that writes backups) | traced |
| 20 | R:main.c:688-702 | file longer than `new_size*bs` and a regular file: `ftruncate64` to `new_size*bs` | traced |

Phases per the file header: R:resize2fs.c:15-34.

## 1. Options and defaults

| Option / argument | Effect | Mark |
|---|---|---|
| `<image> <size>` | `parse_num_blocks2(size, s_log_block_size)` (lib/e2p/parse_num.c:17-55): no suffix = fs blocks; `K` = KiB >> log; `M G T` shift by 10 each; `s` = 512-byte sectors; two trailing characters or an unknown suffix = 0 = "Invalid new size" (main.c:518-523). `strtoull(..., 0)`: hex and octal accepted | traced |
| no size argument | `new_size = device size` (`ext2fs_get_device_size2` = file length / block size for a file); if the system page size > block size, rounded down to a multiple of page/bs (main.c:525-530); regular file: new size equals old unless the file was grown by the caller | traced (device size helper `documented`) |
| `-M` | `new_size = min_size` (ignores a size argument) | traced main.c:515-516 |
| `-P` | prints `Estimated minimum size of the filesystem: N` and exits 0 before any size logic or write | traced main.c:481-488 |
| `-f` | skips the state checks (main.c:439), the `new_size < min_size` check (570), the partition-size check (602) and `bigalloc_check` (160-169) | traced |
| `-F` | `ext2fs_sync_device(fd,1)` before open | traced |
| `-p` | progress, `RESIZE_PERCENT_COMPLETE` 0x100 | traced |
| `-S n` | `fs->stride = s_raid_stride = n`; `n >= s_blocks_per_group` refused ("Invalid stride length") | traced main.c:576-583 |
| `-d N` | `flags |= atoi(optarg)`. **`atoi("0x0008") == 0`**: a hex argument sets no flag. Bits: 1 IO, 2 BMOVE, 4 INODEMAP, 8 ITABLEMOVE, 0x10 RTRACK, 0x20 MIN_CALC (resize2fs.h:75-80). Use `-d 8` | traced main.c:308-310 |
| `-b` | `RESIZE_ENABLE_64BIT` 0x400 | traced |
| `-s` | `RESIZE_DISABLE_64BIT` 0x800 | traced |
| `-z file` | undo file (section 11). Without `-z` no undo file is made, whatever `E2FSPROGS_UNDO_DIR` says: `resize2fs_setup_tdb` is only called for `undo_file != NULL` (main.c:414); `E2FSPROGS_UNDO_DIR`/`/var/lib/e2fsprogs` is consulted only for `-z ""` | traced |
| env `RESIZE2FS_FORCE_LAZY_ITABLE_INIT` / `RESIZE2FS_FORCE_ITABLE_INIT` | choose lazy or eager inode-table zeroing; default = lazy iff `/sys/fs/ext4/features/lazy_itable_init` exists **on the machine running resize2fs** (R:resize2fs.c:940-943) | traced |
| env `RESIZE2FS_KERNEL_VERSION` | online only: emulate a kernel (section 10) | traced |
| env `E2FSPROGS_FAKE_TIME`, `SOURCE_DATE_EPOCH` | `fs->now` for `s_wtime` and moved-inode ctime; `SOURCE_DATE_EPOCH` also sets `EXT2_FLAG2_USE_FAKE_TIME` (L:openfs.c:152-160; `ext2fsP.h:29-34`) | traced |
| env `TEST_IO_FLAGS`, `TEST_IO_BLOCK`, `TEST_IO_WRITE_ABORT`, `TEST_IO_READ_ABORT`, `TEST_IO_LOGFILE` | section 7 | traced |
| mke2fs.conf | **not read** by resize2fs (no profile); every value it needs comes from the superblock, the group descriptors, the file length, the page size | traced (grep: no `profile` in resize/) |

## 2. Refusals, early returns, silent skips (offline path unless said)

| Condition | Result | Exit / write effect | Mark |
|---|---|---|---|
| open fails (not an ext2/3/4, incompatible/ro_compat feature unknown to the lib, journal_dev) | "Couldn't find valid filesystem superblock." | exit 1, nothing written | traced main.c:419-426, L:openfs.c:275-302 |
| not `-f`, unmounted, and any of: `s_state & ERROR_FS`; `!(s_state & VALID_FS)`; `s_lastcheck < s_mtime` (not with `-P`); free blocks > blocks or free inodes > inodes; `s_last_orphan != 0`; `needs_recovery` | "Please run 'e2fsck -f' first." | `goto errout` = `ext2fs_close_free` + exit 1; the handle is not dirty here, nothing written | traced main.c:439-467 |
| `s_feature_compat` has a bit outside `EXT2_LIB_FEATURE_COMPAT_SUPP` (dir_prealloc, imagic, has_journal, resize_inode, dir_index, ext_attr, sparse_super2, fast_commit, stable_inodes, orphan_file) | `EXT2_ET_UNSUPP_FEATURE` | errout | traced main.c:473-477, ext2fs.h:705-714 |
| image never mounted but `s_mtime > s_lastcheck` (any mount/unmount of the image since the last fsck) | refused as above, **a built image that was mounted to add files needs `e2fsck -f` (or `-f`) first** | exit 1 | traced |
| fresh mke2fs image: `s_mtime = 0`, `s_lastcheck = mkfs time` | passes | | traced |
| size argument parses to 0 | "Invalid new size" | errout | traced :520-524 |
| no `64bit`: `new_size == 2^32` -> `2^32-1` silently; `> 2^32` refused ("New size too large to be expressed in 32 bits") | | errout on refuse | traced :535-545 |
| `bigalloc`: `new_size &= ~(cluster_ratio-1)` silently | | | traced :548-550 |
| no `meta_bg` and `ceil(ceil((new-first_data)/bpg)/desc_per_block) + first_data_block > s_blocks_per_group` | "New size results in too many block group descriptors" | errout | traced :552-568 |
| `new_size < min_size` and not `-f` | "New size smaller than minimum (N)" | errout, no write | traced :570-575 |
| `-S` too large | "Invalid stride length" | errout | traced :577-580 |
| **after** `determine_fs_stride` (which dirtied the superblock): regular file grown; `new_size > max_size` and not `-f` ("The containing partition (or device) is only N blocks") | | errout = `ext2fs_close_free` **with a dirty superblock: primary superblock and primary descriptors are rewritten** (`s_wtime`, `s_raid_stride`) | traced :585-608, closefs.c:508-511 |
| `-b` and `-s` together | "Cannot set and unset 64bit feature." | errout (dirty flush as above) | traced :609-611 |
| `-b`/`-s` and `new_size >= 2^32` | "Cannot change the 64bit feature on a filesystem that is larger than 2^32 blocks." | errout | traced :613-618 |
| `-b`/`-s` and mounted | "Cannot change the 64bit feature while the filesystem is mounted." | errout | traced :619-623 |
| `-b` and no `extents` feature | "Please enable the extents feature with tune2fs before enabling the 64bit feature." | errout | traced :624-630 |
| no 64bit flag, `adjust_new_size` result equals current block count | "The filesystem is already N blocks long. Nothing to do!" | `success_exit` = `ext2fs_close_free`: dirty superblock flushed (primary only) | traced :632-640, :484-487 |
| `-b` and already 64bit / `-s` and already 32bit | message | success_exit | traced :642-651 |
| shrink and `stable_inodes` | "Cannot shrink this filesystem because it has the stable_inodes feature flag." | errout | traced :652-657 |
| offline `bigalloc` without `-f` | "Resizing bigalloc file systems has not been fully tested..." | **`exit(1)` directly, no close, no flush** | traced main.c:160-169, :661 |
| `adjust_fs_info`: `group_desc_count == 1` and the remainder `< overhead` | `EXT2_ET_TOOSMALL` | resize aborted after the ERROR_FS flush: **primary carries ERROR_FS, tables unchanged** | traced resize2fs.c:753-756 |
| `s_inodes_count` of used inodes > new inode count (shrink) | `ENOSPC` (adjust_superblock) | same state | traced :1145-1150 |
| inode count overflow (`ipg * groups > 2^32-1`) | size reduced by one group and retried; if still too many `EXT2_ET_TOO_MANY_INODES` | | traced :765-779 |
| `get_new_block` runs out of free blocks (shrink with too little room) | `ENOSPC` | same state (ERROR_FS set, partial moves possible) | traced :1812-1816, :1701-1731 |
| `fix_resize_inode`: `i_block[DIND] == 0` | prints "Should never happen: resize inode corrupt!" `exit(1)` | | traced :2823-2832 |

Whenever `resize_fs` returns an error, main prints "Please run 'e2fsck -fy' to fix the filesystem after the aborted resize operation." and `errout` (R:main.c:676-684). The new_fs handle is freed without a flush (resize2fs.c:264-272), so on-disk state is whatever the earlier steps already wrote.

## 3. Size computation

**`adjust_new_size`** (resize2fs.c:1044-1115, called main.c:632 when no 64bit flag): drops a trailing partial group whose size `rem = (size - first_data_block) % bpg` is non-zero and `< overhead + 50` (overhead = 2 + inode_blocks_per_group, plus `1 + desc_blocks + s_reserved_gdt_blocks` when the last group carries a backup; sparse_super2 uses `s_backup_bgs`), looping. `adjust_fs_info` repeats the same rule (resize2fs.c:715-761); so the size the volume ends with can be smaller than the one asked. Single group: too small = `EXT2_ET_TOOSMALL`. A last partial group of `rem >= overhead + 50` is kept (that is the "last group shorter than bpg" form: EXT4-ALLOC-001).

**`-M` / `-P`: `calculate_minimum_resize_size`** (resize2fs.c:3052-3323):
1. `inode_count = s_inodes_count - s_free_inodes_count`; `groups = ceil(inode_count / ipg)`.
2. `data_needed = blocks_count - sum over groups (min(bg_free_blocks_count, bpg) + group overhead)`; group overhead = `inode_blocks_per_group + 2` + 1 if the group has a superblock (always group 0) + `old_desc_blocks` if it carries descriptors (meta_bg: 1 for groups 0, 1, last of a meta group). `data_needed < n` anywhere = "file system appears inconsistent" -> returns the current size.
3. flex_bg: `flex_groups` = groups rounded up to the next multiple of `1 << s_log_groups_per_flex` (capped at group count): slack for a flex group's tables.
4. Adds groups until `data_blocks >= data_needed`; last group size = metadata + `max(remainder, 50)`; `+ first_data_block`; bigalloc `+ 2 * cluster_ratio`; at least covers `inode_table(groups-1) + inode_blocks_per_group`.
5. `extents` feature: `+ min((blocks_count - needed)/500, max(ceil(data_needed/((bs/12)-1)), inode_count))` safety margin. If `needed >= blocks_count` returns blocks_count.
Mark traced; the result for a given image is an estimate, not a closed formula: **run it only on the built image** (`-P` reads, writes nothing).

**`adjust_fs_info`** (resize2fs.c:697-1036), shared by offline and the userspace half of online:
- `ext2fs_blocks_count_set(new_size)`; **`s_overhead_clusters = 0` unconditionally** (:713). Nothing else in resize2fs or the e2fsprogs library writes it back (`grep overhead_clusters`: mke2fs.c:3716, tune2fs.c:431,1758 only). So every offline resize that reaches `resize_fs` (grow, shrink, `-b`, `-s`, `-M`) leaves `s_overhead_clusters = 0` in the primary **and** in the backups (the final flush writes backups) (EXT4-ALLOC-013: current form). Mark traced for v1.47.4; the release that introduced it is `unobserved`.
- group count `ceil((blocks - first_data_block)/bpg)`; `desc_blocks = ceil(groups / desc_per_block)`.
- `s_inodes_count = ipg * groups` (inodes per group never changes on resize).
- free blocks count adjusted by the size delta only (recomputed later by `resize2fs_calculate_summary_stats`).
- `s_r_blocks_count = (old_r * 100.0 / old_blocks) * new_blocks / 100.0` (double, truncated) (:799-803).
- inode and block bitmaps resized; block bitmap end = `groups*cpg - 1 + first_data_cluster`.
- group descriptor memory resized only when `desc_blocks` changes and the descriptor size is unchanged (:832-845).
- `adjust_reserved_gdt_blocks` (resize_inode on and `desc_blocks` changed): `s_reserved_gdt_blocks += old_desc - new_desc`, floor 0, ceiling `bs/4` (:276-290). Never refused: when the reservation reaches 0 and more descriptor blocks are needed, `blocks_to_move` moves bitmaps and inode tables instead (section 4).
- `meta_bg` on and `s_first_meta_bg > desc_blocks`: **meta_bg feature cleared**, `s_first_meta_bg = 0` (:858-862).
- sparse_super2: `s_backup_bgs[0/1]` rewritten for grow (`[0]=1` if old count was 1; `[1]=last_bg` when old < 3 groups and new > 2 or `[1]` was set) and for shrink (cleared when past the new last group; `[1]=last_bg` when `last_bg > 1` and old `[1]` was the old last group) (:868-888).

## 4. Grow (new groups)

New group `i` in `adjust_fs_info` (resize2fs.c:934-1020), values written to its descriptor:

| Field | Value | Mark |
|---|---|---|
| whole descriptor | zeroed first | traced :960 |
| `bg_flags` | cleared; if `gdt_csum` or `metadata_csum` (`ext2fs_has_group_desc_csum`): `INODE_UNINIT`, plus `INODE_ZEROED` unless lazy; `BLOCK_UNINIT` for every new group except the last | traced :964-976 |
| `bg_itable_unused` | `ipg` (csum feature on) | traced :970 |
| `bg_free_blocks_count` | `group blocks - adjblocks`, adjblocks = (1 if backup) + (`old_desc_blocks` = `desc_blocks + reserved_gdt`, or meta_bg rules) + 2 + inode_blocks | traced :974-1010 |
| `bg_free_inodes_count` | `ipg`; `bg_used_dirs_count` 0 | traced :1011-1013 |
| bitmaps and table | `ext2fs_allocate_group_table(fs, i, 0)` (L:alloc_tables.c:84-255): no flex_bg: bitmap blocks at the group start after backups (stride rule if `fs->stride`: start offset `(stride*group) % room`), table after them; flex_bg (`s_log_groups_per_flex > 0`): the three arrays are placed contiguously after the previous group's, in the first free run of the flex group; the last flex group's `table_offset` is `last_grp%flex+1` instead of `flexbg_size` (alloc_tables.c:126-139); blocks outside the group the table spills into get their group's free count reduced and **`BLOCK_UNINIT` cleared** | traced |
| checksums | `ext2fs_group_desc_csum_set` | traced |

- Inode tables of new groups: zero-filled by `ext2fs_zero_blocks2` per group **unless** `lazy_itable_init && ext2fs_has_group_desc_csum` (resize2fs.c:1176-1179, 1203): then not written at all (image bytes there stay whatever the file holds, zero in a fresh sparse file) and `INODE_ZEROED` is **not** set.
- `fix_uninit_block_bitmaps` (:590-618) rebuilds in-memory bitmaps for `BLOCK_UNINIT` groups (metadata only) before the run and again for the new fs; with csum feature off it returns at once.
- Reserved-GDT shortfall: `blocks_to_move` (:1356-1670), when `old_blocks != new_blocks` (desc + reserved) or the descriptor size changed. If `new < old` it frees the surplus blocks (cluster-aware). If `new > old`: for each existing group with a backup, the new descriptor/reserved blocks are marked (`mark_fs_metablock` :1284-1348) and any bitmap/inode-table block they overlap gets its location zeroed (`needed_blocks++`); every zeroed location is re-allocated by `ext2fs_allocate_group_table(fs, i, rfs->reserve_blocks)` (:1598), a data block in the way goes into `move_blocks`. flex_bg: all existing metadata blocks are reserved so a table is not copied over another group's.
- `block_mover` (:1763-1892): new block per moved block by `get_new_block` (first free in the new bitmap, not in `reserve_blocks`, and in `AVOID_OLD` state not an old-in-use block; desperation mode drops the last rule), copy in chunks of `inode_blocks_per_group`; bad-block inode entries for moved blocks dropped (:1806-1809).
- `inode_scan_and_fix` (:2182-2361): returns at once when `old_groups <= new_groups && no block map` (:2194-2197): a pure grow without any block move **does not scan inodes**. Otherwise for every in-use inode (or the resize inode): remap EA block (checksum rewritten with metadata_csum), rewrite block pointers/extent leaves through `ext2fs_block_iterate3` (`process_block` :1928-1966), rewrite extent-block checksums when `metadata_csum`.
- `move_itables` (:2503-2658): section 7.
- Resize inode: `fix_resize_inode` (:2807-2845), only when `resize_inode` feature: `i_blocks := 1 block`, zero the DIND block, `ext2fs_create_resize_inode` (L:res_gdt.c:82-249) re-adds every reserved GDT block and its backups; `i_size` = `(apb*apb + apb + 12) * bs` only when the DIND block is newly allocated (not the case here); `inode_dirty` is always true because the DIND was zeroed, so **`ext2fs_write_new_inode` rewrites the whole inode**: `i_atime`, `i_mtime` = now (res_gdt.c:240-241), `i_ctime` unchanged, extra part zeroed with `i_extra_isize = 32` and `i_crtime = now` (L:inode.c:1038-1074). Backup list per reserved block: groups from `ext2fs_list_backups` (1, 3, 5, 7, 9, 25, 27, 49, ... only with sparse_super; every group without) below `group_desc_count`.
- Summary stats (:2919-2999) recompute `bg_free_blocks_count`, `s_free_blocks_count`, `bg_free_inodes_count`, `s_free_inodes_count` from the bitmaps (an uninit inode group counts as all free).
- `fix_sb_journal_backup` (:3005-3026): internal journal: `s_jnl_blocks[0..14] = journal inode i_block`, `[15] = i_size_high`, `[16] = i_size`, `s_jnl_backup_type = 1`, on **every** resize that completes, even a pure grow.
- `fix_orphan_file_inode` (:2884-2914): `orphan_file` and `metadata_csum`: each orphan-file block whose `ob_checksum` differs from the recomputed value is rewritten (only after a move changed inode/generation/block).
- `ext2fs_set_gdt_csum` (L:csum.c:823-870), once at the end for every group when `gdt_csum`/`metadata_csum`: `BLOCK_UNINIT` set if `bg_free_blocks_count == bpg` and not the last group; `INODE_UNINIT` set and `itable_unused = ipg` if `bg_free_inodes_count == ipg`, otherwise `INODE_UNINIT` cleared and `itable_unused = ipg - last_used_inode_in_group`. `INODE_ZEROED` never touched here. So a grow can also flip flags of **old** groups (a group whose inodes are all free becomes `INODE_UNINIT`).
- Bitmap write (L:rw_bitmaps.c:55-181; flush calls it): block bitmap block buffer starts all `0xFF`, the group's bits are copied in (`clusters_per_group/8` bytes), **last group: every bit from `nbits` to `bs*8` set** (`nbits = (blocks - first_data) % bpg`, in clusters; only when non-zero); inode bitmap buffer starts all `0xFF`, `(ipg+7)/8` bytes copied (bytes past that stay `0xFF`); bitmaps of `BLOCK_UNINIT`/`INODE_UNINIT` groups (csum features) are **not written** (:94-96, 137-139) so those blocks keep whatever bytes they had; csums stored in the descriptor (`ext2fs_block_bitmap_csum_set`).

## 5. Shrink

- `adjust_fs_info` returns early after `free_gdp_blocks` (:894-902): descriptors of removed groups are **not zeroed**; their old bitmap and table blocks (still inside the new size) are freed in the new bitmap and reserved against reuse (:636-691).
- `blocks_to_move` shrink part (:1397-1449): any group's bitmap or table at/after `new_size` is reallocated (`ext2fs_allocate_group_table`, location zeroed first); every in-use block `>= new_size` that is not group metadata goes to `move_blocks` (groups with `BLOCK_UNINIT` skipped as a whole). `reserve_sparse_super2_last_group` (:2715-2802) for sparse_super2.
- `inode_scan_and_fix`: inodes numbered above `new_groups * ipg` get a **new inode number** (`ext2fs_new_inode` in the new fs), `i_ctime = now` (except EA inodes), written to the new slot (:2250-2290); block pointers remapped; directory blocks queued. `inode_ref_fix` (:2436-2480) rewrites directory entries through the inode map; **every directory that had an entry changed gets `i_mtime = i_ctime = now`** (:2424-2431); with `metadata_csum` every directory block of a directory whose inode was not in the old map is rewritten (:2403-2405).
- Descriptor blocks: `desc_blocks` smaller than before: `resize_mem` shrinks the in-memory array only if it changed, and `s_reserved_gdt_blocks` grows by the difference (cap `bs/4`); freed descriptor blocks become reserved GDT blocks, rewritten by `fix_resize_inode`. If `desc_blocks` is unchanged, descriptor slots past `group_desc_count` keep their old bytes (including stale checksums) in the descriptor block written by `ext2fs_flush2` (closefs.c:398-401 writes `desc_blocks` whole blocks from `fs->group_desc`; `dupfs.c:70` copies the whole old array) (traced; the unzeroed slots in the final image are `unobserved` only in that no run was made).
- After a successful shrink the image **file is truncated** (R:main.c:688-702; `ftruncate64`) to `new_size * block_size` when it was longer and is a regular file. A record that says "resize2fs leaves the image file as it is" is wrong for v1.47.4 (the quoted `main.c:518` is the size parse). Truncation is skipped for a block device and when `new_file_size` overflows `st_size` (:593-595, fd set to -1).

## 6. `-b` / `-s` (64bit conversion)

- Forces `new_size = blocks_count` (main.c:532-534): the volume size never changes; `adjust_new_size` is skipped.
- `resize_group_descriptors` (:293-352): `-s`: clear `64bit`, `s_desc_size = EXT2_MIN_DESC_SIZE` = **32** (ext2_fs.h:280; note mke2fs without 64bit leaves `s_desc_size = 0`); `-b`: set `64bit`, `s_desc_size = 64`. If the size is unchanged returns (nothing to convert). Otherwise rebuilds the descriptor array with each descriptor copied over `min(old,new)` bytes (zero high half when widening; the high fields are dropped when narrowing), `desc_blocks = ceil(old_groups / new_desc_per_block)`, recomputes every group checksum, `adjust_reserved_gdt_blocks` (resize_inode: reserved GDT blocks absorb the change: `-b` consumes them, floor 0; `-s` returns them, cap `bs/4`).
- `move_bg_metadata` (:355-478): builds old/new maps of superblock+GDT blocks; any bitmap or inode-table block of a group that overlaps a newly claimed GDT block gets its location zeroed so `blocks_to_move` reallocates it (cluster-aware free of blocks no longer metadata); this is where `-b` with `^resize_inode` (or reserved GDT exhausted) forces table moves.
- `zero_high_bits_in_inodes` (:519-585): `-b`/`-s` only, skipped for `s_creator_os == EXT2_OS_HURD`; for each in-use inode: `l_i_file_acl_high := 0` if non-zero, and extent leaves with `e_pblk > 2^32` have the high bits masked (`> 2^32` not `>=`: an extent at exactly 2^32 is left).
- Everything else is the normal path (blocks, inodes, `set_gdt_csum`, final flush with backups). `-b` needs `extents`; both refuse volumes `>= 2^32` blocks and mounted volumes (section 2).
- Ordering note: `-b` on a volume whose group count makes the doubled descriptors need more blocks than `reserved_gdt` can absorb and has `flex_bg` moves tables inside the flex group; the minimal case (`^resize_inode`, one group) is handled the same way. Block counts/numbers for the build are the builder's choice.

## 7. Aborting inside the run: `-d`, `test_io`, `move_itables` (EXT4-VAL-GROUP-002, -937, EXT4-STATE-006)

**Debug output.** `RESIZE_DEBUG_ITABLEMOVE` (8) prints, **for every group `0..min(old,new)-1` in order, moved or not,** `Itable move group %d block %llu->%llu (diff %lld)` (resize2fs.c:2566-2571, printed before the `if (!diff) continue`), and `%d blocks of zeros...`; so the lines are not "the groups that move": groups with `diff == 0` print too. The line list is printed only if `to_move > 0` (:2547-2550 returns first when no table moves). The flag must be given as decimal (`-d 8`), see section 1. Printing is compiled in on Linux (`RESIZE2FS_DEBUG` defined for `__linux__`, :40-42). `-d 2` prints `Moving N blocks a->b` (:1851-1857) and the "Number of free blocks" line (:178-184); `-d 4` prints inode moves.

**test_io abort** (L:test_io.c:125-137, 187-206, 357-382, `write_blk64`):
- `TEST_IO_BLOCK` (`strtoul(value, NULL, 0)`: hex accepted) selects one block number; **only a write whose *start* block equals it counts** (`data->block == block`); a multi-block write that merely covers it does not.
- `TEST_IO_WRITE_ABORT=n`: `--write_abort_count == 0` -> `test_abort`: flush the backing channel (everything written so far is on the file), print "Aborting due to I/O to block N", `abort()`. **The default is 0, so unset or 0 never fires** (the counter goes to -1). `=1` fires on the first matching write, **after** it returned (data durable).
- `TEST_IO_READ_ABORT` is the same for `read_blk64` (default 0 = never).
- `TEST_IO_FLAGS` bits: 1 read log, 2 write log, 4 set_blksize, 8 flush, 0x10 dump block, 0x20 set_option, 0x40 discard, 0x80 readahead, 0x100 zeroout (test_io.c:73-81). Setting any value (even 0) switches resize2fs to `test_io_manager` (main.c:401). Logs go to stderr unless `TEST_IO_LOGFILE`.
- `test_io` has **no error injection**: it can only log and abort. The "failing I/O" in a removed case route 1 has no counterpart here (unobserved elsewhere).
- `abort()` skips `atexit` handlers: with `-z` the undo file keeps `state` without FINISHED (undo_io.c:812-813 only on `undo_close`; the `undo_atexit` force-close path, :690-692, is an atexit handler) (unobserved whether the atexit handler ran).
- unix_io caches writes; `test_abort` calls `test_flush` first (:132), which flushes the backing manager, so the aborted-on write is on the file (traced). Writes done through `write_byte` (the primary superblock, closefs.c:223) never match `TEST_IO_BLOCK`.

**What is on disk at each stop in `move_itables`** (:2503-2658; only reached if some `inode_table_loc(old) != inode_table_loc(new)` for a group `< min(old,new)` count):
1. Before it: the primary superblock has `ERROR_FS` (flushed at :130 with the *old* geometry), descriptors old, **backups untouched** (MASTER_SB_ONLY).
2. `rfs->old_fs->flags |= MASTER_SB_ONLY` (:2559). For group `i` in order, `diff = new - old` (negative clamps to 0): read the whole old table; count trailing zero blocks `n`; `num = ipb` (or `ipb - n` when `n > diff`); **write `num` blocks at `new_blk`** (this write is the stop point of route "after the copy, before the pointer"); if `n > diff` also write `diff` zero blocks at `old + ipb`; free the old table's blocks in the new bitmap (cluster-aware); **then `ext2fs_inode_table_loc_set(old_fs, i, new_blk)`, `ext2fs_group_desc_csum_set`, `ext2fs_flush(old_fs)`** (primary superblock + primary descriptors of the old handle, no backups) (:2634-2637).
3. So after group `k` (1-based among moved) the primary descriptor table names new tables for the first `k` moved groups and old ones for the rest; the primary superblock is the *old* one (old counts) plus `ERROR_FS`; the new-location copies of later groups are untouched until their turn. A stop on the first write to group `k+1`'s `new_blk`: groups `1..k` flushed; group `k+1`'s copy written, pointer not updated (route 1 of RESIZE-958 corresponds to `k = 0`).
4. After the loop: `mark_table_blocks(fs, fs->block_map)` and `ext2fs_flush(fs)` (new handle, still MASTER_SB_ONLY: primary only, new geometry but `ERROR_FS` still set) (:2646-2647).
5. The block bitmaps and `bg_free_*` counts on disk are not rewritten between the flushes in step 2 unless a flush's `write_bitmaps` runs: `ext2fs_flush2` calls `fs->write_bitmaps` first (closefs.c:316-320), which writes only if a bitmap dirty flag is set; the old handle's bitmaps were loaded by `ext2fs_read_bitmaps` and not marked dirty after `block_mover`'s writes to the *new* fs, so assume unchanged (unobserved: not run).

**Where the final flush can stop** (closefs.c:382-446), a removed case: order inside `ext2fs_flush2` is `write_bitmaps`, then for each group `i` in order: backup superblock (not group 0, only when `!MASTER_SB_ONLY`, here cleared), then the descriptor blocks (primary at group 0 `old_desc_blk` with `desc_blocks` blocks, backups after each backup superblock; meta_bg: one block), then `io_channel_flush`, then the **primary superblock last** (`write_primary_superblock`, changed 16-bit words only). A stop after the descriptor loop and before the primary superblock leaves new descriptors (including the new groups) beside the **old primary superblock** (old `s_blocks_count`, `s_inodes_count`, `ERROR_FS` set) and **new backup superblocks**. Block bitmaps of the new fs are written before all of this. (traced)

**`EXT4-STATE-006`** (kill after the superblock flush): the flush at :130 is the first write that changes anything: `s_state |= ERROR_FS` (0x2) and `s_wtime`; no group descriptor value changes; backups untouched. Exact bytes of the stop are timing: `unobserved`.

## 8. What `ext2fs_flush2` leaves (every offline run ends in one; a removed case/046/086/087/089)

| Item | Value | Mark |
|---|---|---|
| `s_wtime` / `s_wtime_hi` | `ext2fs_set_tstamp(s_wtime, now)`: low 32 bits to `s_wtime`, `(seconds >> 32) & 3` to `s_wtime_hi` (ext2fs.h:635-640, 653; `now` = `E2FSPROGS_FAKE_TIME`/`SOURCE_DATE_EPOCH` if set, else `time(NULL)`). Written in the primary and in every backup (the flush sets it before copying). **No other timestamp field is touched**: not `s_lastcheck`, `s_mtime`, `s_mkfs_time`. A route that says resize2fs sets `s_lastcheck_hi` is wrong: only `s_wtime_hi` | traced closefs.c:304 |
| backups | written only if `MASTER_SB_ONLY` is clear: the final flush of `resize_fs` (clears it on new_fs, :243). Every intermediate flush (:130, `move_itables`, error exits) is primary-only | traced |
| backup content | whole superblock of the moment, with `s_state & ~EXT2_VALID_FS` (so 0 for a clean fs; ERROR_FS stays if set), `journal_needs_recovery` cleared, `s_block_group_nr = min(group, 65535)`, `s_checksum` recomputed (closefs.c:253-271, 327-328) | traced |
| backups of `s_last_orphan`, orphan-file fields, `s_mmp_*`, `s_kbytes_written` | copied unchanged from the in-memory superblock (the flush does not clear them) | traced (no clearing code in closefs.c) |
| primary | `s_state` and `feature_incompat` restored to the values on entry (closefs.c:427-429), so `needs_recovery` and VALID_FS as before (with `-f` on a dirty-journal volume the primary keeps `needs_recovery`, the backups lose it) | traced |
| backup locations | groups with a superblock by `ext2fs_bg_has_super` (sparse_super: 0, 1, powers of 3, 5, 7; sparse_super2: `s_backup_bgs`); at `group*bpg + first_data_block`; descriptors right after it | traced L:closefs.c:36-130 (mke2fs trace 12.1) |
| `s_kbytes_written` | **only if already non-zero**: `+= bytes_written of the io stats >> 10`, plus `(desc_blocks+1)/(bs/1024)` unless `SUPER_ONLY` (closefs.c:496-507) | traced |
| group descriptors | primary table at group 0, `desc_blocks` blocks from `fs->group_desc` | traced |

## 9. MMP (EXT4-VAL-SUPER-003)

`ext2fs_open2` with RW or EXCLUSIVE and `mmp` feature calls `ext2fs_mmp_start` (L:openfs.c:516-525; not for `-P`, which sets neither flag). Start: read the MMP block; seq `CLEAN` -> go on; seq `FSCK` (0xE24D4D50) -> `EXT2_ET_MMP_FSCK_ON`, open fails; seq > FSCK -> `EXT2_ET_MMP_UNKNOWN_SEQ`; other seq -> sleep `min(2*interval+1, interval+60)`, re-read, fail if changed. Then write a new random seq (`ext2fs_mmp_new_seq`, below 0xE24D4D50), hostname into `mmp_nodename`, device name into `mmp_bdevname`, **sleep `min(2*interval+1, interval+60)` again** (interval = `max(s_mmp_update_interval, 5)`: at least 11 s total), re-read, then write `mmp_seq = EXT4_MMP_SEQ_FSCK`. So an interrupted offline resize leaves the MMP block with seq `0xE24D4D50` (`mmp_time` from the last `ext2fs_mmp_update2`), a completed one `0xFF4D4D50` (CLEAN, `ext2fs_mmp_stop` at close, mmp.c:399-439; `dup_handle` copies `mmp_buf`/`mmp_cmp`, dupfs.c:93-113). `mmp_nodename` is `gethostname()`, `mmp_bdevname` the path given. A stop between the two MMP writes is timing; `unobserved`.

## 10. Online resize (EXT4-ALLOC-001, -049, EXT4-BG-001 r3, -091, -1049, -7100, -7101, EXT4-ALLOC-013)

**Userspace** (R:online.c:51-287; main.c runs all checks of section 2 except the unmounted-only state checks first):
- Refusals: sparse_super2 and no `/sys/fs/ext4/features/sparse_super2` -> exit 1 (:79-84); shrink -> "On-line shrinking not supported" exit 1 (:89-92); if `/sys/fs/ext4/features/meta_bg_resize` is absent or `RESIZE2FS_KERNEL_VERSION < 3.7.0`: no `resize_inode` and a descriptor-block increase -> "Filesystem does not support online resizing"; new desc blocks `> desc_blocks + s_reserved_gdt_blocks` -> "Not enough reserved gdt blocks for resizing"; sizes `> 2^32-1` -> "Kernel does not support resizing a file system this large" (:109-132).
- `RESIZE2FS_KERNEL_VERSION < 3.3.0` forces the old interface (no `EXT4_IOC_RESIZE_FS`).
- Normal path: `ioctl(fd, EXT4_IOC_RESIZE_FS, &new_size)` on the mount point; success -> return 0; **resize2fs writes nothing to the device itself**. `new_size` is in blocks of the volume, after main.c's clamps (`adjust_new_size`, main.c:632, runs for every non-64bit-flag case, mounted or not).
- Fallback only on `ENOTTY`/`EINVAL`: `EXT2_IOC_GROUP_EXTEND` for the last group, then `ext2fs_dup_handle`, `ext2fs_clear_feature_flex_bg(new_fs->super)` **on the userspace copy only** (online.c:213), `adjust_fs_info`, one `EXT2_IOC_GROUP_ADD`/`EXT4_IOC_GROUP_ADD` per new group with the userspace-chosen bitmap/table locations (non-flex layout) and `reserved_blocks = percent * blocks / 100`. So the flex-less layout of new groups belongs to the legacy-ioctl path only.

**Kernel, `EXT4_IOC_RESIZE_FS`** (K:ioctl.c:1735-1773, K:resize.c): `ext4_resize_begin` (K:resize.c:46-96): needs `CAP_SYS_RESOURCE`; `s_reserved_gdt_blocks != 0` without `resize_inode` -> `EFSCORRUPTED`; mounted from a backup superblock -> `EPERM`; `s_mount_state & ERROR_FS` -> `EPERM`; `sparse_super2` -> `EOPNOTSUPP`; one resize at a time (`EBUSY`). Then `ext4_resize_fs` (K:resize.c:1996-2192): last block must be readable (`ENOSPC`); bigalloc size trimmed to a cluster silently; shrink -> `EINVAL`; `resize_inode` with `meta_bg` -> error `EINVAL`; new descriptor blocks beyond `o_desc_blocks + s_reserved_gdt_blocks` -> size cut back to what the reservation allows, then retry after `ext4_convert_meta_bg` (K:resize.c:1909-1990: clears `resize_inode`, sets `meta_bg`, `s_first_meta_bg`); without `resize_inode` and `meta_bg` and more descriptor blocks needed -> converts to meta_bg too; a last group too small for its own metadata (`first + overhead + 2 + itb + cluster_ratio >= n_blocks`) is dropped (size reduced to the group start).
- Per flex batch: `ext4_setup_next_flex_gd` (K:resize.c:1625-1685): each new group's flags `BLOCK_UNINIT | INODE_UNINIT` (+ `INODE_ZEROED` if the volume is mounted without `init_itable`) when the volume has a descriptor checksum, else `INODE_ZEROED`; **last group's `BLOCK_UNINIT` cleared**; a partial last group gets `blocks_count = last+1`. `ext4_alloc_group_tables` (K:resize.c:303-420) places the bitmaps and tables of the batch contiguously after each group's own backup+GDT+reserved blocks, **honouring flex_bg size** (`flexbg_size` from `s_log_groups_per_flex`; batches are one flex group), and clears `BLOCK_UNINIT` of every group a bitmap/table landed in (`uninit_mask`, only when `flexbg_size > 1`). `ext4_setup_new_descs` (K:resize.c:1338-1398): descriptor zeroed, bitmap/table locations, free counts, `itable_unused = ipg` with csum, flags as above, checksum. `ext4_update_super` (K:resize.c:1418-1529): adds blocks/inodes/free counts, `s_r_blocks_count += r% * new_blocks`, and recomputes `s_overhead_clusters` (`ext4_calculate_overhead` or bigalloc add; **the field is written in the superblock buffer**, :1520-1521). `ext4_resize_end(sb, true)` -> `ext4_update_overhead(force)` writes `s_overhead_clusters` into the primary and every backup (K:resize.c:98-105, K:ioctl.c:2017-2028). So at v7.3 an `EXT4_IOC_RESIZE_FS` grow stores a non-zero overhead; `EXT4_IOC_GROUP_EXTEND` (`ext4_resize_end(sb, false)`, ioctl.c:1633) and the legacy `GROUP_ADD` path do not go through `ext4_resize_end(true)`. Whether older kernels (v3.2..v5.19) left the field alone: `unobserved` (not read).
- Backups: `update_backups` (K:resize.c:1140-1240) after each flex group: copies the **in-memory** superblock `es` (as mounted: `needs_recovery`, `s_last_orphan`/orphan-file fields, `s_state` as the running kernel has it) over each backup group's block at `group*bpg + first_block_of_group0` (`meta_bg == 0`) with `memcpy` of 1024 bytes and **zero fill of the rest of the block** (so bytes 1024.. of a backup superblock block are zero on 4 KiB-block volumes), then `s_block_group_nr = group` (no 65535 cap) and a new checksum when `has_super && backup_block == first_block`; also the new GDT blocks to all backups (`meta_bg` variant: the next group's `has_super` slot). Only groups below the *current* `s_groups_count` are written; backups of groups added later are written by the later batch. If a backup write fails the primary `s_state` loses `VALID_FS` (:1233-1239).
- Resize inode on a grow that adds descriptor blocks: `add_new_gdb` / `reserve_backup_gdb` (K:resize.c:819-1100; `le16_add_cpu(&es->s_reserved_gdt_blocks, -1)` at :935 per new descriptor block); read only for that line, the exact resize-inode `i_blocks` result is `unobserved`.
- After the ioctl: `jbd2_journal_flush` (journal emptied, `needs_recovery` clear on disk at that moment) and `ext4_register_li_request` for lazy init of the new groups when `init_itable` (K:ioctl.c:1754-1766).
- `EXT4_IOC_GROUP_EXTEND` (K:ioctl.c:1597-1637, K:resize.c:1834-1896): bigalloc refused (`EOPNOTSUPP`), only the remaining blocks of the last group; `last == 0` -> `EPERM`; `ext4_group_extend_no_check`: `s_blocks_count`, `s_free_blocks_count`, one superblock write and `update_backups` of the superblock; **no overhead update**, no descriptor write other than via `ext4_group_add_blocks`.
- `EXT4_IOC_GROUP_ADD`: non-sparse volume at a descriptor-block boundary -> `EPERM` ("Can't resize non-sparse filesystem further"); `reserved_gdb || gdb_off == 0` needs `resize_inode` and non-zero `s_reserved_gdt_blocks` (K:resize.c:1700-1765).

Online resize options that appear in the inputs (`resize2fs on a mounted volume`): the kernel writes everything; mount state (`needs_recovery` present on disk while mounted and journaled) is the volume's, not resize2fs's. **Kernel config and mount options** (lazy init, `init_itable`) decide `INODE_ZEROED`: `unobserved` for a given build host.

## 11. Undo: `resize2fs -z`, `e2undo` (lib/ext2fs/undo_io.c, misc/e2undo.c)

- File layout: block size `tdb_data_size` (set by the first `set_blksize` before any write, undo_io.c:852; or `tdb_data_size` io option, 1 KiB..1 MiB); block 0 header (`E2UNDO02`, `num_keys`, `super_offset` = block 1, `key_offset` = block 2 first key block, `block_size`, `fs_block_size`, `sb_crc` crc32c of the fs superblock, `state`, `f_compat` bit 1 = `fs_offset` valid, `fs_offset`, `header_crc` crc32c of the preceding bytes); block 1 = the **on-disk filesystem superblock copy with `s_magic` inverted** (so no tool mistakes the undo file for a filesystem); block 2.. = key block (magic 0xCADECADE, crc32c of the block with `crc=0`, keys `{fsblk, blk_crc, size}`, `KEYS_PER_BLOCK = bs/16 - 1`) then data blocks, repeating (e2undo.c:36-110; undo_io.c:71-160).
- When it is written: before a block is first overwritten the old content of the `tdb_data_size` chunk is read from the device and appended (keys merge adjacent chunks up to 512 blocks); **each time, `write_undo_indexes(data, 0)` rewrites the key block, the header (state = 0) and block 1 with the superblock as it is on the device at that moment** (undo_io.c:188-267, 469). Only `undo_close` sets `state = E2UNDO_STATE_FINISHED` (0x1), unless env `UNDO_IO_SIMULATE_UNFINISHED` is set (then the file is closed unfinished: a deterministic "interrupted" undo file) (undo_io.c:812-814). A killed process leaves state 0 and a block-1 superblock from just before the last logged write.
- `e2undo [-f] [-h] [-n] [-o off] [-v] [-z undo2] undo device` (e2undo.c:301-660): `-h` dumps the header and exits 1; wrong magic -> exit 1; header crc, block-size limits, unknown incompat/rocompat bits refused unless `-f`; mounted device -> exit 1; opens the device RW unless `-n`; **superblock check (skipped by `-f`): the device superblock must equal the stored one byte for byte (after un-inverting `s_magic`) and its crc must match `sb_crc`** — an undo file only applies to the state the operation *ended* in; every key block and data crc is verified unless `-f`; keys sorted by fs block; replay writes each saved chunk (`io_channel_write_blk64`). `-z` makes e2undo log its own undo file (not the same file as the input). After replay: unfinished undo file -> `force = 1` + "Incomplete undo record; run e2fsck."; if `force`, `csum_error` or `io_error` and not `-n`: reopen, **clear `VALID_FS`** (and **set `ERROR_FS` on csum/io errors**), flush (primary only, backups untouched since MASTER_SB_ONLY): so a forced or unfinished replay leaves `s_state` = 0 or 2. Exit code = `csum_error`. (traced)
- Which block the undo file stores for each overwritten region is the **original** content (first overwrite only, `written_block_map`), so `e2undo` restores the pre-operation bytes at the chunk granularity (`tdb_data_size`), not the intermediate states (traced undo_io.c:372-378).
- tune2fs `-z` / `-I` is covered by the tune2fs trace; the stage-by-stage claim in a removed case route 0 (that a SIGKILL leaves a restorable file whose stored superblock matches) is **not** implied by this code: after SIGKILL block 1 holds the superblock before the last undo-logged write, which can differ from the device's final superblock, and then `e2undo` without `-f` prints "The file system superblock doesn't match the undo file." (e2undo.c:149-165, 199-203) (traced; the run itself unobserved).

## 12. e4defrag and `EXT4_IOC_MOVE_EXT` (no input route names an e4defrag option; inputs only name the ioctls in a removed case)

`e4defrag [-v] [-c] target...` (misc/e4defrag.c:1671-2035). e4defrag never writes metadata itself: it opens the filesystem read-only (`ext2fs_open`, :1803, root only, to read `s_blocks_per_group`, `s_feature_incompat`, `s_log_groups_per_flex`) and moves data with the kernel.
- Accepts: a file, a directory (`FTW_PHYS|FTW_MOUNT`), or a block device (looked up in the mount table). The target must be on a **mounted** filesystem whose `statfs.f_type == EXT4_SUPER_MAGIC` **and** whose `/etc/mtab` entry type is the string `ext4` (:257-316); an ext2/ext3 *mount* of the same image is refused ("Filesystem is not ext4 filesystem") (traced).
- Skipped silently (printed only with `-v`): `lost+found` under the mount point, non-regular files, size 0, `st_blocks <= st_blksize/512` (one block), no free space for the file (`f_bfree` root / `f_bavail` non-root `< blocks`), file of another user when not root, file with a write lock, `fsync` failure (:1429-1510, 510-566).
- `get_best_count`: best extent count = `ceil(blocks / (bpg * flex_size))` with `flex_bg`, `ceil(blocks / bpg)` without; non-root cannot read the superblock so best = 1 (:1001-1018; `blocks_per_group == 0` -> 1). A file with `file_frags_start <= best` is reported OK without a move (:1514, 1603).
- Donor: `"<file>.defrag"` created `O_EXCL`, mode 0400, **unlinked at once**, `fallocate(0, ...)` per logical group of the original (:1527-1569); a donor whose physical region count is not better (`orig_physical_cnt <= donor_physical_cnt`) is not used (:1603-1619). `-c` only counts (`file_statistic`), `-v` is the detail flag; there are no other options (`getopt "vc"`).
- `call_defrag` (:1302-1391): per donor extent `ioctl(fd, EXT4_IOC_MOVE_EXT, {orig_start = donor_start = logical, len})` after a `mincore` page probe and followed by `sync_file_range` + `fadvise(DONTNEED)`. `ENOTTY` prints "At least 2.6.31-rc1 of vanilla kernel is required".

Kernel (`K:ioctl.c:1639-1674`, `K:move_extent.c`): file opened `FMODE_READ|WRITE`, donor `FMODE_WRITE`, same sb (`EXDEV`); `ext4_move_extents` locks both inodes, then `mext_check_validity` (:416-510): same inode, other fs or non-regular -> `EINVAL`; **bigalloc -> `EOPNOTSUPP`**; DAX; data-journalling (`journal_data` mount or flag) -> `EOPNOTSUPP`; encrypted -> `EOPNOTSUPP`; **either inode not `EXTENTS_FL` -> `EOPNOTSUPP`**; donor setuid/setgid -> `EINVAL`; donor immutable/append -> `EPERM`; swap file -> `ETXTBSY`; quota file -> `EOPNOTSUPP`; i_size 0 on either -> `EINVAL`. `mext_check_adjust_range` (:517-559): `orig_start` and `donor_start` must agree modulo `PAGE_SIZE/block_size` blocks (`EINVAL`), nothing `>= EXT_MAX_BLOCKS` (2^32-1), `len` clamped to each file's EOF in blocks, 0 -> `EINVAL`. Per extent (`mext_move_begin` :197-257): donor hole or delalloc -> skipped; both unwritten -> extents swapped with no data copy (`MEXT_MOVE_EXTENT`); else data copied through the page cache and `ext4_swap_extents` exchanges the mappings (`ext4_swap_extents` in extents.c: not read, `unobserved` for its i_blocks/ctime effects). On success `ext4_discard_preallocations` of both inodes. Journalled: `ext4_fc_mark_ineligible(EXT4_FC_REASON_MOVE_EXT)`. Result forms are ordinary extent files; the e4defrag run adds no on-disk structure of its own. (traced except `ext4_swap_extents`)

`EXT4_IOC_SWAP_BOOT` (a removed case, not an e4defrag call: no program under `misc/` or `resize/` issues it; `contrib/ext4-ioc.c` matches the name, not read): K:ioctl.c:375-527. Target must have `i_nlink == 1`, be regular, not a swap file, not encrypted, not `journal_data`, no inline data (`EINVAL`); not read-only/append/immutable, owner or capable, **and `CAP_SYS_ADMIN`** (`EPERM`). The boot-loader inode 5 is initialised first if it was never used (`is_bad_inode || !S_ISREG`: mode `S_IFREG` only, links 1, uid/gid 0, `i_size 0`, `EXTENTS_FL` set if the fs has `extent` with an empty tree, else `i_data` zeroed). Then `swap_inode_data` swaps `i_data` (60 bytes), `i_atime`, `i_mtime`, `i_version`, `i_disksize`, `i_size`, and the flag bits `HUGE_FILE_FL|EXTENTS_FL`; `i_ctime` of both = now; both `i_generation` get random values and the checksum seed is recomputed; `i_blocks`/`i_bytes` are swapped by assignment and quota is charged by the difference (the boot-loader inode is excluded from quota). (traced)

## 13. How each input option or operation maps to the code

| Input key | Used by | Behaviour that matters | Section |
|---|---|---|---|
| `<new size argument>` | EXT4-VAL-GROUP-023 | shrink 64 MiB -> 32M: `32M` = 32768 blocks of 1 KiB (default mke2fs `small` block size) or 8192 of 4 KiB; **image file truncated**; `s_overhead_clusters = 0`; `s_r_blocks_count` scaled by the original percent; descriptors of removed groups left in the descriptor block | 1, 3, 5 |
| `<image> 4294967296` | EXT4-VAL-GROUP-024 | no suffix = blocks; clamp to `2^32-1` (main.c:536-538) happens **before** the descriptor-count check and `adjust_new_size`; without `meta_bg` the check `desc_blocks + first_data_block > bpg` (descriptors are 32 bytes without 64bit) refuses 1 KiB-block volumes (524288 groups / 32 per block = 16384 descriptor blocks > 8192) and passes 4 KiB-block ones (131072 groups / 128 per block = 1024 blocks <= 32768); the sparse file is extended to `new_size*bs` by one byte write; so the volume must have been made with 4 KiB blocks (or `meta_bg`) | 2, 3 |
| `mkfs.ext4:-O ^64bit` | EXT4-VAL-GROUP-024 | the `2^32` clamp applies only without 64bit | 2 |
| `mkfs.ext4:-O 64bit` | EXT4-ALLOC-013 | growth beyond `2^32` blocks allowed only with 64bit; `s_blocks_count_hi` written; inode total capped at `2^32-1` by dropping groups (adjust_fs_info:765-779); resize_inode reservation drops to 0 and tables move when descriptor blocks grow past the reserve (section 4); the file is extended sparsely; whether an offline run over `2^32` blocks finishes in reasonable time is `unobserved` | 3, 4 |
| `mkfs.ext4:-O bigalloc` | EXT4-BIGALLOC-001 | offline needs `-f`; `new_size &= ~(ratio-1)`; kernel online resize refuses `GROUP_EXTEND`, trims for `RESIZE_FS`; resize2fs never leaves a non-cluster-aligned `s_blocks_count` (main.c:548-550). The field edit that does is a build method | 2, 10 |
| `mkfs.ext4:-O resize_inode` | EXT4-RESIZE-001 | `s_reserved_gdt_blocks` adjusted by `old_desc - new_desc`, floor 0, cap `bs/4` (:276-290); the resize inode rebuilt on every run (section 4) | 3, 4 |
| `mkfs.ext4:-b 4096` | EXT4-BG-001 | kernel backups at `group*bpg`, offset 0 of the block (`first_data_block = 0`), rest of the block zeroed | 10 |
| `mkfs.ext4:-O mmp` | EXT4-VAL-SUPER-003 | section 9 | 9 |
| `mkfs.ext4:-O has_journal`, `orphan_file`, `^orphan_file` | EXT4-BG-001, 7100, 7101 | online: kernel copies the live superblock; offline: backups lose `needs_recovery`, keep `s_last_orphan` and the orphan-file inode field; `fix_orphan_file_inode`; `fix_sb_journal_backup` | 4, 8, 10 |
| `mkfs.ext4:-O uninit_bg` | EXT4-ALLOC-001, 049 | flags after offline: set_gdt_csum recomputation; online: `BLOCK_UNINIT\|INODE_UNINIT` per new group, last group's `BLOCK_UNINIT` cleared; `INODE_ZEROED` depends on `init_itable` (online) or lazy (offline) | 4, 10 |
| `mkfs.ext4:-O flex_bg` | a removed case, EXT4-ALLOC-001 | new-group tables placed contiguously in the flex group; the userspace `clear flex_bg` applies only to the legacy ioctl path | 4, 10 |
| `-d 0x0008`, `env TEST_IO_BLOCK`, `env TEST_IO_WRITE_ABORT` | EXT4-VAL-GROUP-002 | `atoi("0x0008") = 0`; `TEST_IO_BLOCK` matches the *start* block of a write; `WRITE_ABORT` defaults to never; the Itable-move lines list every group | 7 |
| `mkfs.ext4:-I 128`, `tune2fs:-I 256` | a removed case | tune2fs trace; undo file facts in section 11 | 11 |
| `-z <undo>` / `e2undo` | a removed case | section 11 | 11 |

## 14. Base layouts

Only one base in `bases.jsonl` has `writer: resize2fs`: **EXT4-ALLOC-009** (used by EXT4-INV-ALLOC-009; options `[]`, requires `[]`). Its `how` is "Run `mkfs.ext4` with an inode count that leaves `s_inodes_per_group` below 8 times the block size, then dump a written inode bitmap": the image is a plain mke2fs result and **resize2fs is not part of the build**; the layout is the mke2fs trace's sections 12.1-12.3 (G1: `mke2fs -t ext4 64M`, 1 KiB blocks, 8 groups, `ipg` 2048; G2: `-b 4096`, 1 group, `ipg` 16384). If resize2fs were run on it the layout would change as sections 3-5 and 8 say. What a written inode/block bitmap looks like (traced L:rw_bitmaps.c:55-181; mke2fs reaches the same writer):

| Structure | Offset | Size | Content | Checksum |
|---|---|---|---|---|
| inode bitmap of group g | block `bg_inode_bitmap` (G1 group 0: block 267) | 1 block | bytes `0 .. ceil(ipg/8)-1` = bits of the group's inodes (bit i = inode `g*ipg + i + 1`); **all later bytes `0xFF`**. G1: `ipg = 2048` -> bytes 0-255 live, 256-1023 = `0xFF` (768 bytes). G2: `ipg = 16384` -> bytes 0-2047 live, 2048-4095 `0xFF` | `bg_inode_bitmap_csum_lo/hi` (0x1A, 0x3A) = crc32c over the live `ceil(ipg/8)` bytes only (when `metadata_csum`) |
| block bitmap of group g | block `bg_block_bitmap` (G1 group 0: block 259) | 1 block | bytes `0 .. cpg/8-1` = group bits; G1 last group (7): `nbits = (65536-1) % 8192 = 8191` -> **bit 8191 (byte 1023, bit 7) set as padding**; G2: `nbits = 16384 % 32768 = 16384` -> bytes 2048-4095 `0xFF` | `bg_block_bitmap_csum_lo/hi` (0x18, 0x38) |
| not written | bitmaps of groups with `INODE_UNINIT` / `BLOCK_UNINIT` when `uninit_bg`/`metadata_csum` | | the block keeps its previous bytes (zeros in a fresh image) | descriptor values as left |

Preconditions for EXT4-INV-ALLOC-009's edit (it needs a group whose inode bitmap block has a non-`0xFF`-padded live part and a padding tail): any ext4-profile `mke2fs` image qualifies, because `ipg < 8*bs` holds for the defaults (G1 `2048 < 8192`, G2 `16384 < 32768`); a group with `INODE_UNINIT` (every group but the first on a fresh image, `lazy_itable_init`) has **no written inode bitmap** at all, so the edit must use a group whose inode bitmap was written: group 0 (it holds inodes 1-11 and the orphan/quota inodes) (traced for the flag rule; which groups are `INODE_UNINIT` on a fresh image is the mke2fs trace's section 12, `assumed` there).

## 15. Traps

1. `resize2fs -d 0x0008` is `-d 0`: no debug output (`atoi`). Use `-d 8`. The `Itable move` lines list **all** groups, not only the moved ones. `TEST_IO_BLOCK` matches only writes that *start* at that block; `TEST_IO_WRITE_ABORT` unset or 0 never aborts.
2. A shrink **truncates the image file** (`ftruncate64`); a grow extends it by one written byte `0x30` at the new last byte (the file is sparse otherwise). `-P` never writes.
3. An image that was mounted read-write and unmounted has `s_mtime > s_lastcheck` (whether a read-only mount sets `s_mtime`: `unobserved`, kernel `ext4_setup_super` not read): offline resize2fs refuses without `-f` or a prior `e2fsck -f`. A built image with `needs_recovery`, `s_last_orphan` or `ERROR_FS` is refused the same way.
4. Refusals after `determine_fs_stride` (partition too small, 64bit flag errors, `stable_inodes`, "Nothing to do") still **flush a dirty superblock**: `s_wtime` moves, `s_raid_stride` is overwritten (0 unless the existing groups show a regular stride or `-S` is given; `determine_fs_stride` sets it from the descriptor layout, R:main.c:109-158), backups untouched. `bigalloc_check` `exit(1)`s without writing.
5. Offline resize **zeroes `s_overhead_clusters`** (resize2fs.c:713) in primary and backups, whatever the size change; mke2fs stores it (v1.46.0+). The online kernel path (`RESIZE_FS`) recomputes and stores it (v7.3).
6. Backups: written only by the last flush of a successful offline run (and by the kernel online path for its own groups); an interrupted offline run leaves backups with the **old** geometry and without `ERROR_FS`. Backups never have `VALID_FS` or `needs_recovery`.
7. `resize2fs -s` leaves `s_desc_size = 32` without the `64bit` feature (mke2fs leaves 0); `-b` leaves 64.
8. After a successful offline run: group descriptors recomputed by `set_gdt_csum`: groups whose free counts are full gain `BLOCK_UNINIT` / `INODE_UNINIT`, `itable_unused` is recomputed from the inode bitmap for **all** groups; the last group is never `BLOCK_UNINIT`. New groups of a `^uninit_bg,^metadata_csum` volume have flags 0 and written bitmaps.
9. Lazy itable init is decided by `/sys/fs/ext4/features/lazy_itable_init` of the **build host**: on a host without it (or non-Linux) new inode tables are zero-written and `INODE_ZEROED` is set; with it they are untouched and `INODE_ZEROED` clear (`RESIZE2FS_FORCE_*` env overrides).
10. A grow that needs more descriptor blocks than the reservation moves bitmaps/tables of existing groups and the data in the way; with `^resize_inode` (or a reservation of 0) it does this every time: the "new group descriptors fit" assumption is wrong for 1 KiB-block images at 33+ groups (RESIZE-927 numbers: 1 reserved block, 32 -> 33 groups with 32-byte descriptors; 1 KiB / 32 = 32 groups per block).
11. The resize inode is rewritten wholesale on every offline run (atime, mtime, crtime = now; extra fields reset); `s_jnl_blocks` and `s_jnl_backup_type` are refreshed whenever there is an internal journal.
12. Online resize: resize2fs only issues an ioctl. Flex-less new-group layout appears only on the legacy-ioctl fallback; modern kernels lay out flex groups themselves and clear `BLOCK_UNINIT` of the groups the new tables landed in. Backup superblock blocks written by the kernel have bytes 1024..bs-1 zeroed and carry the live (mounted) `s_state`.
13. `test_io` cannot fail a write; it can only abort. A truly failing device needs an external mechanism (device-mapper), `unobserved` in this tree.
14. e4defrag needs a *mounted* ext4 and works only on extent files; `bigalloc`, `data=journal`, encrypted files and quota files are refused by the kernel; e4defrag alone changes no feature flag or table.
15. e2undo applies only to the state the logged operation ended in (superblock equality check); an unfinished undo file is replayed but leaves `s_state` without `VALID_FS`.

## 16. Not followed / unobserved

- Older resize2fs and kernel behaviour (`older:` eras, "since v1.46.0", "kernel v3.2..v5.19"): trees not available here.
- `L:extent.c` (`ext2fs_extent_set_bmap` during `process_block`, how extent leaves are split when blocks are remapped), `L:block.c`, `L:alloc_stats.c`, `L:bitmaps` rbtree code, `K:extents.c ext4_swap_extents`, `K:resize.c` reserved-GDT functions (`add_new_gdb`, `reserve_backup_gdb`) line by line, `K:ioctl.c ext4_ioctl_group_add`: not read.
- Run-time facts: lazy-itable default of a given host, kernel `init_itable` option, timing of an abort, which blocks a real shrink moves.
- `contrib/ext4-ioc.c`: not read.
