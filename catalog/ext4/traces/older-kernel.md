# Trace of the ext4 and ext3 drivers at the `older:` eras (kernel trees v2.6.28 .. v6.19)

Scope: the 58 route lines of `inputs/older-kernel.jsonl` (writer `ext4 driver` and `ext3 driver`, every route `era` `older:<driver> <tag>`).
Marks: **traced** = followed in the code at the tag named; **documented** = stated in a comment, a header or the route text;
**unobserved** = the code read does not settle it (reason given). Pointers are `[source:]path:line symbol @tag` (source `linux`).
Tags on disk: v2.6.28, v3.1 (ext4 and jbd2 only; v2.6.28 has no `fs/ext3`, no `fs/jbd`); every other tag was read with `git show` / `git grep`.
mke2fs, tune2fs, e2fsck, fuse2fs, debugfs, quota and extents-after-v7.3 are other traces; not repeated.

## 0. Cross-cutting facts every route depends on

### 0.1 What each driver at each era accepts at mount (the image must pass these or the route cannot run)

| Driver @tag | INCOMPAT accepted | RO_COMPAT accepted for read-write | COMPAT | Pointer |
|---|---|---|---|---|
| ext4 @v2.6.28 | filetype, recover, meta_bg, extents, 64bit, flex_bg | sparse_super, large_file, gdt_csum, dir_nlink, extra_isize, btree_dir, huge_file | ext_attr only (unknown compat bits are not tested) | `fs/ext4/ext4.h:772-785` EXT4_FEATURE_*_SUPP @v2.6.28 traced |
| ext4 @v3.4 | the above + mmp | the above + bigalloc; **no metadata_csum (v3.5), no inline_data (v3.8), no encrypt, no casefold** | | `fs/ext4/ext4.h:1450-1464` @v3.4 traced |
| ext3 @v4.2 | filetype, recover, meta_bg | sparse_super, large_file, btree_dir; **everything else (huge_file, gdt_csum, dir_nlink, extra_isize, metadata_csum, quota) refuses read-write (read-only mount only); extents, flex_bg, 64bit, mmp, inline_data, encrypt refuse the mount** | ext_attr (dir_index, has_journal, resize_inode are compat bits and pass) | `fs/ext3/ext3.h:794-800` EXT3_FEATURE_*_SUPP; `fs/ext3/super.c:1810-1823` ext3_fill_super @v4.2 traced |

Consequence for every route: the image the older driver writes to is **not** the current `mkfs.ext4` profile (metadata_csum, 64bit, orphan_file, extent, flex_bg...).
- ext4 @v2.6.28 / v3.1 / v3.4 need `^metadata_csum`; ext4 @v3.4 also refuses `inline_data`, `encrypt`; ext3 routes need an ext3 feature set
  (`-t ext3`-like: has_journal, ext_attr, resize_inode, dir_index, filetype, sparse_super, large_file; no extents). traced.
- The ext3 routes that name `mkfs.ext4:-O` options as requires (`has_journal`, `^has_journal`, `dir_index`, `^metadata_csum`) are satisfiable only inside
  the ext3 feature set above. `mkfs.ext4:-I 256` / `-I 128` are accepted by both drivers (ext3: `sbi->s_inode_size` check only `fs/ext3/super.c:1880`). traced.
- Neither driver mounts a volume without a journal unless `-o journal=<inum>` creates one: ext4 @v2.6.28 `fs/ext4/super.c:2279-2288`, ext3 @v4.2 `fs/ext3/super.c:2036-2044` ("no journal found ... failed_mount") traced. (ext4 no-journal mounting is later than v2.6.28; the cut-off tag for it is **unobserved**, not searched.)
- ext4 @v2.6.28 gives extents to new files when the mount option `extents` is on (`fs/ext4/ialloc.c:852-858` `test_opt(sb, EXTENTS)`, option `Opt_extents` `super.c:860`), and that option is set at mount whenever the volume has the `extent` feature (`super.c:1971-1972` @v2.6.28); @v2.6.29 `ialloc.c:931-934` tests the feature directly. So a volume with the `extent` feature gives new files `EXTENTS_FL` with no mount option (corrected in the trace round, w0-inode-1 re-review). Later tags were not traced for this guard.

### 0.2 mount-time superblock writes (all ext4 routes, read-write mount)

| Field | Value written | Where | Mark |
|---|---|---|---|
| `s_state` | `&= ~EXT4_VALID_FS` while mounted; `= s_mount_state` (VALID restored) at clean unmount | `ext4_setup_super` `fs/ext4/super.c:1415`; `ext4_put_super` `:458` @v2.6.28 | traced |
| `s_max_mnt_count` | set to `EXT4_DFL_MAX_MNT_COUNT` (20) only when it was 0 | `super.c:1417-1418`; value `ext4.h:1205` @v5.6 | traced |
| `s_mnt_count` | +1 | `super.c:1419` | traced |
| `s_mtime` / `s_wtime` | now / now at every commit | `super.c:1420`, `ext4_commit_super` `:2785` | traced |
| dynamic rev | `ext4_update_dynamic_rev` called from setup_super and create_journal | `super.c:1421`, `:2751` | traced (body not read) |
| `s_kbytes_written`, `s_last_mounted`, `s_lastcheck` | | | unobserved (not followed) |

## 1. Online resize: `EXT4_IOC_GROUP_ADD`, `EXT4_IOC_GROUP_EXTEND`, `EXT4_IOC_RESIZE_FS` (EXT4-ALLOC-001, ALLOC-052, GEOM-010)

### 1.1 Path

| Call | Entry | Function chain | Pointer |
|---|---|---|---|
| `EXT4_IOC_GROUP_EXTEND` | ioctl 'f',7 (u32 new block count) | `ext4_ioctl` -> `ext4_group_extend` -> `ext4_free_blocks_sb` (new blocks freed into the last group) -> `jbd2_journal_flush` | `ioctl.c:192-216`, `resize.c:968-1137` @v2.6.28 traced |
| `EXT4_IOC_GROUP_ADD` | ioctl 'f',8 (`struct ext4_new_group_input`) | `ext4_ioctl` -> `ext4_group_add` -> `verify_group_input` -> `setup_new_group_blocks` -> (`add_new_gdb` or `reserve_backup_gdb`) -> `update_backups` | `ioctl.c:217-242`, `resize.c:739-956` @v2.6.28 traced |
| `EXT4_IOC_RESIZE_FS` (resize2fs on a mounted volume) | v3.2+ (era text) | `ext4_resize_fs` -> `ext4_flex_group_add` -> `ext4_update_super`; `ext4_group_add` is a one-group wrapper over `ext4_flex_group_add` | `resize.c:1665-1730, 1965` @v5.19 traced; the v3.2 introduction tag unobserved |

### 1.2 Guards (v2.6.28 `ext4_group_add`)

| Guard | Condition | Result | Pointer |
|---|---|---|---|
| privilege | no `CAP_SYS_RESOURCE` | -EPERM | `ioctl.c:197,222` |
| non-sparse | `gdb_off == 0` (a new GDT block is needed) and `sparse_super` clear | -EPERM "Can't resize non-sparse filesystem further" | `resize.c:755-760` |
| overflow | blocks or inodes count would wrap | -EINVAL | `:762-772` |
| reserved GDT | (`reserved_gdb` > 0 for the new group, or `gdb_off == 0`) and (`resize_inode` clear or `s_reserved_gdt_blocks == 0`) | -EPERM "No reserved GDT blocks" | `:774-781` |
| `verify_group_input` | group != groups_count; last group not full (`offset != 0`); `reserved_blocks > blocks_count/5`; `free_blocks_count < 0`; last block unreadable; bitmaps / table outside the group, equal, overlapping each other or the GDT backups | -EINVAL (warning only) | `:23-118` |
| group extend | n < o ("can't shrink" -EBUSY); `last == 0` (last group full: -EPERM "use ext2online"); `n > 2^(64-bits+9)`; last block unreadable -ENOSPC; add is clamped to the group end (`add = bpg - last`, then to n) | | `:992-1043` |

### 1.3 Writes of one added group (v2.6.28, the group is added at `s_groups_count`)

| Structure | Written | Mark |
|---|---|---|
| block bitmap of the new group | zeroed (`bclean`), then bits set for: backup superblock (if `ext4_bg_has_super`, bit 0), the `ext4_bg_num_gdb` backup GDT blocks (copied byte for byte from the primary `s_group_desc[i]`), the `s_reserved_gdt_blocks` reserved GDT blocks (zeroed), block bitmap, inode bitmap, `s_itb_per_group` inode-table blocks (zeroed); tail padded with `mark_bitmap_end(blocks_count, bpg)` | `setup_new_group_blocks` `resize.c:175-290` traced |
| inode bitmap | zeroed, tail padded `mark_bitmap_end(ipg, bpg)` | `:292-302` traced |
| group descriptor | `bg_block_bitmap`, `bg_inode_bitmap`, `bg_inode_table` set; `bg_free_blocks_count = input->free_blocks_count` (16-bit field only, `_hi` not set); `bg_free_inodes_count = ipg`; **`bg_flags`, `bg_itable_unused`, `bg_used_dirs_count` are not written: they keep what the descriptor slot held (a freshly zeroed GDT block or reserved-GDT block: zero, assumed)**; `bg_checksum = ext4_group_desc_csum` | `resize.c:859-867` traced; slot content unobserved |
| superblock | `s_blocks_count += blocks_count`, `s_inodes_count += ipg`, `s_r_blocks_count += reserved_blocks`; free counters go to the percpu counters only (the superblock free counts are written at the next commit from them) | `:887-928` traced; commit path unobserved |
| backups | `update_backups`: the superblock and the touched GDT block are rewritten into every backup group (sparse_super: 1, 3, 5, 7, 9, 25, 27, 49, ...) | `:948-951`, `ext4_list_backups :321-352` traced |

Group extend writes only: `s_blocks_count = o + add`, then `ext4_free_blocks_sb` marks the added blocks free in the (partial) last group's bitmap and descriptor free count. The bitmap / descriptor details of that call and any BLOCK_UNINIT handling: **unobserved** (`mballoc.c` not read).
At v5.19 the same group is written with `memset(gdp, 0)`, `bg_flags` = BLOCK_UNINIT|INODE_UNINIT (+ INODE_ZEROED unless `init_itable`) when `ext4_has_group_desc_csum`, else INODE_ZEROED; `bg_itable_unused = ipg` when csum; the last group of the resize gets BLOCK_UNINIT cleared; bitmap checksums set; `bg_free_blocks_count` via `ext4_free_group_clusters_set` (hi half too). traced: `resize.c:1321-1381, 1589-1650` @v5.19.

### 1.4 Parameter rules and what the route record needs (ALLOC-051 / ALLOC-052)

- `mke2fs -b 4096 -g 8192`: 8192 blocks per group at 4 KiB; the grown volume must add at least one whole group, so the image is created smaller than the final size and the grow target is a multiple of 8192 blocks. The `uninit_bg` request of ALLOC-052 must name `-O uninit_bg` (not `metadata_csum`, which v2.6.28 refuses): `ext4_group_desc_csum` computes only with `gdt_csum` (feature `uninit_bg`). traced for the guard; the csum function body not read.
- **v2.6.28 online-added groups never carry INODE_UNINIT / BLOCK_UNINIT** (flags left zero, 1.3). The "group flagged INODE_UNINIT" half of ALLOC-052 comes from mke2fs (groups other than 0 with `uninit_bg`), not from the resize.
- Creating a file in a mke2fs INODE_UNINIT group at v2.6.28: `ext4_new_inode` clears BLOCK_UNINIT (recomputing `bg_free_blocks_count = ext4_free_blocks_after_init`) and INODE_UNINIT; if INODE_UNINIT was set, `bg_itable_unused = ipg - ino` is written when `ino > 0`; otherwise `free = ipg - bg_itable_unused` and the field is lowered only when `ino > free`; then `bg_free_inodes_count--`, `bg_used_dirs_count++` for a directory, `bg_checksum` recomputed. Needs `gdt_csum`. traced: `fs/ext4/ialloc.c:702-773` @v2.6.28. The inode bitmap of an INODE_UNINIT group is built in memory by `ext4_init_inode_bitmap` (zero bits, `mark_bitmap_end`; if the descriptor checksum fails: free counts and itable_unused zeroed, bitmap all ones, `ialloc.c:66-91`), traced.
- GEOM-010 (`s_overhead_clusters`): at v5.19 `ext4_resize_fs` -> `ext4_update_super` calls `ext4_calculate_overhead` which only updates `sbi->s_overhead` (in memory, `super.c:4204`); **neither the resize nor GROUP_EXTEND/GROUP_ADD writes `es->s_overhead_clusters`** (no `s_overhead_clusters` in `resize.c` @v5.19; grep). The on-disk field changes only at a later read-write mount: `ext4_fill_super` ends with `ext4_update_overhead` (`super.c:5526`; body `ioctl.c:1602-1611`: skipped for read-only, `s_overhead == 0`, or equal) which rewrites the field in the primary and every backup superblock via `ext4_update_superblocks_fn`. For non-bigalloc volumes `sbi->s_overhead` is zeroed at mount and recomputed (`super.c:5209-5215`), so a mount after the grow rewrites the field. traced @v5.19. At v3.16 the field is only read (`super.c:4050-4051`), never written (grep, no write site) traced. **So "unmounted straight after the grow" leaves the old value; a rw mount at >= (the tag that has `ext4_update_overhead`) changes it: the tag that introduced it is unobserved (present at v5.19, absent at v3.16).**

## 2. Inode flag inheritance: EXT4-INODE-018 (TOPDIR on a regular file), EXT4-INODE-018 (PROJINHERIT on a regular file)

| Driver @tag | New-inode flag word | Pointer | Mark |
|---|---|---|---|
| ext4 v2.6.28, v2.6.29 | `i_flags = dir->i_flags & ~(INDEX_FL|EXTENTS_FL)`; symlink: also `&= ~(IMMUTABLE|APPEND)`; non-dir: `&= ~DIRSYNC` -> **TOPDIR_FL (0x20000) lands on files**; `EXTENTS_FL` then set when the `extents` mount option is on, which the `extent` feature turns on at mount (`super.c:1971-1972` @v2.6.28; `ialloc.c:931-934` @v2.6.29 tests the feature) | `ialloc.c:816-821, 852-858` @v2.6.28; `ialloc.c:892` @v2.6.29 | traced |
| ext4 v2.6.30 and later (v2.6.30, .32, .34, .39, v3.1, v3.4, v4.3 all checked) | `ext4_mask_flags(mode, dir->i_flags & EXT4_FL_INHERITED)`; TOPDIR is not in FL_INHERITED -> **TOPDIR never copied** | `ialloc.c:1005` @v2.6.30 ... `:1008-1009` @v4.3; `ext4.h:383-403` @v4.3 | traced |
| ext3 v2.6.28 | `i_flags = dir->i_flags & ~EXT3_INDEX_FL` -> TOPDIR lands on files | `fs/ext3/ialloc.c:562` | traced |
| ext3 v2.6.29 and later (v2.6.29, .30, .32, v4.2) | `ext3_mask_flags(mode, dir->i_flags & EXT3_FL_INHERITED)` -> no TOPDIR | `fs/ext3/ialloc.c:563` @v2.6.29; `:484-485` @v4.2 | traced |
| ext4 v5.2 | `FL_INHERITED` includes PROJINHERIT and CASEFOLD; **`EXT4_REG_FLMASK = ~(DIRSYNC|TOPDIR|CASEFOLD)` keeps PROJINHERIT for regular files** (v7.3: `EXT4_REG_FLMASK` also drops PROJINHERIT) | `ext4.h:417-424` @v5.2; `ext4.h:553-554` @v7.3 | traced |

- INODE-038 era window: the route text says v2.6.29 or older: traced as **v2.6.28 and v2.6.29 only** (ext4), **v2.6.28 only** (ext3); v2.6.30 and v2.6.29 (ext3) already mask.
- INODE-041 path: `chattr +P` -> `FS_IOC_SETFLAGS`: `flags & ~EXT4_FL_USER_VISIBLE` -> -EOPNOTSUPP; `flags &= EXT4_FL_USER_MODIFIABLE` (0x604BC0FF includes 0x20000000); `ext4_mask_flags(mode, flags) != flags` -> -EOPNOTSUPP; at v5.2 REG_FLMASK keeps PROJINHERIT so the call succeeds on a regular file (`ioctl.c:752-766`, `:1117-1130` fsxattr form). New file in a +P directory: `i_flags` inherits PROJINHERIT; `i_projid = dir->i_projid` only when `ext4_has_feature_project` (`ialloc.c:850-854`, `:1096-1098` @v5.2). With the `project` feature off: the flag is inherited, `i_projid = EXT4_DEF_PROJID` (0) traced. v7.3 `ioctl.c:1001-1002` clears `FS_PROJINHERIT_FL` on regular files for SETFLAGS (traced).

## 3. `i_extra_isize` written by the driver: EXT4-VAL-INODE-014 (<= v4.3), EXT4-VAL-INODE-014 (ext3)

| Driver @tag | Value of `i_extra_isize` on a new inode | Written to disk when | Pointer | Mark |
|---|---|---|---|---|
| ext4 v2.6.28 .. v4.3 | `s_want_extra_isize` = `sizeof(struct ext4_inode) - 128`, raised by `es->s_want_extra_isize` and `es->s_min_extra_isize` only when `extra_isize` ro_compat is set; reset to the struct size if `128 + want > s_inode_size` (message "required extra inode space not available") | `ext4_do_update_inode`: `if (ei->i_extra_isize) raw->i_extra_isize = ...` (inside the unconditional `i_disk_version` block until v3.14) | `ialloc.c:836` @v2.6.28, `:1046` @v4.3; `super.c:4169-4193` @v4.3; `inode.c:4377-4383` @v3.14 | traced |
| struct size | `struct ext4_inode` ends at `i_version_hi`: 128 + 28 = 156 -> **28** up to v4.3; `i_projid` added at v4.4 (`ext4.h:699` @v4.4) -> 160 -> **32** from v4.4 | | `ext4.h:687-695` @v4.3, `:691-699` @v4.4 | traced |
| ext3 v4.2 | for a new inode with `ino >= EXT3_FIRST_INO + 1` and `s_inode_size > 128`: `sizeof(struct ext3_inode) - 128` = **4** (struct ends with `i_extra_isize`, `i_pad1`); else 0; written only if non-zero | `fs/ext3/ialloc.c:516-522`; `inode.c:3150-3151`; struct `ext3.h:312-313` | traced |
| reads | ext3: `i_extra_isize == 0` is replaced by 4; `128 + extra > inode size` rejects the inode | `fs/ext3/inode.c:2969-2988` | traced |

Rule: an `i_extra_isize` of 28 on a 256-byte inode (EXT4-VAL-INODE-014) is what the driver itself writes up to v4.3 whatever `s_want_extra_isize` mke2fs stored (the kernel takes the larger of its own 28 and the superblock value, `super.c:4176-4183` @v4.3). traced. The ext3 driver writes **no** `i_ctime_extra`, `i_crtime` etc. (it writes only the three 32-bit times `inode.c:3089-3093`), traced.

## 4. Timestamps: EXT4-VAL-TIME-007, TIME-021, TIME-600

| Driver @tag | Encoding of a time for a 256-byte inode | For a pre-1970 date (tv_sec < 0) | Pointer | Mark |
|---|---|---|---|---|
| ext4 @v2.6.31 | `i_xtime = (u32) tv_sec`; `i_xtime_extra = (tv_sec >> 32) | ((nsec << 2) & NSEC_MASK)` with **no mask on the epoch part** | arithmetic shift gives all ones: for `touch -d 1950-06-15` (nsec 0) **extra = 0xFFFFFFFF** | `ext4.h:481-486` @v2.6.31 | traced |
| ext4 v2.6.32 .. v4.3 (v2.6.32, .35, v3.1, v4.3 read) | `(tv_sec >> 32) & EXT4_EPOCH_MASK (3)` | **extra = 3 | (nsec << 2)**; low word two's complement negative; decode `tv_sec |= (extra & 3) << 32` leaves a negative value negative | `ext4.h:726-739` @v4.3 | traced |
| ext4 v5.2 | `((tv_sec - (s32)tv_sec) >> 32) & 3` | epoch 0 for any value that fits `s32`; **2^31 stored as extra epoch 1, low word 0x80000000**; decode keeps legacy epoch-3 pre-1970 values readable | `ext4.h:801-826` @v5.2 | traced |
| ext4, 128-byte inode | `EXT4_FITS_IN_INODE` false for `_extra`: only the 32-bit field written, `raw->i_xtime = cpu_to_le32(tv_sec)`; **2147483648 stored as 0x80000000 and read back signed (1901-12-13)** through v5.3 (`ext4.h:829-831` @v5.3, no `s_time_max` in the tree); the clamp (commit 4881c4971df0) first ships in **v5.4** (`ext4.h:1666-1668`, `super.c:4057-4063`, `fs/inode.c:2186` @v5.4) | | `ext4.h:741-766` @v4.3, `ext4.h:829-831` @v5.3, `ext4.h:1666` @v5.4 | traced |
| ext3 v4.2 | `raw->i_atime/ctime/mtime = cpu_to_le32(tv_sec)`; read `(signed)le32` | same 32-bit form as the 128-byte case, on any inode size; `i_dtime` untouched by this | `fs/ext3/inode.c:3089-3093, 2887-2890` | traced |

The 64-bit requirement of TIME-020/TIME-600 is `sizeof(tv_sec) > 4` (`ext4.h:728` @v4.3); on a 32-bit kernel the epoch bits are 0 (documented by that expression, traced).
`i_crtime` is written only by `EXT4_EINODE_SET_XTIME` when `i_crtime` fits `i_extra_isize` (`inode.c:4440` @v4.3, `ext4.h:749-756`), traced. `touch -d` sets atime and mtime; `i_ctime` becomes now (current time, post-1970).

## 5. Owner 16-bit: EXT4-VAL-INODE-023 (ext3 `-o nouid32` / `tune2fs -o uid16`)

| Item | Value | Pointer | Mark |
|---|---|---|---|
| option | `nouid32` sets `NO_UID32`; `s_default_mount_opts & EXT3_DEFM_UID16` sets it too (that is what `tune2fs -o uid16` stores) | `fs/ext3/super.c:1067-1069, 1760-1761` @v4.2 | traced |
| write with `NO_UID32` | `i_uid_low = fs_high2lowuid(uid)`, `i_gid_low = fs_high2lowgid(gid)`; **a uid above 65535 is stored as the overflow id (65534, `DEFAULT_OVERFLOWUID`) in the low half**; `i_uid_high = i_gid_high = 0` | `inode.c:3075-3081` | traced; value 65534: documented (not read: `include/linux/highuid.h`) |
| write without it | low = `low_16_bits(uid)`, high = `high_16_bits(uid)` (70000 = 0x11170: low 0x1170, high 1); **high half written as 0 when `ei->i_dtime != 0`** | `inode.c:3059-3074` | traced |
| read with `NO_UID32` | high halves ignored | `inode.c:2879-2882` | traced |

A `chown` to 70000 then stores low = 65534 with `NO_UID32`; "create a new file as that uid": `i_uid` in the VFS is 70000 (the process creds), written the same way. traced (path via `ext3_do_update_inode`).

## 6. Hurd osd1 written by the Linux driver: a removed case, EXT4-VAL-INODE-010 (ext4 v3.14 and earlier)

| Item | Value | Pointer | Mark |
|---|---|---|---|
| in-memory `i_version` of a new inode | 1 (`ext4_alloc_inode`) | `super.c:520` @v2.6.28, `:876` @v3.14 | traced |
| on-disk write | `raw_inode->i_disk_version (= osd1.linux1.l_i_version = osd1.hurd1.h_i_translator, same 4 bytes at inode+0x24) = (u32)inode->i_version` **on every inode write, whatever `s_creator_os`**; high half `i_version_hi` written only if the inode has `i_extra_isize` and the field fits | `inode.c:4377-4383` @v3.14, `:4333-4337` @v2.6.28; macro `ext4.h:783` | traced |
| on-disk read | `i_version = le32(osd1)` on iget (so an untouched inode writes back what it had: HURD-003 note in the route) | `inode.c:4157` @v3.14 | traced |
| increments | directory modification: `dir->i_version++` in `add_dirent_to_buf` / delete, `inode->i_version++` (link), rename `new_dir->i_version++`; with `-o i_version` also `inode_inc_iversion` | `namei.c:1741, 2130, 2740, 3101` @v3.14 | traced |
| last tag with this behaviour | **v3.14**: from v3.15 `if (likely(!test_opt2(sb, HURD_COMPAT)))` guards both read and write, set when `s_creator_os == EXT4_OS_HURD` (and a Hurd + 64bit volume is refused) | `inode.c:4178-4185, 4399-4408` @v3.15; `super.c:3583-3591` @v3.15 | traced |

Earliest tag of the behaviour (route text says v2.6.25): v2.6.28 has the write (`inode.c:4333`), the earlier tags were not read: unobserved. EXT4-VAL-INODE-010: `h_i_translator` set by an external edit to an allocated block is overwritten with the in-memory `i_version` at the next inode write of that inode (traced), unless the inode is not written.

## 7. Directory entry deletion: EXT4-VAL-DIR-006, DIR-015 (ext4 <= v5.12, ext3)

| Driver @tag | Behaviour | Pointer | Mark |
|---|---|---|---|
| ext4 v5.12 | `ext4_generic_delete_entry`: walk entries with `ext4_check_dir_entry` (corrupt -> -EFSCORRUPTED); if the target has a previous entry in the same block: `pde->rec_len += de->rec_len` (**name, name_len, file_type and inode of the deleted entry stay in the freed bytes**); if it is the first entry of the block (offset 0): only `de->inode = 0` (rec_len, name_len, file_type, name unchanged); `inode_inc_iversion(dir)` | `namei.c:2466-2502` @v5.12 | traced |
| ext4 v5.13 (first tag with the wipe) | `memset(de, 0, rec_len)` for the merged case; for offset 0: `inode = 0` and everything after `rec_len` zeroed | `namei.c:2570-2618` @v5.13 | traced |
| block epilogue | `ext4_delete_entry`: `csum_size = sizeof(struct ext4_dir_entry_tail)` if metadata_csum (scan stops before the tail); inline-data directories go through `ext4_delete_inline_entry`; then `ext4_handle_dirty_dirblock` (recomputes the dirent tail checksum) | `namei.c:2504-2542` @v5.12 | traced |
| ext3 v4.2 | same shape: merge into `pde`, or `de->inode = 0` at offset 0; no zeroing; `dir->i_version++`; **no checksum** | `fs/ext3/namei.c:1623-1665` | traced |

DIR-015's "entry at offset 0 of a block that is not the first block" is the `pde == NULL` branch: only `inode` becomes 0 (rec_len and name stay). The route text names `debugfs unlink` as the means: debugfs is not a writer (rules section 3); the kernel route is `unlink(2)` -> `ext4_unlink` -> `ext4_delete_entry` (path not re-read; the function above is the write). An entry at offset 0 of block 0 is `.`, never deleted.

## 8. 64 KiB blocks and the ext3 driver: EXT4-VAL-DIR-009, DIR-940

| Item | Value | Pointer | Mark |
|---|---|---|---|
| mount guard | `blocksize = BLOCK_SIZE << s_log_block_size` must be 1024..65536 (`EXT3_MAX_BLOCK_SIZE 65536`); then `sb_set_blocksize` -> `set_blocksize` fails unless `size <= PAGE_SIZE` -> **mount fails on a host whose page size is below 64 KiB** | `fs/ext3/super.c:1824-1855`, `ext3.h:80-81`; `fs/block_dev.c:94-125` @v4.2 | traced |
| rec_len of a whole-block entry | `ext3_rec_len_to_disk(65536)` = `EXT3_MAX_REC_LEN` = **65535** when `PAGE_CACHE_SIZE >= 65536` (and BUG on larger); on smaller pages `rec_len_from_disk` does not map 65535 back to 65536 | `ext3.h:871-898` | traced |
| where the driver writes such an entry | new empty directory block in `ext3_append` + `de->rec_len = ext3_rec_len_to_disk(blocksize)` (`namei.c:1473-1478`); the DIR-019 text takes it from mke2fs's lost+found (the driver would write it when `lost+found` grows) | | traced |
| htree second level | created by `ext3_dx_add_entry` when the root index is full: `icount == limit` and `levels == 0` -> new node via `ext3_append`, copies the entries, root count 1, **`indirect_levels = 1`**; refused with "Directory index full!" (-ENOSPC) if the root and the node are both full; `dx_probe` refuses `indirect_levels > 1`. No `largedir`. Limits at 64 KiB: root `(65536 - 12 - 12 - 8)/8` = **8188**, node `(65536 - 8)/8` = **8191** | `namei.c:1520-1602`, `:372`, `:223-234` | traced |
| dir_index | a compat bit: tolerated by the ext3 driver; `ext3_add_entry` indexes a directory when it grows past one block and `dir_index` is set | `namei.c:1469` | traced |

## 9. Journal creation and format update: EXT4-VAL-JOURNAL-042, EXT4-CHK-JOURNAL-058

### 9.1 `-o journal=<inum>` (ext4 @v2.6.28, ext3 @v4.2)

Path: `parse_options` (`Opt_journal_inum`, refused on remount, `super.c:1071-1080`) -> `ext4_fill_super`: no `has_journal` and `journal_inum` -> `ext4_create_journal` (`:2279-2281, 2722-2762`) -> `ext4_get_journal` (`:2497-2536`) -> `jbd2_journal_init_inode` (`jbd2/journal.c:1055-1113`) -> `jbd2_journal_create` (`:1168-1229`) -> `journal_reset` (`:1134-1158`).

| Step | Guard / value | Mark |
|---|---|---|
| read-only mount | -EROFS | `:2729-2733` traced |
| inode checks | `ext4_iget` must succeed ("no journal found"), `i_nlink != 0` ("journal inode is deleted", inode made bad), `S_ISREG` ("invalid journal inode") | `:2507-2525` traced |
| length | `j_maxlen = i_size >> blkbits`; `< JBD2_MIN_JOURNAL_BLOCKS (1024)` -> "Journal length too short", -EINVAL (`journal.c:1175-1180`, `jbd2.h:82`) | traced |
| block map | `jbd2_journal_bmap(i)` must succeed for all `0 .. j_maxlen-1` (**the file must be fully allocated, no holes**), else the error is returned | `journal.c:1195-1198` traced |
| content | every journal block is **zero-filled** (all `j_maxlen` blocks) then the superblock fields set | `:1192-1208` traced |
| journal superblock written | `h_magic 0xC03B3998`, `h_blocktype 4` (V2), `s_blocksize`, `s_maxlen = j_maxlen`, `s_first = 1`; `j_transaction_sequence = 1`; **`s_sequence` and `s_start` stay 0 on disk (the `jbd2_journal_update_superblock` called from `journal_reset` takes the "skip" exit because `s_start == 0 && j_tail_sequence == j_transaction_sequence`, `:1251-1258`)**; `s_nr_users` is **not set** (0; only the v1->v2 conversion sets it to 1, `:1682`); no feature bits (REVOKE is set at the first revoke, `revoke.c:327` @v2.6.28) | `:1213-1228, 1251-1258` traced |
| ext4 superblock | `ext4_update_dynamic_rev`; `INCOMPAT_RECOVER` set; `COMPAT_HAS_JOURNAL` set; `s_journal_inum = inum`; `ext4_commit_super(sync)`; **`s_jnl_blocks` (the 17-word backup of the journal inode) and `s_jnl_backup_type` are not written** | `:2751-2759` traced |
| ext3 @v4.2 | the same sequence with `journal_create`: `ext3_update_dynamic_rev`, RECOVER, HAS_JOURNAL, `s_journal_inum`, `ext3_commit_super` | `fs/ext3/super.c:2403-2443` traced; `journal_create` body not read: unobserved |

Trap: the volume must already have the file (the route text writes it with `debugfs write`: a build method) and the inode it lands in is the debugfs-allocated inode, not 8. The mount of this very command then runs `jbd2_journal_load` on the next mount and clears `RECOVER` at the first clean unmount (not followed: unobserved).

### 9.2 `-o journal=update` (ext4 @v3.3, ext3 @v4.2; also parsed at v2.6.28)

| Step | Behaviour | Pointer | Mark |
|---|---|---|---|
| option | sets `UPDATE_JOURNAL` (refused on remount); no argument | `super.c:1058-1070` @v2.6.28, `:1627` @v3.3; ext3 `:1129` | traced |
| trigger | `ext4_load_journal`: `!really_read_only && test_opt(UPDATE_JOURNAL)` -> `jbd2_journal_update_format` (ext3: `journal_update_format`) | `super.c:2687-2694` @v2.6.28; `:4094-4101` @v3.3; ext3 `:2369-2376` | traced |
| format check | `journal_get_superblock`: bad magic or `s_blocksize != fs block size` -> -EINVAL; `blocktype` must be 3 (V1) or 4 (V2); `s_maxlen > j_maxlen` ("journal file too short") -> -EINVAL; V2 -> return 0 (nothing changes) | `journal.c:1317-1370` @v2.6.28 | traced |
| V1 -> V2 | `memset(&sb->s_feature_compat, 0, blocksize - offset)` (offset 36: **bytes 36 to the end of the block zeroed, including any v1 trailing data**), `s_nr_users = 1` (offset 64), `h_blocktype = 4`, buffer marked dirty and written synchronously; header fields up to `s_errno` (12..35: blocksize, maxlen, first, sequence, start, errno) kept | `:1668-1691` @v2.6.28; same at v3.3 `jbd2/journal.c:1581-1604`; ext3 `fs/jbd/journal.c:1514-1537` | traced; offsets 36/64 from the struct (documented) |
| after the update (same mount) | `!RECOVER` -> `jbd2_journal_wipe(write=!ro)`: if `s_start != 0` it logs "Clearing recovery information" and `jbd2_journal_skip_recovery` + `update_superblock` (s_start -> 0); then `jbd2_journal_load` (checks features, `jbd2_journal_recover`: `s_start == 0` -> `j_transaction_sequence = s_sequence + 1`; then `journal_reset`) | `journal.c:1779-1804, 1406-1443`; `recovery.c:242-247` @v2.6.28 | traced |
| feature fix-up after load (v2.6.28) | 64BIT set when `blocks_count > 0xFFFFFFFF`; with no checksum option the checksum and async features are cleared | `super.c:2290-2310` | traced |

Only a **version-1 journal superblock** gets changed; current mke2fs always writes V2, so the V1 start state needs an older mke2fs or a field edit of `h_blocktype` (3) on the journal superblock. The kernel never writes V1. traced (no V1 writer in jbd2: `jbd2_journal_create` sets `JBD2_SUPERBLOCK_V2`, `:1217`).

### 9.3 Resulting journal superblock after one mount + clean unmount (EXT4-CHK-JOURNAL-058 bases)

`jbd2_journal_destroy` at unmount: commit, checkpoint, then `j_tail = 0`, `j_tail_sequence = ++j_transaction_sequence`, `jbd2_journal_update_superblock(wait)`; the update is skipped when `s_start == 0` and `j_tail_sequence == j_transaction_sequence` (true right after the increment unless a commit left `s_start` non-zero in the buffer): `journal.c:1458-1507, 1239-1258` @v2.6.28 traced. The exact final `s_sequence` after real traffic depends on `commit.c`: **unobserved** (commit path not read). ext3 `journal_destroy` (`fs/jbd/journal.c`) not read: unobserved.

## 10. Journal feature flags set by the driver at mount

| Flag | v2.6.28 / v3.1 / v3.4 condition | v3.5 .. v3.16 condition | Pointer | Mark |
|---|---|---|---|---|
| JBD2 INCOMPAT_64BIT (0x2) | **`ext4_blocks_count(es) > 0xFFFFFFFF`** | **`EXT4_FEATURE_INCOMPAT_64BIT` set in the filesystem** (a 64bit volume of any size) | `super.c:2290-2295` @v2.6.28, `:3558-3563` @v3.1, `:3495-3500` @v3.4; `:3681-3686` @v3.5, `:3982-3987` @v3.16 | traced |
| failure | `jbd2_journal_set_features` returns 0 (journal V1, or unknown feature): mount fails "Failed to set 64-bit journal feature" | | | traced |
| revoke record size | 8 bytes per block number with 64BIT, else 4 | | `jbd2/revoke.c:620` @v3.4 | traced |
| tag size | 12 with 64BIT, 8 without (`JBD2_TAG_SIZE64/32`); with CSUM_V2 +2 | | `journal_tag_bytes` `journal.c:2166-2178`, `jbd2.h:190-191` @v3.16 | traced |

So at v3.4 a 64bit filesystem **below 2^32 blocks gets no journal 64bit flag**; the flag appears for such a volume from v3.5 (EXT4-VAL-JOURNAL-007's route text says "kernel up to v3.4": the code read says the reverse; not judged here, reported). EXT4-VAL-JOURNAL-011 (above 2^32 blocks) sets it on both sides of v3.5. EXT4-VAL-JOURNAL-011 / JOURNAL-032 (64bit journal, v3.4): a volume above 2^32 blocks. 2^32 blocks at 4 KiB = 16 TiB; the builder needs a sparse image of that apparent size (**not a size choice the volume can avoid for the v3.4 condition**), traced.

### 10.1 Checksum features (v3.16, EXT4-VAL-JOURNAL-009 / 023 / 024)

| Item | Value | Pointer | Mark |
|---|---|---|---|
| selection (`set_journal_csum_feature_set`) | metadata_csum set: compat 0, incompat `CSUM_V2` (0x8); else compat `CHECKSUM` (0x1) (v1) | `super.c:3180-3216` @v3.16 | traced |
| `-o journal_async_commit` | sets `ASYNC_COMMIT` (0x4) + the csum feature of the line above | `:3197-3201` | traced; the parser also sets `JOURNAL_CHECKSUM` (`:1386-1389`) |
| `-o journal_checksum` | sets the csum feature, clears `ASYNC_COMMIT` | `:3202-3207` | traced |
| **neither option** | **clears `COMPAT_CHECKSUM`, `ASYNC_COMMIT` and `CSUM_V2`** | `:3208-3213` | traced |

So a plain read-write mount of a metadata_csum volume at v3.16 does **not** make a csum-v2 journal; one of the two options is required (the route text for JOURNAL-019 lists a plain mount as sufficient). traced. The feature-set exclusion `EXT4-CHK-SUPER-021` / `JOURNAL-017` of the route cannot arise at v3.16 (CSUM_V3 does not exist at v3.16: `jbd2.h:281-294`), traced.

`jbd2_journal_set_features` (v3.16): returns 1 if already used; 0 if unavailable (`j_format_version != 2`, unknown bit); **v2 requested together with v1 -> v1 dropped**; enabling V2: `s_checksum_type = JBD2_CRC32C_CHKSUM (4)`, clears `COMPAT_CHECKSUM` from the superblock, loads crc32c, `j_csum_seed = crc32c(~0, s_uuid[16])`; enabling v1 clears `CSUM_V2`. `journal.c:1801-1861` traced.

Checksum placements written at commit (v2): descriptor block tail `t_checksum` (be32, the last 4 bytes of the block) = crc32c(seed, whole block with the field zero); each tag `t_checksum` (be16) = low 16 bits of crc32c(crc32c(seed, be32(tid)), block data); commit block `h_chksum_type = 0`, `h_chksum_size = 0`, `h_chksum[0]` = crc32c(seed, block with it zero); superblock `s_checksum` via `jbd2_superblock_csum_set` on every superblock write. `commit.c:95-108, 324-360, 695, 723` and `journal.c:154` @v3.16 traced.
**Tag stride with v2: `journal_tag_bytes` = 8 + 2 = 10 bytes without 64BIT, 12 + 2 = 14 with it.** `write_tag_block` stores `t_blocknr_high` whenever `tag_bytes > JBD2_TAG_SIZE32 (8)`, i.e. also for the 10-byte case, so the 4 bytes at tag+8 are written (zero for blocks < 2^32) and overlap the next tag; the first tag is followed by the 16-byte journal UUID at tag+10. `commit.c:316-322, 387, 690-706, 713` traced; the exact bytes at +8/+9 of the last tag of a block: **unobserved** (descriptor buffer zeroing not read).

## 11. `EXT4_IOC_CHECKPOINT` (a removed case route 2, v6.4)

`ext4_ioctl_checkpoint` (`ioctl.c:1041-1081` @v6.4): copy `u32 flags` (EFAULT); `CAP_SYS_ADMIN` (EPERM); invalid bits, or DISCARD together with ZEROOUT: EINVAL; no journal: **-ENODEV**; DISCARD without `bdev_max_discard_sectors`: -EOPNOTSUPP; DRY_RUN returns 0 without acting; then `jbd2_journal_lock_updates` + `jbd2_journal_flush(journal, flush_flags)` (+ unlock). Result on disk: journal emptied (`s_start = 0`), the flags may zero or discard the journal blocks. traced. `jbd2_journal_flush` body at v6.4 (what ZEROOUT writes into the journal area, the sequence update): unobserved (not read). Routes 0 and 1 of EXT4-VAL-JOURNAL-021 (mount, write, unmount; v6.4 and ext3 v4.2): see 9.3, unobserved beyond the v2.6.28 destroy path.

## 12. Fast commit (EXT4-VAL-FASTCOMMIT-004, FC-019, FC-028, FC-8200; ext4 v5.10 .. v6.1)

| Item | Value | Pointer | Mark |
|---|---|---|---|
| enable | filesystem feature `fast_commit` sets mount flag `JOURNAL_FAST_COMMIT`; `jbd2_journal_set_features(INCOMPAT_FAST_COMMIT)` at mount; fails the mount "Failed to set fast commit journal feature" | `super.c:4299-4300, 4824-4830` @v6.1 | traced |
| **`-o data=journal` turns it off** | `ext4_journal_data_mode_check`: clears `JOURNAL_FAST_COMMIT` (also dioread_nolock); no-journal mount clears it too | `super.c:4887-4895, 5315` @v6.1 | traced |
| area | `jbd2_journal_get_num_fc_blks` = `s_num_fc_blks` or **256** (`JBD2_DEFAULT_FAST_COMMIT_BLOCKS`); `j_fc_last = s_maxlen`, `j_last = j_fc_last - num`, `j_fc_first = j_last + 1`: **the last 256 blocks of the journal are the fast-commit area**; refused when `j_last - num < JBD2_MIN_JOURNAL_BLOCKS` | `jbd2/journal.c:2032-2037, 2277-2293`; `jbd2.h:70, 1735-1739` @v6.1 | traced |
| commit | `fsync` -> `ext4_fc_commit` -> `jbd2_fc_begin_commit` -> `ext4_fc_perform_commit` -> `jbd2_fc_end_commit`; falls back to a full commit when ineligible | `fast_commit.c:1194-1262`, `fsync.c:115` | traced |
| block fill | tags are never split across blocks: `ext4_fc_reserve_space`: allocation only when `bsize - off - 1 > len + EXT4_FC_TAG_BASE_LEN`, else the rest of the block is a PAD tag and a new block comes from `jbd2_fc_get_buf`; `len + TAG_BASE > bsize` -> NULL (fails) | `fast_commit.c:692-720` | traced (the PAD write beyond line 720 unread) |
| inode tag | `ext4_fc_write_inode`: copies the raw inode, length `EXT4_GOOD_OLD_INODE_SIZE + i_extra_isize`, **but the whole inode (`EXT4_INODE_SIZE`) when `INLINE_DATA` is set** (v6.1). v5.15: `ext4_fc_write_inode_data` (`:851-893`) has no inline test; the v5.15 inode-tag length rule for inline inodes was **not read: unobserved** | `fast_commit.c:860-863` @v6.1 | traced |
| dentry | `ext4_fc_add_dentry_tlv` writes `dentry->d_name` (the cleartext name even in an encrypted parent) up to v6.1; queued whatever the parent (`__track_dentry_update`) | route text citing `fast_commit.c:416-445, 817-837` @v6.1 | documented (lines not re-read) |
| replay | `ext4_fc_replay_inode`: `ext4_ext_replay_set_iblocks` skipped for inline-data inodes; range replay skips inline inodes | `fast_commit.c:1587-1593, 1917-1920` @v6.1 | traced |
| `i_projid`, encryption, `s_fc_*` | not followed | | unobserved |

Parameter rules: `fast_commit` needs `has_journal` (jbd2 feature set on the journal) and a journal of at least 1024 + 256 blocks; `data=journal` excludes it (the exclusion the records carry). For FC-028 the volume also needs `inline_data` (v5.15 accepts it: SUPP lists not read at v5.15; **unobserved**).

## 13. Encryption: EXT4-VAL-CRYPT-007 (`test_dummy_encryption`, v5.7), EXT4-VAL-CRYPT-021 (v1 policy, v4.19), FC-8200 (v6.1)

### 13.1 `-o test_dummy_encryption` at v5.7

| Item | Value | Pointer | Mark |
|---|---|---|---|
| option | **bare**: no `=v1`/`=v2` argument at v5.7 (token `test_dummy_encryption`, `MOPT_GTE0`); sets `s_mount_flags |= EXT4_MF_TEST_DUMMY_ENCRYPTION`; without `CONFIG_FS_ENCRYPTION` it is ignored with a warning | `super.c:1608, 1819, 2049-2057` @v5.7 | traced |
| feature | read-write mount sets `INCOMPAT_ENCRYPT` and commits the superblock if it was clear: so the route works even on a volume made without `-O encrypt` (the route lists `encrypt` as required) | `super.c:4532-4536` | traced |
| context of children | `fscrypt_inherit_context(parent, child)`: parent's info obtained by `fscrypt_get_encryption_info`; for an unencrypted parent with dummy mode, a **fake v1 context is built: version 1, contents mode 1 (AES_256_XTS), filenames mode 4 (AES_256_CTS), master key descriptor = eight bytes 0x42, flags 0**; the child gets `fscrypt_new_context_from_policy` (fresh random nonce) | `crypto/keysetup.c:396-413`, `policy.c:583-606` @v5.7 | traced; nonce and context length (28 bytes) documented, `fscrypt_new_context_from_policy` not read |
| write | `ext4_set_context` -> `ext4_xattr_set_handle(index 9, name "c", ctx)`, sets `EXT4_ENCRYPT_FL` (0x800), clears `MAY_INLINE_DATA`; the **root inode is refused (-EPERM)** | `super.c:1206-1252` @v4.19 (v5.7 body not re-read) | traced @v4.19; v5.7 unobserved |
| consequence | entries created in `/` are unencrypted names; a directory created in `/` becomes encrypted (its context from the fake root context), files below inherit; `lost+found` untouched. How the dummy key is found for the content/name encryption (`keysetup_v1.c`): **unobserved** |

### 13.2 v1 policy by ioctl at v4.19 (CRYPT-1041)

`FS_IOC_SET_ENCRYPTION_POLICY` on an empty directory (route text) -> `fscrypt_ioctl_set_policy` -> `ext4_set_context` as above (xattr index 9 name `c`; for an existing inode in its own transaction with the ENOSPC retry loop, `super.c:1206-1260`). The valid mode pairs include `SPECK128_256_XTS (7)` / `SPECK128_256_CTS (8)` at v4.19 (`fscrypt_private.h:86-87`, `keyinfo.c:177-182`): the mode bytes 7 and 8 are what a v4.17..v4.19-era kernel writes with Speck, and they are not valid for the later check. traced. Policy-set guards (not an empty directory, an existing different policy, `CAP`/ownership): `fs/crypto/policy.c` @v4.19 **not read: unobserved**. `ext4_set_context` does not set the `encrypt` feature at v4.19 (grep: the only `ext4_set_feature_encrypt` is `super.c:4279`): the feature must be present from mke2fs (`-O encrypt`, the route's require). traced by grep.

### 13.3 Fast commit + encrypted directory at v6.1 (FC-8200): see section 12 (dentry tag carries `d_name`); the encrypted-name case of `__track_dentry_update` is quoted from the route text: documented.

## 14. Extents: EXT4-VAL-EXTENT-013 (v2.6.39), EXTENTS-600 (v3.6), EXTENTS-611 (v3.1, v3.9), EXT4-INODE-020 (v5.6)

| Operation | Behaviour | Pointer | Mark |
|---|---|---|---|
| `fallocate` @v2.6.39 | `mode & ~FALLOC_FL_KEEP_SIZE` -> -EOPNOTSUPP; **inode must have EXTENTS_FL** else -EOPNOTSUPP; `inode_newsize_ok(offset + len)` (RLIMIT_FSIZE and `s_maxbytes`); loop `ext4_map_blocks(CREATE_UNINIT_EXT)`; credits `ext4_chunk_trans_blocks` | `extents.c:3642-3702` | traced |
| `EXT_MAX_BLOCK` | 0xFFFFFFFF (a block number, not a count) | `ext4_extents.h:137` @v2.6.39 | traced |
| the BUG | in the cache-gap code: `next = ext4_ext_next_allocated_block(...)` returns `EXT_MAX_BLOCK` when no extent follows; with `lblock == 0xFFFFFFFF`, `BUG_ON(next == lblock)` | `extents.c:1994` (`ext4_ext_put_gap_in_cache`), `:1404, 1421` | traced |
| `s_maxbytes` | `ext4_max_size(blkbits, has_huge_files)` | `super.c:3237` @v2.6.39 (body unread) | unobserved |
| write into an unwritten extent @v3.6 (`ext4_ext_convert_to_initialized`) | `eof_block = ceil(i_size / bs)` raised to `m_lblk + m_len`; **left-neighbour fast path** (v3.2 and later; absent at v3.1): write at the start of the extent (`m_lblk == ee_block`), shorter than the extent, previous extent in the same node initialized, logically and physically abutting and not overflowing `EXT_INIT_MAX_LEN` -> move `write_len` blocks from the unwritten extent into `prev_ex` (start moved, still unwritten) | `extents.c:3065-3174` @v3.6; `prev_ex` count 0 @v3.1, 15 @v3.2..v3.9 (grep) | traced |
| zero-out | `MAY_ZEROOUT` set only when `ee_block + ee_len <= eof_block` (extent fully inside i_size or the write); if `ee_len <= 2*EXT4_EXT_ZERO_LEN (14)`: **the whole extent is zeroed on disk (`ext4_ext_zeroout`) and marked initialized, no split**; else split with up to `EXT4_EXT_ZERO_LEN (7)` blocks zeroed on one side (cases 2 and 3) | `:3181-3241` @v3.6; same constants @v3.1 (`:2902-2989`) | traced |
| @v3.9 | zero-out limit comes from `sbi->s_extent_max_zeroout_kb >> blkbits` instead of the constant 7 / 14 | `extents.c:3266-3321` @v3.9 | traced |
| merge rule | v3.1: `ext4_ext_is_uninitialized(ex1) ^ ext4_ext_is_uninitialized(ex2)` -> no merge (two unwritten extents may merge); **v3.9: `if (uninit(ex1) || uninit(ex2)) return 0`: unwritten extents are never merged**; also contiguity logical + physical and length <= `EXT_INIT_MAX_LEN` (32768) / `EXT_UNINIT_MAX_LEN` | `extents.c:1515-1521` @v3.1; `:1581-1621` @v3.9 | traced |
| `EOFBLOCKS_FL` (0x00400000) @v5.6 | `ext4_alloc_file_blocks`: with KEEP_SIZE, if `epos > i_size`, set the flag (`:4645-4651`); `ext4_zero_range`: `offset + len > i_size` sets it (`:4807-4814`); cleared by `check_eofblocks_fl` when the last block of the last extent is written (`:3878-3928`) | | traced |

For EXTENTS-600 the write must land in an unwritten extent of at most 14 blocks that lies inside `i_size` (or inside the written range): `fallocate -n` leaves `i_size` below the extent (`MAY_ZEROOUT` clear: split instead); plain `fallocate` (no KEEP_SIZE) raises `i_size` first. traced (derived from the eof_block rule).

## 15. MMP (EXT4-VAL-SUPER-003, MMP-012)

| Item | v3.1 | v4.17 | Pointer | Mark |
|---|---|---|---|---|
| block layout | `mmp_magic` (0x004D4D50), `mmp_seq`, `mmp_time` (u64), `mmp_nodename[64]`, `mmp_bdevname[32]`, `mmp_check_interval` (u16), `mmp_pad1` (u16), `mmp_pad2[227]` -> 1024 bytes, **no checksum field** | `mmp_pad2[226]` + `mmp_checksum` (crc32c over the first `offsetof(checksum)` bytes with the volume checksum seed; set/verified only with metadata_csum) | `ext4.h:1661-1681` @v3.1; `:2168-2170` @v4.17; `mmp.c:11-35` @v4.17 | traced |
| clean marker | `EXT4_MMP_SEQ_CLEAN 0xFF4D4D50`, `FSCK 0xE24D4D50`, `MAX 0xE24D4D4F` | same | `ext4.h:1656-1659` @v3.1 | traced |
| mount | `ext4_multi_mount_protect`: `s_mmp_block` in `[s_first_data_block, blocks_count)` else warning + failure; read block (magic check; `-EFSCORRUPTED`); if `seq == CLEAN` skip the wait, `FSCK` refuses ("fsck is running"); otherwise wait `min(2*interval+1, interval+60)` s and re-read, a changed seq refuses; write a fresh random seq (`prandom_u32` retried while > MAX), wait again, verify; start thread `kmmpd-<dev>` | | `mmp.c:276-400` @v4.17 | traced |
| kmmpd loop | local `seq` starts at 0, **`++seq` (wraps to 1 above MAX)**, writes `mmp_seq`, `mmp_time`, nodename, bdevname, `mmp_check_interval = max(2 * s_mmp_update_interval, 5)` then adapted (`<= 300`) each `s_mmp_update_interval` seconds | | `mmp.c:133-244` | traced |
| exit paths | normal stop (`kthread_stop` at unmount): `mmp_seq = CLEAN`, `mmp_time = now`, written. **v4.17: when the filesystem is found read-only after a remount ("kmmpd being stopped since filesystem has been remounted as readonly") the thread exits through `exit_thread` and does NOT write CLEAN**: `mmp_seq` stays at the last counter value (1, 2, ...), time at the last update | `mmp.c:178-182, 244-257` @v4.17; v3.1 `mmp.c:141` has the same `MS_RDONLY` test | traced |

MMP-012 (v3.0-v3.1, mount rw then unmount): `kthread_stop` -> CLEAN written without any checksum field (bytes 1020-1023 stay as mke2fs left them). traced for the code; the mke2fs-side bytes are another trace. The route text "v4.18 and later differ" is not read here (v4.18 `mmp.c`: unobserved).

## 16. Extended-attribute entry hash: EXT4-XATTR-015 (ext3, unsigned `char`), XATTR-017 (ext4 @v6.1 / ext3, signed `char`)

| Item | Value | Pointer | Mark |
|---|---|---|---|
| name hash | `for each name byte c: hash = (hash << 5) ^ (hash >> 27) ^ c` where `c = *name++` with `char *name` -> **sign-extended to 32 bits when `char` is signed** (a byte 0xE9 contributes 0xFFFFFFE9; with unsigned `char` it contributes 0xE9) | `fs/ext3/xattr.c:1255-1266` @v4.2; `fs/ext4/xattr.c:3080-3089` @v6.1 | traced |
| value hash | for a value in the block (`e_value_block == 0`, `e_value_size != 0`): `hash = (hash << 16) ^ (hash >> 16) ^ le32(word)` over `(size + 3) >> 2` words (padding zeros included) | `xattr.c:1268-1277` @v4.2; `:3090-3094` @v6.1 | traced |
| header hash | `ext4_xattr_rehash`: per-entry hashes folded with shift 16 (BLOCK_HASH_SHIFT) into `h_hash`; an entry with hash 0 zeroes `h_hash` | `xattr.c:3101-3112` @v6.1 | traced (loop body unread) |
| where | `ext4_xattr_set_entry` stores `e_hash` for in-block values (and for in-inode: not hashed in v4.2 ext3 path: unobserved) | `xattr.c:1790` @v6.1 | traced |
| mount option | `user_xattr` (route requires it): `XATTR_USER` option, also default from `s_default_mount_opts`; needs `CONFIG_EXT3_FS_XATTR` | `fs/ext3/super.c:662-668, 1762-1765` | traced |

Platform trap: `char` signedness is the kernel build's (x86 signed, arm unsigned): the same name gives two hashes (unobserved which the builder's machine has; **kernel config**). At v6.2+ the hash uses `unsigned char` (route text; not read).

## 17. Inline-data symlink (EXT4-VAL-SYMLINK-008, v5.18) and truncate-up on an inline file (EXT4-VAL-INLINE-007, v6.19)

| Item | Behaviour | Pointer | Mark |
|---|---|---|---|
| symlink length test | `disk_link.len > EXT4_N_BLOCKS * 4` (60, the length **including the NUL**): slow symlink, else fast (copied into `i_data`, `i_size = len - 1`, EXTENTS_FL cleared) | `namei.c:3273, 3310, 3351-3360` @v5.18 | traced |
| slow symlink | inode created, `drop_nlink`, orphan add, journal stopped, **`__page_symlink` writes the target through the normal write path** (so with `inline_data` and `MAY_INLINE_DATA` it lands inline: first 60 bytes in `i_block`, the rest in `system.data`), `set_nlink(1)`, `ext4_orphan_del`, then `ext4_add_nondir` | `namei.c:3310-3350` | traced; the inline write (`ext4_try_to_write_inline_data`, `inline.c`) **not read: unobserved** |
| inline eligibility | `ext4_new_inode` sets `MAY_INLINE_DATA` when the `inline_data` feature is set; **needs 256-byte inodes** for room for `system.data` (route requires `-I 256`) | `ialloc.c:1048-1049` @v4.3 | traced |
| fast-symlink test on read | `ext4_inode_is_fast_symlink`: with inline data -> not fast; else `i_blocks - ea_blocks == 0` | `inode.c:147-160` @v6.19 | traced |
| truncate up @v6.19 | `ext4_setattr` with `ATTR_SIZE`, growing: `i_disksize = ia_size`, `i_size_write`, `ext4_mark_inode_dirty`; **no inline conversion and no capacity test**; the on-disk `i_size` (from `i_disksize`) becomes 4096 while `INLINE_DATA_FL`, the 10 bytes in `i_block` and `system.data` are untouched | `inode.c:5884-5990` @v6.19 | traced |

## 18. Casefold hash at v6.12 (EXT4-VAL-CASEFOLD-007)

`ext4fs_dirhash`: for a casefolded directory (and, if encrypted, with the key present) the hash input is `utf8_casefold(um, name)`; an invalid sequence falls to the opaque path (hash of the raw name); the result feeds `__ext4fs_dirhash` with the directory's hash version and seed. `fs/ext4/hash.c:294-323` @v6.12 traced. The fold itself (`fs/unicode/utf8-norm.c`, comment at `:171` on Default_Ignorable_Code_Point; the behaviour change of commit 5c26d2f1d3f5 and its revert 231825b2e1ff): **documented** by the route text, not followed. Which v6.12 kernels contain the first and not the revert: route text. unobserved.

## Base layouts

Only three bases have this unit's writer as the last writer (`bases.jsonl`): EXT4-VAL-JOURNAL-006 (ext4 driver `journal=<inum>`; ext4 driver `-o journal=update`; ext3 driver `-o journal=update`), EXT4-XATTR-015 (ext3 driver), EXT4-VAL-CRYPT-007 (ext4 driver, `-o test_dummy_encryption[=v1]`). The structures that the older driver does not touch have the mke2fs layout: **use `catalog/ext4/traces/mke2fs.md` section 12 (12.1 offsets, formulas, G1 and G2 worked numbers)** with the feature restrictions of 0.1; do not repeat it. This section gives only what the driver adds or changes.

### B1. EXT4-CHK-JOURNAL-058 via `journal=<inum>` (ext4 @v2.6.28 and ext3 @v4.2) and `journal=update`

| Structure | Offset (blocks of BS) | Size | Content the driver leaves | Checksum | Mark |
|---|---|---|---|---|---|
| ext4 superblock | byte 1024 | 1024 | mke2fs fields + `s_journal_inum = N` (offset 0xE0), `s_feature_incompat |= RECOVER (0x4)` while the journal is live, `s_feature_compat |= HAS_JOURNAL (0x4)`; mount fields of 0.2; **`s_jnl_blocks[17]` / `s_jnl_backup_type` not written by the `journal=` path** | none (no metadata_csum in this era) | traced |
| backup superblocks / GDT | per mke2fs trace | | **not rewritten by a mount**: the backups keep the pre-mount state (feature words and counters as mke2fs wrote them) | | traced (no `update_backups` call outside resize at v2.6.28: grep of `update_backups` shows only `resize.c`) |
| journal inode | inode N (debugfs-allocated for the `journal=<inum>` route; 8 for the others) | 128/256 B | unchanged by `journal=` except through normal mount activity | none | traced |
| journal superblock | logical block 0 of the journal file (physical `bmap(0)`) | BS | after `journal=<inum>` creation: bytes 0-11 header `C0 3B 39 98 00 00 00 04 00 00 00 00`, 12: `s_blocksize`, 16: `s_maxlen = size/BS`, 20: `s_first = 1`, 24: `s_sequence = 0`, 28: `s_start = 0`, 32: `s_errno = 0`, 36..: all zero (**`s_nr_users` 0, no UUID**); after `journal=update` of a V1 superblock: header block type 4, bytes 36..end zero, `s_nr_users = 1` at 64, old 12..35 kept | none | traced (9.1, 9.2) |
| journal body | blocks 1 .. `s_maxlen - 1` | | all zero for the created journal (`jbd2_journal_create` zero-fills `j_maxlen` blocks); for `journal=update` unchanged | none | traced |

Worked numbers: minimum journal `JBD2_MIN_JOURNAL_BLOCKS` = 1024 blocks (1 MiB at BS 1024, 4 MiB at 4096); a `journal=<inum>` file smaller than that is refused (-EINVAL). The file length of the image is whatever the mke2fs size gave (unchanged by the driver). traced.

### B2. XATTR-016 via ext3 driver (`user.\xe9` in an xattr block)

mke2fs ext3-profile image (0.1); the ext3 driver allocates the xattr block with the normal block allocator (goal near the inode's group), writes `struct ext3_xattr_header` (magic 0xEA020000, `h_refcount` 1, `h_blocks` 1, `h_hash` from the rehash, 32-byte header), one entry (`e_name_len` 5 for `\xe9` plus the name after the `user.` index byte, `e_name_index` 1, value offset from the block end, `e_hash` with the sign behaviour of section 16), `i_file_acl = block`, `i_blocks += BS/512`. No checksum (ext3). Offsets within the block: header 0..31, first entry at 32; exact `e_*` field offsets (0x00 name_len, 0x01 name_index, 0x02 value_offs, 0x04 value_block, 0x08 value_size, 0x0C hash, 0x10 name) from the on-disk struct (documented; `fs/ext3/xattr.h` not read). Block number and inode number depend on the image and are not fixed (mke2fs G-numbers do not apply: ext3 profile has no flex_bg, so tables sit in every group). The `user.` prefix needs the `user_xattr` mount option (`default_mount_opts` of mke2fs already has it: mke2fs trace 12.1 `s_default_mount_opts 0xC`). Hash value for a signed-`char` machine vs unsigned: both computable from the loop in 16. traced for the loop; block placement unobserved (`ext3_xattr_set_handle` allocation not read).

### B3. CRYPT-012 via `-o test_dummy_encryption` (v5.7; later tags take `=v1`)

mke2fs layout with `-O encrypt` (or none: the mount sets the feature, 13.1) on the v5.7-compatible subset. Driver additions: `s_feature_incompat |= ENCRYPT (0x10000)` (commit at mount); for each new inode below `/` (and `/` itself is never encrypted): `i_flags |= EXT4_ENCRYPT_FL (0x800)`; xattr `index 9, name "c"` holding the v1 context (**28 bytes: version 1, contents mode 1, filenames mode 4, flags 0, 8 bytes of 0x42, 16 random bytes**), stored in-inode after `i_extra_isize` (the 256-byte inode area: `i_extra_isize` 32 -> in-inode xattr magic 0xEA020000 at inode offset 160, entry follows) when it fits, else in an xattr block. Directory entry names are AES-256-CTS ciphertext (padded to 4/8/16/32 by the flags); file data is AES-256-XTS ciphertext. The in-inode xattr offsets are from the extra-isize layout (documented: section 3, `ext4.h:723-729` @v4.3 `EXT4_XATTR_*` not read) and the exact bytes of the ciphertext need the dummy key: **unobserved**. Size of the image unchanged.

## Traps (guards or defaults a build from what an option is for would miss)

1. **Every route's image must pass the old driver's feature check (0.1).** The current mkfs.ext4 profile (metadata_csum, 64bit, orphan_file, ...) is mounted read-only or refused by ext4 @v2.6.28 / v3.1 / v3.4 (no metadata_csum before v3.5), and by every ext3 route (extents, flex_bg, 64bit refuse the mount; metadata_csum, huge_file, dir_nlink, extra_isize, uninit_bg refuse read-write).
2. **No journal, no mount**: ext4 @v2.6.28 and ext3 @v4.2 fail the mount of a volume without `has_journal` unless `-o journal=<inum>` creates one (so `^has_journal` alone never reaches the write).
3. ext4 @v2.6.28 puts extents on new files when the `extents` mount option is on; the `extent` feature turns it on at mount (`super.c:1971-1972`).
4. Online grow at v2.6.28 leaves `bg_flags = 0` and `bg_itable_unused = 0` on the added groups (no UNINIT flags); v5.19 sets BLOCK_UNINIT|INODE_UNINIT(|INODE_ZEROED). `s_overhead_clusters` is not touched by any of the resize calls; a following read-write mount rewrites it at v5.19.
5. TOPDIR on a file exists only on ext4 v2.6.28/v2.6.29 and ext3 v2.6.28; v2.6.30 (ext4) and v2.6.29 (ext3) already mask it.
6. `i_extra_isize` 28 is what the kernel writes up to v4.3 even when mke2fs set 32; from v4.4 it writes 32. The ext3 driver writes 4 (and no extra time fields).
7. Pre-1970 times: v2.6.28..v2.6.31 write `extra = 0xFFFFFFFF` (unmasked shift); v2.6.32..v4.3 write epoch 3; v5.2 writes epoch 0. 128-byte inodes and ext3 store 32-bit seconds only.
8. `journal=update` does nothing unless the journal superblock is V1 (type 3); mke2fs never writes V1. Conversion zeroes bytes 36..end of the journal superblock.
9. `journal=<inum>` creation: `s_sequence` 0, `s_nr_users` 0, no UUID, no `s_jnl_blocks`; file must be >= 1024 blocks and fully mapped; the whole file is zeroed at the mount.
10. The journal `64bit` flag rule changes at v3.5 (blocks > 2^32 before, `64bit` feature after); the csum-v2 journal at v3.16 needs `-o journal_checksum` or `journal_async_commit` (a plain mount clears it); the v2 tag stride is 10 / 14 with a 4-byte `t_blocknr_high` store overlapping the next tag.
11. Fast commit is off under `data=journal`; its area is the last 256 journal blocks, so the journal must exceed 1280 blocks.
12. `test_dummy_encryption` at v5.7 is a bare flag (no `=v1`); the fake context uses modes 1/4 and descriptor 0x42 x 8; it also sets the `encrypt` feature at a read-write mount.
13. The ext4 delete path wipes the freed entry only from v5.13; at v5.12 and in ext3 the name and type bytes survive in the merged `rec_len` gap (or in the `inode = 0` entry at offset 0).
14. ext3 + 64 KiB blocks mounts only on a host with 64 KiB pages; the whole-block entry's `rec_len` is 65535.
15. The xattr hash depends on the kernel build's `char` signedness (config), not on the filesystem.
16. Kernel-build facts not provable from the sources: architecture (`sizeof(tv_sec)`, `char` signedness, page size), config options (`CONFIG_EXT3_FS_XATTR`, `CONFIG_FS_ENCRYPTION`): `unobserved` for every route that names them.

## Coverage of the inputs

Options file (29 rows): `-O has_journal` (9, 12), `-I 256/128` (3, 4, 5), `-O extent` (14), `-O 64bit/^64bit` (10), `-O fast_commit` and `mount data=journal` (12), `-b 4096`, `-g 8192` (1), `-b 65536`, `dir_index`, `^metadata_csum` (8), `-O encrypt`, `test_dummy_encryption` (13), `inline_data` (12, 17), `metadata_csum`, `journal_checksum`, `journal_async_commit` (10.1), `user_xattr` (16), `journal=update`, `journal=<inum>` (9), `^has_journal` (9.1), `mmp` (15), `casefold` / `-E encoding` / `huge_file` / `project` (the writer part: 18, 14, 2). Operations: online resize (1), fallocate and extent writes (14), setattr/truncate (17), symlink (17), unlink (7), chattr (2), chown (5), touch (4), xattr set (16), `EXT4_IOC_CHECKPOINT` (11).
Not followed (unobserved): jbd2 commit and checkpoint bodies (`commit.c`), `journal_destroy` of jbd, `fscrypt` key derivation, `ext4_ext_zeroout` detail, `inline.c`, mballoc free path, `ext4_free_blocks_sb`, the casefold fold tables, v3.9 / v3.2 tag boundaries of several behaviours (stated as "from tag A to tag B" only where both were read).
