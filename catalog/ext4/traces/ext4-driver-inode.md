# Trace: ext4 driver, inodes, xattrs and file data (inode fields, times, owners, flags, xattrs, EA inodes, ACLs, inline data, block-mapped files, special files, symlinks)

Writer: `ext4 driver` (reference-writer, reference-reader). Sources: `linux` v7.3 (current); older forms from `linux` v2.6.28 and v3.1 (trees present),
v3.16 and v5.2 (only through `git grep` on the v7.3 repository: the checked-out folders are empty). Profile: `e2fsprogs:misc/mke2fs.conf.in` v1.47.4.
Other traces cover the rest: extent tree, fallocate, punch, migrate, bigalloc extents `ext4-driver-extents.md`; quota `ext4-driver-quota.md`; image layout
(G1, G2 geometries) `mke2fs.md` sections 12.1-12.3; field edits `debugfs.md`. Not repeated here.

Pointer abbreviations (all `linux:fs/ext4/...` v7.3 unless noted): `X` xattr.c, `XH` xattr.h, `I` inode.c, `A` ialloc.c, `IL` inline.c, `IND` indirect.c,
`F` file.c, `IO` ioctl.c, `S` super.c, `E` ext4.h, `ACL` acl.c, `ACLH` acl.h, `N` namei.c, `B` balloc.c, `MB` mballoc.c, `FA` `linux:fs/file_attr.c`,
`KD` `linux:include/linux/kdev_t.h`, `HU` `linux:include/linux/highuid.h`. `X@3.1` = same file at tag v3.1; `E@3.16`, `E@5.2` via `git grep`.
Marks: `traced` = followed in the code to the write; `documented` = stated in a comment or another trace, not followed; `unobserved` = the code does not settle it (runtime
state, allocator choice, timing, randomness, kernel config, a path not followed; the reason is given). The kernel is not run: "kernel builds" are mounts of an
image made by mke2fs and syscalls on it. All mount defaults are those of v7.3.

---

## 0. Constants, structures and helpers used by every section

### 0.1 Inode (`struct ext4_inode`, E:794-853; traced)

| offset | size | field | | offset | size | field |
|---|---|---|---|---|---|---|
| 0 | 2 | i_mode | | 100 | 4 | i_generation |
| 2 | 2 | i_uid (low 16) | | 104 | 4 | i_file_acl_lo |
| 4 | 4 | i_size_lo | | 108 | 4 | i_size_high |
| 8 / 12 / 16 / 20 | 4 each | i_atime / i_ctime / i_mtime / i_dtime | | 112 | 4 | i_obso_faddr |
| 24 | 2 | i_gid (low 16) | | 116 | 2 | i_blocks_high (osd2) |
| 26 | 2 | i_links_count | | 118 | 2 | i_file_acl_high (osd2; Hurd: h_i_mode_high) |
| 28 | 4 | i_blocks_lo | | 120 / 122 | 2 each | i_uid_high / i_gid_high (osd2) |
| 32 | 4 | i_flags | | 124 | 2 | i_checksum_lo (osd2; Hurd: low half of h_i_author) |
| 36 | 4 | osd1: i_version lo (Hurd: h_i_translator) | | 126 | 2 | l_i_reserved |
| 40 | 60 | i_block[15] | | 128 | 2 | i_extra_isize |

Extra part (present only as far as `128 + i_extra_isize` reaches; `EXT4_FITS_IN_INODE`, E:869-873): i_checksum_hi 130 (2); i_ctime_extra 132; i_mtime_extra 136; i_atime_extra 140;
i_crtime 144; i_crtime_extra 148; i_version_hi 152; i_projid 156 (4 each). Struct size 160, so the kernel's own extra size is 32.

| field ends at | needs i_extra_isize >= | consequence when it is smaller |
|---|---|---|
| 132 i_checksum_hi | 4 | checksum is the low 16 bits only (I:60-126) |
| 136 ctime_extra | 8 | ctime stored as 32 bit seconds, clamped to S32 range (E:913-920) |
| 140 mtime_extra / 144 atime_extra | 12 / 16 | same for mtime / atime |
| 148 crtime | 20 | `EXT4_EINODE_SET_XTIME` writes nothing (E:931-934); read back as {0,0} (E:962-970) |
| 152 crtime_extra | 24 | crtime seconds only |
| 156 i_version_hi | 28 | not written (I:4858-4860) |
| 160 i_projid | 32 | not written (I:4870-4872); `chattr -p` first grows the inode (IO:756-761) |

The first 4 bytes after the extra part are the in-inode xattr magic (`IHDR`, XH:65-69): at i_extra_isize 24 it sits on i_version_hi (152..155), at 28 on i_projid (156..159) (traced from the two offsets). All of this: traced.

### 0.2 xattr structures (XH:13-111; traced)

| thing | value |
|---|---|
| block header `ext4_xattr_header` | 32 bytes: h_magic 0xEA020000 @0, h_refcount @4, h_blocks @8 (always 1), h_hash @12, h_checksum @16, h_reserved[3] @20 |
| in-inode header | 4 bytes, `h_magic` 0xEA020000 at inode byte `128 + i_extra_isize` |
| entry `ext4_xattr_entry` | 16 bytes: e_name_len @0 (1), e_name_index @1 (1), e_value_offs @2 (2), e_value_inum @4 (4), e_value_size @8 (4), e_hash @12 (4), then e_name (no NUL) |
| `EXT4_XATTR_LEN(n)` | `(n + 3 + 16) & ~3`: names of 0 chars 16, 1-4 chars 20, 5-8 chars 24, 9-12 chars 28 ... |
| `EXT4_XATTR_SIZE(s)` | `(s + 3) & ~3` |
| terminator | 4 zero bytes after the last entry (`IS_LAST_ENTRY`: first u32 == 0) |
| `e_value_offs` base | **in a block: from block byte 0; in an inode: from the first entry (inode byte 128 + extra + 4)**, not from the header or the inode start (X:1806-1808 with `s->base`; ibody base `IFIRST`, X:2242) |
| name indexes | 1 user, 2 posix_acl_access, 3 posix_acl_default, 4 trusted, 5 lustre, 6 security, 7 system, 8 richacl, 9 encryption, 10 hurd (`gnu.`) (XH:19-28) |
| `EXT4_XATTR_MIN_LARGE_EA_SIZE(b)` | `b - LEN(3) - 32 - 4 = b - 56` (XH:90-91): 968 at 1024, 4040 at 4096 |
| `EXT4_XATTR_REFCOUNT_MAX` | 1024 (XH:16) |
| `EXT4_XATTR_SIZE_MAX` | 2^24 (XH:84; a check bound; the setxattr(2) VFS limit of 65536 is not ext4's: documented) |
| `EXT4_INODE_HAS_XATTR_SPACE` | `i_extra_isize != 0 && 128 + extra + 4 + 4 <= s_inode_size` (XH:107-111): false on 128-byte inodes |

### 0.3 Defaults from elsewhere (traced / documented)

| default | value | pointer |
|---|---|---|
| `s_want_extra_isize` (in memory) | `sizeof(ext4_inode) - 128 = 32` when `s_inode_size > 128`; raised to the superblock `s_want_extra_isize` / `s_min_extra_isize` only when the `extra_isize` feature is set; 0 on 128-byte inodes | S:4624-4649 |
| mke2fs writes | `s_min_extra_isize = s_want_extra_isize = sizeof(ext2_inode_large) - 128 = 32` (ext4 profile has `extra_isize`) | `e2fsprogs:lib/ext2fs/initialize.c:216-219`; `mke2fs.conf.in:14` |
| mount defaults | `user_xattr` and `acl` on regardless of the superblock (acl needs `CONFIG_EXT4_FS_POSIX_ACL`); `delalloc`, `dioread_nolock`, `block_validity` on; `i_version` always on | S:4426-4466, 2078-2079 |
| superblock `s_default_mount_opts` | mke2fs writes 0xC from `default_mntopts = acl,user_xattr` (values of the constants: documented); only `EXT4_DEFM_UID16` (-> `nouid32`) and `BSDGROUPS` (-> `grpid`) are read for inode behaviour | `mke2fs.conf.in:3`; S:4420-4425 |
| volume (`-t ext4`) | blocksize 1024 below 512 MiB (`small`), else 4096; inode 256; features `has_journal,extent,huge_file,flex_bg,metadata_csum,metadata_csum_seed,64bit,dir_nlink,extra_isize,orphan_file` on top of `sparse_super,large_file,filetype,resize_inode,dir_index,ext_attr`; `-o hurd` stanza: blocksize 4096, inode_size 128 | `mke2fs.conf.in:2-45`; `ext4-driver-extents.md` 0.5 |
| `s_csum_seed` | `s_checksum_seed` with `metadata_csum_seed`; else `crc32c(~0, s_uuid)` when `metadata_csum` **or `ea_inode`**; else 0 | S:4728-4734 |
| `i_csum_seed` | `crc32c(crc32c(s_csum_seed, le32 ino), le32 i_generation)` | A:1297-1304 |
| Hurd mode | `s_creator_os == 1` sets `HURD_COMPAT`; refused with `64bit` or `ea_inode` | S:4752-4769 |

---

## 1. Creating an inode (`ext4_create`, `ext4_mknod`, `ext4_symlink`, `ext4_mkdir`, xattr inode)

Records: EXT4-VAL-INODE-013/002/003/010/011/012/017/018/019/020/042/1023, OWNER-001, TIME-010/013, EXT4-VAL-SPECIAL-001/002/004/912, EXT4-VAL-INODE-006, bases of NAME/LINK/ALLOC/SB.

**Path:** `ext4_create` (N:2815-2848) / `ext4_mknod` (N:2850-2882) / `ext4_symlink` (N:3363-3455) -> `__ext4_new_inode` (A:933-1375) -> `ext4_mark_inode_dirty` (A:1353) -> `ext4_do_update_inode` (I:5770) -> raw inode buffer.

**Guards in `__ext4_new_inode`:** parent has `i_nlink == 0` -> EPERM (A:957); emergency state refuses (A:963); the chosen group has no free inode or a corrupt bitmap -> next group, `ENOSPC` after all
groups (A:1043-1131); group 0 refuses a bit below `s_first_ino` (A:1081-1087). **No-journal volumes skip a recently deleted inode** (`i_dtime` within 60 s, 360 s when the table block is dirty,
and an old in-core buffer exists) and take it only if nothing else is free (A:668-759, `check_recently_deleted = s_journal == NULL`).

**Defaults and writes** (traced, A:979-1347; raw fields land in `ext4_fill_raw_inode`, I:4783-4876):

| field | value | pointer |
|---|---|---|
| inode number | first zero bit of the chosen group's inode bitmap (bit 0 based; group 0 never below 11 or below the used reserved ones); a non-directory searches from the parent's group (`find_group_other`), a directory uses `find_group_orlov`: group choice itself not followed: `unobserved`. First file after a fresh `-t ext4` image: 13 (inode 12 is the orphan file) or 12 with `^orphan_file`, in group 0 | A:1017-1131; mke2fs trace 12.2 |
| mode / uid / gid | `inode_init_owner` (mode, sgid inheritance, fsuid/fsgid), or the parent's gid with `grpid`; `owner[]` for EA inodes | A:979-988 (VFS part: documented) |
| i_projid | parent's when `project` and the parent has PROJINHERIT, else 0 | A:990-994 |
| i_atime/i_ctime/i_mtime, i_crtime | all = current time (`simple_inode_init_ts`), `i_crtime = mtime`; nanoseconds kept only if the inode has the `_extra` words (section 3) | A:1263-1264 |
| i_generation | `get_random_u32()` | A:1294: random, `unobserved` |
| i_block | zero (`memset ei->i_data`), then per type below | A:1266 |
| i_flags | `ext4_mask_flags(mode, parent->i_flags & EXT4_FL_INHERITED) | i_flags` (EA inode: `EXT4_EA_INODE_FL`; encrypted: `ENCRYPT_FL`). `FL_INHERITED` = SECRM UNRM COMPR SYNC NODUMP NOATIME NOCOMPR JOURNAL_DATA NOTAIL DIRSYNC PROJINHERIT CASEFOLD DAX, masked by type (section 5) | A:1271-1273; E:545-575 |
| i_extra_isize | `s_want_extra_isize` (32; the mount option `debug_want_extra_isize` replaces it, section 2) | A:1308 |
| EXTENTS_FL + empty tree | only with the `extent` feature **and** mode regular, directory or symlink; other types stay block-mapped (zero i_block) | A:1341-1347 |
| `EXT4_STATE_MAY_INLINE_DATA` | `inline_data` feature, not encrypted, and (not DAX and not EA inode, or a directory) | A:1310-1314 |
| default ACL / security xattrs | `ext4_init_acl` then `ext4_init_security`, **before** the first dirtying; the first xattr write zeroes the whole raw inode (`STATE_NEW`) | A:1331-1339; X:2405-2409 |
| bitmaps / descriptor | inode bit set; `BLOCK_UNINIT` group gets its block bitmap initialized and the flag cleared; `INODE_UNINIT` cleared; `bg_itable_unused = ipg - ino` when `ino` above the old used mark; `bg_free_inodes_count` -1; `bg_used_dirs_count` +1 for a directory; bitmap and descriptor checksums recomputed (only with a descriptor checksum feature: `ext4_has_group_desc_csum`) | A:1149-1241 |
| i_blocks, i_disksize, i_file_acl, i_dtime | 0, 0, 0, 0 | A:1262-1275 |
| i_version | starts at 1 and `inode_inc_iversion` raises it only when the value was queried (statx/NFS): the on-disk low word is 1 for most files, `unobserved` | S:1414; X:2482; I:4854-4856 |
| raw bytes outside the fields above | zero for a new inode (`memset(raw, 0, s_inode_size)` when `STATE_NEW`, I:5787-5788) | traced |

**Values per type at creation:**

| type | mode | i_block | flags | size | links |
|---|---|---|---|---|---|
| regular (extents) | 0x8000 | extent header (extents trace section 1) | 0x80000 | 0 | 1 |
| regular (no `extent`) | 0x8000 | zero | 0 | 0 | 1 |
| directory | 0x4000 | first block comes from `ext4_init_new_dir` (directory area) | EXTENTS_FL when `extent` | block size, or 60 inline | 2 |
| symlink <= 59 target bytes (fast) | 0xA000|0777 = 0xA1FF | target + NUL at i_block[0..], EXTENTS_FL cleared | 0 | target length | 1 |
| symlink >= 60 bytes (slow) | 0xA1FF | block 0 holds target + NUL (extent or block map) | EXTENTS_FL when `extent` | target length | 1 |
| chr/blk device | 0x2000 / 0x6000 | section 8 | 0 | 0 | 1 |
| fifo / socket | 0x1000 / 0xC000 | zero (no extent header) | 0 | 0 | 1 |

Fast/slow split: target length with NUL `> EXT4_N_BLOCKS*4 = 60` is slow (N:3412-3434). `ext4_inode_is_fast_symlink` reads it back as `i_blocks - xattr_block == 0` (the xattr block counted as `EXT4_CLUSTER_SIZE >> 9` sectors),
**but on an `ea_inode` volume as `i_size != 0 && i_size < 60`** (I:151-164): the two tests differ for a fast-sized symlink that owns an xattr block, or for a zero-length slow case (traced).
Directory creation, `.`/`..` and inline directories belong to the directory area; the shared part is that an inline directory carries `system.data` (section 11).

**Parameter rules:** `-o grpid` / `bsdgroups` (and `s_default_mount_opts` BSDGROUPS) -> gid = parent's gid. `ext4_new_inode` does not set `HUGE_FILE_FL` (set only by the i_blocks writer, section 6); `INDEX_FL` comes with directory growth (directory area). No option changes the number of the root or lost+found (mke2fs).

---

## 2. `i_extra_isize`: new inodes, growth, the mount option

Records: EXT4-VAL-INODE-014, INODE-018, INODE-019, INODE-851..856, EXT4-VAL-TIME-001/014, XATTR-002.

- New inode: `i_extra_isize = sbi->s_want_extra_isize` (A:1308); with a 128-byte inode it stays 0 and nothing of section 0.1 past offset 128 is written (I:4870).
- **`-o debug_want_extra_isize=n`**: parsed `fsparam_u32`; refused when `n` is odd or below 4 (S:2291-2296); refused when `n > s_inode_size - 128` (S:2816-2822); applied in `ext4_apply_options` **after** `ext4_inode_info_init` has set the default, so it wins (S:5413 before 5428; APPLY at S:2896). **`n` need not be a multiple of 4** (6, 10, ...): such an inode is created with an odd-quad extra size and `ext4_iget` then refuses it (`i_extra_isize & 3`, I:5388-5398). `n` less than 32 makes every new inode carry that smaller extra part (section 0.1 table decides which fields exist).
- **Growth** (`__ext4_mark_inode_dirty`, I:6690-6713): at every dirtying of an inode whose `i_extra_isize < s_want_extra_isize`, `ext4_try_to_expand_extra_isize` runs (I:6589-6631). It is skipped with `-EOVERFLOW` when `STATE_NO_EXPAND` is set, `-EBUSY` while the superblock is not active (mount) or the xattr lock is busy, `-ENOSPC` when `ext4_journal_extend` fails.
  - No in-inode xattrs (`!STATE_XATTR` or no magic): the new bytes are zeroed and `i_extra_isize` set; nothing else moves (I:6554-6562). The following `ext4_fill_raw_inode` then writes ctime/mtime/atime extras, crtime, version_hi and projid from memory in the same update (I:4823-4872).
  - With in-inode xattrs: `ext4_expand_extra_isize_ea` (X:2765-2867): free space in the inode body (`ifree`) >= the difference -> shift the entries and lower every in-inode value offset by the difference (X:2582-2602, 2849-2855); otherwise entries (never `system.data`) are moved to the xattr block, smallest that fits first (X:2696-2759, `ext4_xattr_move_to_block` X:2607-2694); if still no room and `s_min_extra_isize != 0` it retries once with that smaller target (X:2824-2828, 2840-2846); failure sets `STATE_NO_EXPAND` and logs once per mount.
  - Quota not initialized -> `-EAGAIN` (I:6569-6570).
- A stored `i_extra_isize == 0` on a >128-byte inode is read as 32 and written back as 32 on the next update (I:5546-5551, 4857-4862): the old bytes 128..159 are not cleared. In-inode xattrs are then **not** parsed on that read (`ext4_iget_extra_inode` runs only for a non-zero stored value, I:5547-5556).
- Era: until v4.x (tag not in the sources; `E@3.16` ends the struct at `i_version_hi`, `E@5.2` has `i_projid`) the kernel's extra size is 28: `sizeof(ext4_inode) - 128` (E@3.16:690-697; E@5.2:740-748). mke2fs v1.42.13 and earlier wrote 28 as well (EXT4-VAL-INODE-014; mke2fs trace). The tag where it became 32 is `unobserved`.

**Hurd (HURD_COMPAT) writes:** `ext4_fill_raw_inode` skips `i_file_acl_high`, `i_disk_version`, `i_version_hi` **and `i_extra_isize`** when the superblock creator OS is Hurd (I:4830-4832, 4853-4864). A new inode on a Hurd volume with 256-byte inodes therefore has on-disk `i_extra_isize 0` while in-inode xattrs are laid out after byte 160; on reread the inode is taken as extra 32 and its in-inode xattrs are not parsed (previous bullet). `i_uid_high`/`i_gid_high` and `i_projid` are written as for Linux; the inode checksum is not written when creator OS is not Linux (I:116-119). Traced. Behaviour on the Hurd side is `unobserved`.

---

## 3. Timestamps and extra epoch bits

Records: EXT4-VAL-TIME-001..019, INODE-852/853, XATTR-1002 (cluster), A:1263.

**Path:** `touch`/`utimensat` -> VFS `setattr_copy` -> `timestamp_truncate` (`linux:fs/inode.c:2849-2852`: clamp to `sb->s_time_min..s_time_max`, truncate to `s_time_gran`) -> `ext4_do_update_inode` -> `EXT4_INODE_SET_*` (E:896-934).

| rule | value | pointer |
|---|---|---|
| `s_time_gran`, `s_time_max`, `s_time_min` | `s_inode_size >= 144` (offset of `i_atime_extra` + 4): gran 1 ns, max `EXT4_EXTRA_TIMESTAMP_MAX = 2^34 - 1 - 2^31 = 0x37FFFFFFF`; **128-byte inode (below 144): gran 1 s, max `S32_MAX` 2147483647**; min `S32_MIN` always | S:4613-4621; E:2172-2174 |
| clamp consequence | `touch -d @-2147483649` stores -2147483648; `touch -d @2147483648` on a 128-byte inode stores 2147483647; `touch -d @16299260424191` stores 0x37FFFFFFF | traced (clamp is VFS: documented) |
| encode | `epoch = ((sec - (s32)sec) >> 32) & 3`; `extra = epoch | nsec << 2`; low word = `(u32)sec`. Written only if the inode's extra part covers the `_extra` word, else the low word is `clamp(sec, S32_MIN, S32_MAX)` and the extra word is untouched | E:896-920 |
| decode | `sec = (s32)low + (epoch << 32)`; `nsec = extra >> 2` | E:902-911 |
| fits test | per inode, `128 + i_extra_isize`, **not** the superblock inode size | E:869-873 |
| crtime | written only if `i_extra_isize >= 20`, same encoding; `i_crtime_extra` needs >= 24 | E:931-934 |

Worked encodings (extra epoch bits v7.3 | base word): 1901-12-13 (-2^31): 0 | 0x80000000. 1950-06-15 (-616896000): 0 | 0xDB3AEA00. 1969-12-31 (-1): 0 | 0xFFFFFFFF.
2000-01-01 (946684800): 0 | 0x386D4380. 2038-01-19 03:14:08 (2^31): 1 | 0x80000000. 2070-01-01 (3155760000): 1 | 0xBC191380. 2200-01-01 (7258118400): 2 | 0xB09E1900.
2350-01-01 (11991628800): 3 | 0xCAC1BC00. Maximum 0x37FFFFFFF (15032385535, year 2446-05-10): 3 | 0x7FFFFFFF. (computed from the traced encode.)
**Older form** (`E@3.1:667-672`, `E@3.16:729-734`, up to the change before v5.2 `E@5.2:801-805`; tag `unobserved`): `epoch = (sec >> 32) & 3` (plain high bits; arithmetic shift, so dates before 1970 get epoch 3), nsec as now:
2070 -> epoch 0 (reads as a pre-1970 date on those kernels), 1950 -> 3, 2200 -> 1, 2350 -> 2, 2^31 -> 0. The v7.3 comment names the 1901-1970 `1,1` quirk (E:890-893). Era for a past-form record: `older:ext4 driver` (<= v3.16).

Times that the driver updates by itself: `ctime` on every inode change including each xattr set (X:2481) and `chattr` (IO:680); `mtime`+`ctime` on write, truncate (I:6149, IL:1965); `atime` on read (not traced here); `dtime` at final delete (section 12).
EA inodes overwrite them (section 9.6). The moment a time is stored is the next inode update, not the syscall: `unobserved` for ordering.

---

## 4. Owners, `i_uid_high`, `nouid32`, project id, i_version, i_generation

Records: OWNER-001/002/003/008, HURD-002/004, INODE-015/017/019.

- Write (`ext4_fill_raw_inode`, I:4794-4821): without `nouid32`: `i_uid = low16(uid)`, `i_gid = low16(gid)` at 2 / 24; `i_uid_high`/`i_gid_high` = high 16 bits at 120 / 122.
  So 65535 -> 0xFFFF / 0; 65536 -> 0 / 1; 70000 -> 4464 / 1; 131072 -> 0 / 2 (an id with a zero low half looks like root to a 16-bit reader). With `nouid32` (mount option or `EXT4_DEFM_UID16` in `s_default_mount_opts`): `fs_high2lowuid` = ids above 65535 become `fs_overflowuid` (default 65534, `HU:47, 82-91`), high words 0.
- **A deleted inode (`i_dtime != 0` and not orphan-tracked) is written with `i_uid_high = i_gid_high = 0`** (I:4806-4809); the low halves stay. So the on-disk owner of a deleted file with a high uid reads as its low 16 bits (OWNER-008).
- `i_projid`: written only with `i_extra_isize >= 32` (I:4870-4872) and only with the `project` feature (a non-default id on a volume without it makes the update fail `EFSCORRUPTED`, I:4866-4868). Set by `FS_IOC_FSSETXATTR`, inherited from a PROJINHERIT parent (A:990-994). `EXT4_INODE_SIZE <= 128` -> `EOPNOTSUPP` (IO:734-735); no `project` feature and id != 0 -> `EOPNOTSUPP` (IO:727-732); an inode whose extra part is below 32 is grown first with `s_want_extra_isize` (IO:756-761); a quota file -> `EPERM`.
- `i_version`: low word at 36, high word at 152 (when it fits), both from the in-memory 64-bit counter; Hurd mode writes neither (I:4853-4864). EA inodes keep a reference count in it (section 9.6).
- `i_generation`: random at creation; `EXT4_IOC_SETVERSION` (chattr -v) sets it, refused with `ENOTTY` when `metadata_csum` is on (IO:1552-1596). The inode checksum seed depends on it.

---

## 5. Inode flags (`chattr`, `FS_IOC_SETFLAGS`, `FS_IOC_FSSETXATTR`)

Records: INODE-025/029/042/1083, INODE-8220 (flags not used), CASEFOLD bases.

**Path:** ioctl -> `vfs_fileattr_set` (FA:268-310: owner or capable; merges old bits) -> `fileattr_set_prepare` (FA:184-250) -> `ext4_fileattr_set` (IO:1011-1039) -> `ext4_ioctl_setflags` (IO:590-713) -> `ext4_mark_iloc_dirty`.

| step / guard | condition | result |
|---|---|---|
| bits outside `EXT4_FL_USER_VISIBLE` | any | `EOPNOTSUPP` (IO:1018-1019) |
| bits masked to `EXT4_FL_USER_MODIFIABLE` | the others are silently dropped (e.g. COMPRBLK, ENCRYPT, INDEX, VERITY, INLINE_DATA) | IO:1027 |
| type mask: regular file keeps all but DIRSYNC, TOPDIR, CASEFOLD, PROJINHERIT; directory keeps all; any other type (symlink, device, fifo, socket) keeps only NODUMP and NOATIME | a requested bit outside it -> **whole call fails `EOPNOTSUPP`** (not masked) | E:553-575; IO:1028-1029 |
| IMMUTABLE/APPEND change | needs `CAP_LINUX_IMMUTABLE` (FA:194-196); with IMMUTABLE already set and kept, any other change or a project id change -> `EPERM` | IO:534-550 |
| JOURNAL_DATA change | needs `CAP_SYS_RESOURCE` (IO:609-612); `ext4_change_inode_journal_flag` afterwards | IO:689-703 |
| DAX | refused against VERITY/ENCRYPT/JOURNAL_DATA/INLINE_DATA (`EOPNOTSUPP`) | IO:567-588 |
| CASEFOLD change | needs the `casefold` feature, a directory, empty (`EOPNOTSUPP`/`ENOTDIR`/`ENOTEMPTY`) | IO:622-637 |
| EXTENTS change | triggers `ext4_ext_migrate` / `ext4_ind_migrate` (extents trace section 7); the flag itself is skipped in the loop | IO:619, 670, 704-709 |
| quota file | `EPERM` | IO:601 |
| write | each modifiable bit except JOURNAL_DATA and EXTENTS set/cleared, `ctime` = now, `i_version`++ | IO:666-683 |

Letter to bit (documented from `chattr`, bits traced in E:481-513): s SECRM 0x1, u UNRM 0x2, c COMPR 0x4, S SYNC 0x8, i IMMUTABLE 0x10, a APPEND 0x20, d NODUMP 0x40, A NOATIME 0x80, j JOURNAL_DATA 0x4000, t NOTAIL 0x8000, D DIRSYNC 0x10000, T TOPDIR 0x20000, e EXTENTS 0x80000, x DAX 0x2000000, P PROJINHERIT 0x20000000, F CASEFOLD 0x40000000.
`chattr +c` stores COMPR (0x4) and does nothing else. The `FSSETXATTR` path keeps the other `flags` from the old value and can set only IMMUTABLE, APPEND, SYNC, NOATIME, NODUMP, DAX, PROJINHERIT (+ projid), because `fileattr_fill_xflags` knows no others (FA:25-41, 285-293).
**Flags are not cleared by the driver at creation except through the inherit mask**: a file created in a directory with `+S` (SYNC) inherits it (A:1271).

---

## 6. `i_blocks`, `i_size`/`i_disksize`, `huge_file`, `large_file`, size limits

Records: EXT4-VAL-INODE-017/011/012, EXT4-VAL-INODE-001..010, 694, HURD-951, SPARSE-*.

- **i_blocks unit** (`ext4_inode_blocks_set`, I:4739-4781): value in 512-byte sectors, `i_blocks_lo` (28) + `i_blocks_high` (116, 16 bits). Up to 2^32 - 1: low word only, `HUGE_FILE_FL` cleared. Above, **requires `huge_file`** (else the update fails `EFSCORRUPTED`, I:4762-4763): up to 2^48 - 1 sectors stored the same way, flag cleared; **above 2^48 - 1 sectors: `HUGE_FILE_FL` (0x40000) set and the count stored in file-system blocks** (`i_blocks >> (blkbits - 9)`). Without `huge_file` the largest allocation is therefore 2^32 - 1 sectors (a little under 2 TiB). Read back at I:5180-5195.
- i_blocks content: data blocks + indirect/extent-tree blocks + one xattr block (a cluster for bigalloc: `EXT4_C2B(1)`, MB:6271-6284 with ar.len 1) in sectors; EA-inode data blocks count to the EA inode, not the parent (section 9.6). Bigalloc: whole clusters (extents trace section 8).
- `i_size`: stored by `ext4_isize_set`: low 32 at 4, high 32 at 108, **always written** (I:4834, E:3540-3544); read: high word used only for regular files or with `largedir` (E:3529-3538). `i_disksize` is what is written (not `i_size`); it follows `i_size` at truncate, inline write, and at writeback for buffered data (`unobserved` timing).
- **`large_file`**: when `i_disksize > 0x7fffffff` and the superblock has no `large_file` (or rev 0), `ext4_do_update_inode` sets the feature in the superblock and forces a handle sync (I:5792-5796, 5814-5828). So a `^large_file` volume has the bit set by the first 2^31-byte file (FILESIZE-005/006): 2147483647 keeps it off, 2147483648 turns it on. mke2fs profile has it on anyway.
- **Limits** (S:3467-3574; blocks are fs blocks):

| block size | `s_maxbytes` extent file, `huge_file` | extent file, no `huge_file` | `s_bitmap_maxbytes` (block-mapped), `huge_file` | block-mapped, no `huge_file` |
|---|---|---|---|---|
| 1024 | 4398046510080 (`(2^32-1)<<10`) | 2199023254528 | 17247252480 (16843020 blocks = 12 + 256 + 256^2 + 256^3) | same: the tree is the limit |
| 2048 | 8796093020160 | 2199023253504 | 275415851008 (134480396 blocks) | same |
| 4096 | 17592186040320 | 2199023251456 | 4402345721856 (1074791436 blocks) | 2196873666560 (536346110 blocks) |
| 8192 | 35184372080640 | 2199023247360 | 70403120791552 (8594130956 blocks) | 2197948973056 (268304318 blocks) |
| 65536 | 281474976645120 | 2199023190016 | 288247969412284416 (4398314962956 blocks) | 2198888906752 (33552382 blocks) |

  (computed from the traced formulas with a 64-bit `MAX_LFS_FILESIZE` = 2^63 - 1: kernel is 64-bit: `unobserved` for 32-bit builds.) Extent files: last usable logical block 2^32 - 2 (EXTENTS trace 10). Block-mapped: `truncate`/write beyond `s_bitmap_maxbytes` -> `EFBIG` (I:6086-6092; F:291-297); the data block number goal is masked to 32 bits (IND:261) and the allocator refuses block-mapped inode preallocations past 2^32 (MB:4984-4994): the full allocator guarantee for non-extent files is `unobserved` (not followed past this).
- A non-extent inode on a bigalloc volume: allocation is refused `EFSCORRUPTED` (IND:602-607).
- 128-byte-inode/no-extra volumes: nothing in 0.1 past byte 128 exists, so no `i_projid`, no crtime, no version_hi.

---

## 7. Block-mapped files (`^extent`, special types, EA inodes on `^extent`)

Records: BLOCKMAP-001..007/927/937, EXT4-VAL-INODE-001/002, EXT4-VAL-BLOCKMAP-010..007, XATTR-026, INODE-1069 (variant).

**Path:** buffered write -> `ext4_da_write_begin` -> writeback / `ext4_map_blocks` (I:700) -> `ext4_ind_map_blocks` (IND:530-670) -> `ext4_alloc_branch` (IND:328-412) -> `ext4_splice_branch` (IND:425-500).

| item | value | pointer |
|---|---|---|
| tree | `i_block[0..11]` direct, `[12]` IND, `[13]` DIND, `[14]` TIND; `ptrs = bs/4` pointers per indirect block | E:472-476; IND:74-112 |
| file block ranges | 0..11 direct; 12..12+p-1 IND; 12+p..12+p+p^2-1 DIND; then TIND up to `12+p+p^2+p^3-1`; p = 256 / 512 / 1024 at 1024 / 2048 / 4096 (so IND starts at 12, DIND at 268 / 524 / 1036, TIND at 65804 / 262668 / 1049612) | IND:86-103 |
| path of an allocation | all blocks of the chain below the first missing link are allocated first: indirect blocks (metadata allocator) then the data run (`ext4_mb_new_blocks`); indirect blocks zero-filled, only the last (data holder) written, new pointer slot in the indirect block set to `b, b+1 ...` for the run; **the link in the parent is set last** | IND:338-388, 447 |
| run length | contiguous blocks mapped at once never cross an indirect-block boundary (`blocks_to_boundary`, IND:288-300) | traced |
| goal | block to the left in the same pointer array, else the indirect block's own block, else the inode's group (`ext4_inode_to_goal_block`: flex group of the inode, **second group for regular files when the flex size >= 4**, no colour with delalloc); masked to 32 bits | IND:217-263; B:966-1006 |
| holes | no allocation; i_blocks counts only allocated blocks; `truncate` up allocates nothing | traced |
| unmap / truncate | `ext4_ind_truncate` / `ext4_ind_remove_space`: not followed (`unobserved` for stale pointer bytes) | |
| allocation count in `i_blocks` | data blocks plus every indirect/double/triple block, each x (bs/512) | traced |

Worked i_blocks (EXT4-VAL-BLOCKMAP-002, `-b 1024`, 4 data blocks at 0, 12, 268, 65804): metadata = IND 1; DIND 1 + IND 1; TIND 1 + DIND 1 + IND 1 = 6; i_blocks = (4 + 6) * 2 = 20 sectors (record agrees; traced).
Sparse single block at the first TIND position (EXT4-VAL-BLOCKMAP-004 at 1024): file block 12+256+65536 = 65804: chain TIND(1) + DIND(1) + IND(1) + data(1) = 4 blocks, i_blocks 8 sectors; i_size = 65805 * 1024 = 67384320 when the write is a full block (the write extends i_size to offset + length).
Largest file (EXT4-VAL-BLOCKMAP-005, EXT4-VAL-INODE-001/002): last block number = `bitmap_maxbytes/bs - 1`: 1024: 16843019; 4096 with `huge_file`: 1074791435; without `huge_file`, the last block is lower: 4096 -> 536346109 (traced from S:3502-3574).
Dense file length: the numbers of data blocks listed in the records (12, 13, 12+p, 13+p, 12+p+p^2): exactly the ones at which the next pointer level is entered (traced from IND:86-103).

**Interplay:** `^extent` volume: **every** regular file, directory and non-fast symlink is block-mapped; `fallocate`, `zero_range`, collapse/insert are `EOPNOTSUPP` on them (extents trace 5.1). `chattr +e` migrates (extents trace 7).

---

## 8. Special files and device numbers

Records: EXT4-VAL-SPECIAL-001/002/004/912, INODE-1023.

- `init_special_inode` sets `i_rdev`; the raw encoding is written by `ext4_fill_raw_inode` at I:4837-4847:
  - `old_valid_dev` (major < 256 and minor < 256): `i_block[0] = (major << 8) | minor` (u16 range), `i_block[1] = 0`. Example 255:255 -> 0x0000FFFF.
  - else: `i_block[0] = 0`, `i_block[1] = new_encode_dev = (minor & 0xff) | (major << 8) | ((minor & ~0xff) << 12)`, `i_block[2] = 0`. Example 8:300 -> (300 & 0xff = 0x2C) | (8 << 8 = 0x800) | ((300 & ~0xff = 0x100) << 12 = 0x100000) = 0x0010082C; 4095:1048575 -> 0xFFF00 | 0xFF | 0xFFF00000 = 0xFFFFFFFF. (KD:24-44; computed.)
  - `i_block[3..14]` of a device inode keep the zero from creation.
- i_size 0, i_blocks 0, no extent header, no EXTENTS_FL; mode types 0x2000/0x6000 (A:1341-1347 type test).
- FIFO / socket: `i_block` all zero; `ext4_special_inode_operations`. A fifo in a `+i`/`+S` parent inherits inherited flags masked to NODUMP/NOATIME only (A:1272; E:557, 574).
- **Symlinks** are section 1; the slow symlink's block is a normal data block holding target + NUL, i_size = length without NUL (N:3337-3361).

---

## 9. Extended attributes

Records: XATTR-001..038, 950/951/970/990, 1002/1004/1079/1088/1089, 3301, 4001, 4204, 7061, EXT4-VAL-INODE-012, INLINE-008/009, ACL-*.

### 9.1 Path and placement algorithm (`setxattr(2)` -> handler -> `ext4_xattr_set` / `ext4_xattr_set_handle`)

`ext4_xattr_user_set` (`user.`, needs mount `user_xattr`, else `EOPNOTSUPP`), `ext4_xattr_trusted_set` (any mount; privilege is the VFS's), `ext4_xattr_security_set`, `ext4_xattr_hurd_set` (`gnu.`, index 10, **also gated by `user_xattr`**; works on any creator OS), ACL via `ext4_set_acl` -> `__ext4_set_acl` (section 10): `xattr_user.c`, `xattr_trusted.c`, `xattr_security.c`, `xattr_hurd.c` -> `ext4_xattr_set` (X:2539-2576: journal credits, retry on `ENOSPC`) -> `ext4_xattr_set_handle` (X:2351-2501).

Guards in `ext4_xattr_set_handle`: name is NULL -> `EINVAL`; **name after the prefix longer than 255** -> `ERANGE` (X:2371-2374); not enough journal credits -> `ENOSPC` (journaled only); `XATTR_CREATE` on an existing name -> `EEXIST`, `XATTR_REPLACE` on a missing one -> `ENODATA`; removing a missing name is a no-op; **setting the same value again returns before any write** (`ext4_xattr_value_same`, X:2438-2442); a corrupted block or in-inode area -> `EFSCORRUPTED` (X:186-297). A `STATE_NEW` inode's raw bytes are zeroed first (X:2405-2409).

Placement (X:2431-2478), `is` = in-inode, `bs` = block:
1. Remove: from wherever it is.
2. Set: `i.in_inode = 1` up front **only when `ea_inode` is on and `SIZE(value_len) > MIN_LARGE_EA_SIZE(bs)`**: value >= 969 at 1024, >= 4041 at 4096 (X:2444-2447).
3. Try the inode body (`ext4_xattr_ibody_set`); on success, if the name also existed in the block remove it there.
4. `ENOSPC` from the body (no extra space, or not enough room): set in the block (`ext4_xattr_block_set`); then remove a stale copy from the body.
5. `ENOSPC` from the block as well, with `ea_inode` on, a non-empty value and not already in-inode: **retry the whole thing with `in_inode = 1`** (X:2466-2476).
6. On success: `ext4_xattr_update_super_block` sets the `ext_attr` compat feature if missing (X:849-864, so a volume made `^ext_attr` gains it at the first xattr), `ctime` = now, `i_version`++, inode dirtied.

`ext4_xattr_set_entry` (X:1633-1857) does the byte work; its guards: same padded size as the old value -> rewritten in place (X:1656-1669); `free < LEN(name_len) + new_size` -> `ENOSPC` where `free = min_offs - (offset of the last entry end) - 4` (+ the old entry and value when replacing) (X:1688-1698); **with `ea_inode` on, a block value must leave `EXT4_XATTR_BLOCK_RESERVE = min(bs/8, 1024)` bytes (128 at 1024, 512 at 4096, 1024 at 8192+) free for entries**: `(min_offs + old_size - new_size) < reserve` -> `ENOSPC` (X:1631, 1706-1712).

### 9.2 In-inode area (traced X:2230-2304, 1633-1857)

- Located at `128 + i_extra_isize`: magic (4) then entries; values grow down from the inode end; `min_offs` starts at `s_inode_size - 128 - i_extra_isize - 4`.
- Entries are **appended in set order, not sorted** (`xattr_find_entry(..., sorted = 0)`, X:2247).
- **Entry hash is 0 for in-inode entries** (`is_block` false and not `in_inode`, X:1839-1847); an EA-inode entry carries the hash of the crc32c.
- Magic set when any entry exists, **cleared to 0 and `STATE_XATTR` cleared when the last entry is removed** (X:2295-2300). Value bytes are zero padded to 4; removing a value shifts the lower values up and fixes offsets (X:1740-1760).
- Not available: `i_extra_isize == 0` or `128 + extra + 8 > s_inode_size` (XH:107-111): on a 128-byte inode every xattr goes to the block (XATTR-002/003).

Capacity (`avail = s_inode_size - 128 - extra - 4`; one entry of name length 1-4 needs 20 + padded value + 4 terminator):

| inode size / extra | first entry at inode byte | avail | max value, 1-4 char name | max value, 5-8 char name | `system.data` inline max (60 + ...) |
|---|---|---|---|---|---|
| 128 / 0 | none | 0 | block only | | |
| 256 / 32 | 164 | 92 | 68 | 64 | 128 |
| 256 / 28 | 160 | 96 | 72 | 68 | 132 |
| 256 / 24 | 156 | 100 | 76 | 72 | 136 |
| 512 / 32 | 164 | 348 | 324 | 320 | 384 |
| 1024 / 32 | 164 | 860 | 836 | 832 | 896 |
| 8192 / 32 | 164 | 8028 | 8004 | 8000 | 8064 |

Value limits are `avail - 4 - LEN(name_len)`; (computed from the traced formulas). EXT4-VAL-XATTR-008 (every byte used, 256/32): `user.a` with a value of 65..68 bytes: entry 164..183, terminator 184..187, value 188..255, `e_value_offs` 24 (traced).
Worked example (256/32): `user.abc` = "hello": magic `00 00 02 EA` at 160..163; entry at 164: `03 01 | e_value_offs = 84 (0x54, 0x00) | e_value_inum 0 | e_value_size 5 | e_hash 0 | "abc"` + 1 pad byte (entry 164..183); terminator 184..187; value "hello\0\0\0" at 248..255.

### 9.3 Block (traced X:1903-2228, 3037-3221)

- Allocation: a **new block when the inode has none**: `ext4_new_meta_blocks` with goal = first block of the inode's block group (X:2129-2132), first-fit from there; `i_file_acl` = its number (64-bit; low word at 104, `i_file_acl_high` at 118 unless Hurd mode, I:4830-4833; on read the high part is used only with `64bit`, I:5481-5483); `i_blocks` += one block (cluster with bigalloc); one block of quota. `h_magic`, `h_refcount` 1, `h_blocks` 1, everything else zero until set.
- Entries start at byte 32, **sorted by (name_index, name_len, name bytes memcmp)** (`xattr_find_entry(..., sorted = 1)`, X:319-346, 1893); values grow down from byte `bs`; `e_value_offs` from block byte 0; terminator after the last entry.
- `e_hash` (block entries and EA-inode entries only): `h = 0; for each name byte: h = (h << 5) ^ (h >> 27) ^ (unsigned char)c; for each 32-bit LE word of the padded value (new_size >> 2 words): h = (h << 16) ^ (h >> 16) ^ word`; for an EA-inode entry the "value" is the single word `crc32c(s_csum_seed, value)` (X:3153-3169, 1826-1846). **v7.3 hashes name bytes as unsigned char on every architecture** (the signed form `ext4_xattr_hash_entry_signed` exists only to accept old hashes on verify, X:3176-3191, 497-534); v5.2 used plain `char` (`git grep v5.2 fs/ext4/xattr.c:3085-3093`), so volumes written by old kernels on signed-char architectures (x86) carry the signed hash for names with a byte >= 0x80; the fix tag is `unobserved`. Block sorting uses `memcmp` (unsigned) either way.
- `h_hash` = fold of the entries' `e_hash`: `h = (h << 16) ^ (h >> 16) ^ e_hash` over the entries in order; **0 as soon as one entry hash is 0** (X:3203-3221). A block with `h_hash` 0 is never shared (X:3121-3122).
- `h_checksum` (with `metadata_csum`): `crc32c(s_csum_seed, le64 block_number)`, then bytes 0..15, then 4 zero bytes in place of the checksum, then bytes 20..bs-1 (X:128-147; `s_csum_seed`, so the same bytes verify for every inode that shares the block); without `metadata_csum` it stays 0.
- Cloning vs in-place: a block with `h_refcount == 1` is changed in place (after removing its cache entry); with refcount > 1 the block is copied, the new copy gets refcount 1, and the old one is released (X:1944-1990, 2190-2193). Releasing: refcount > 1 -> `h_refcount` -1; ==1 -> block freed through `ext4_free_blocks` (whether the bytes are cleared: not followed, `unobserved`), and with `ea_inode` the entry references are dropped first (X:1277-1367).
- Block with no entries left: not kept; `i_file_acl = 0` and the block released (X:2044, 2187-2193).

### 9.4 Sharing (mbcache) (traced X:2043-2115, 3110-3143)

- After a set, when the block has entries, `ext4_xattr_block_cache_find` looks for an **identical** block (same `h_hash`, entries compared by hash, index, name, value size, value inode, bytes of values) among blocks in the in-memory cache; found -> the inode points to it and `h_refcount` +1 (the new copy is discarded, a quota block charged to the inode); a hit past 1024 references is refused and the search repeats (X:2082-2098). Not found: a new block is allocated and inserted in the cache.
- **The cache is in memory only**: an entry is added when a block is created (X:2175), kept after an in-place change (X:2119), or read by getxattr / listxattr (X:611, 780); it is removed when the block is changed in place (X:1955) or freed (X:1305); it is empty after a mount. Two inodes only share a block if the first block was made or read since the mount, so the creation order in the build matters (`unobserved` for the cache state at any moment). `-o nombcache` (alias `no_mbcache`) turns sharing off (S:5572-5586; can't be enabled on remount S:6695). Records XATTR-011/012: identical sets on two files -> one block, `h_refcount` 2; the 1025th inode with the same set gets its own block (X:2082-2101: sharing stops at `ref >= 1024`).
- With `ea_inode` the second inode with an identical large value shares the **EA inode** (`ext4_xattr_inode_cache_find` with `s_ea_inode_cache`, X:1531-1577, 1595-1601): reference count of the EA inode +1 (section 9.6).

### 9.5 Value in the block: limits (block size `bs`)

`bs - 32 - 4 - LEN(name_len) >= SIZE(value_len)` (X:1688-1698), e.g. an empty block at 1024: 988 - 20 = value up to 968 for a 1-char name; with `ea_inode` also `SIZE(value) <= bs - reserve` (896 at 1024, 3584 at 4096, for a block holding only this value; the plain limit is 968 / 4040 for a 1-char name). Values between `bs - reserve` and `MIN_LARGE_EA_SIZE` (3585..4040 at 4096) are placed by the retry (9.1 step 5) in an EA inode. Without `ea_inode`, a value that does not fit the block: `ENOSPC` to the caller (the setxattr(2) VFS limit of 65536 bytes: documented).
XATTR-009 (value that fills the block): `SIZE(value) = bs - 36 - LEN(name)`; one more byte -> `ENOSPC`.
Block sizes above PAGE_SIZE (XATTR-1004, 65536 blocks): mount allowed except with `encrypt` (S:5134-5150); the folio order depends on CONFIG_TRANSPARENT_HUGEPAGE and the kernel (`unobserved`); `e_value_offs` is a u16 and still fits: the first value lands at `65536 - SIZE(v)` (at most 65532), empty values store offset 0 (traced from X:1806-1808; `cpu_to_le16`).

### 9.6 EA inodes (`ea_inode` feature, kernel v4.13+)

- Creation (`ext4_xattr_inode_create`, X:1476-1528): `ext4_new_inode(root, S_IFREG | 0600, goal = parent ino + 1, owner = parent uid/gid, EXT4_EA_INODE_FL)`; flags EA_INODE_FL (0x200000) + EXTENTS_FL when `extent`; no inline data (A:1313); **ref count 1 in `i_ctime` seconds (high word) and the low 32 bits in i_version (osd1 @36): ctime = 0, i_version = 1** (`ext4_xattr_inode_set_ref`, X:354-364); **the hash `crc32c(s_csum_seed, value)` in `i_atime` seconds** (X:366-374, 1594, 1504); mtime = now, crtime = now (A:1263-1264; mtime is the Lustre back pointer slot and is not used: X:418); i_links_count 1; not on the orphan list; `dquot_free_inode` and `S_NOQUOTA` set in memory (quota is charged to the parent: value bytes + 1 inode, X:926-948 not read in detail).
- Data: `ext4_xattr_inode_write` (X:1391-1471): blocks mapped with `ext4_map_blocks(CREATE)` (immediate allocation, not delayed), each block written whole and **zero padded**, `i_size = i_disksize = value_len`. Works on `^extent` volumes (block-mapped EA inode, XATTR-026).
- Entry referencing it: `e_value_inum` = inode number, `e_value_offs` 0, `e_value_size` = value length, `e_hash` = hash_entry(name, words = [crc32c]) (X:1804, 1826-1838). The same value on another inode: lookup by hash in the EA inode cache, compare bytes, `ref_count` +1 (X:1595-1601).
- Release: `ext4_xattr_inode_update_ref` (X:1033-1084): ref -1; **on reaching 0: `clear_nlink`, `ext4_orphan_add` (the EA inode is on the orphan list, in the superblock chain or the orphan file) in the same transaction**; the inode is freed later by the deferred iput worker (X:2981-3028, one tick delay). Increment from 0 re-sets nlink 1 and removes it from the list (X:1058-1065).
- Reader checks that bound what is written: `i_nlink == 1` and ref != 0 (X:469-476); EA inode must have `EA_INODE_FL` and **no xattrs of its own** (I:5250-5259); `parent == ea` refused (X:431-435); a Hurd volume refuses the feature (S:4764-4768).
- 64 KiB value (XATTR-025): `EXT4_XATTR_SIZE_MAX` is 2^24; the setxattr(2) path limit 65536 is VFS: documented.

### 9.7 Other xattr facts

- `security.*` set by an LSM at inode creation (`ext4_init_security` -> `ext4_initxattrs`, `linux:fs/ext4/xattr_security.c:25-62`, each with `XATTR_CREATE`); kernel config / LSM dependent: `unobserved`.
- Encryption context: name index 9 name `"c"` (`EXT4_XATTR_NAME_ENCRYPTION_CONTEXT`, XH:139); created first in `ext4_new_inode` so it lands in the inode body (A:1320-1329).
- `ext4_xattr_inode_alloc_quota`, credits calculations: bookkeeping, not on-disk.
- EXT4-ALLOC-001/1089 (no journal): writeback order of bitmap, inode table block and xattr block is the buffer cache's: `unobserved`. XATTR-3301 / 1079: window between the transaction that drops the EA inode ref to 0 and the deferred iput: `unobserved` (timing).
- Xattr block above block 2^32 (XATTR-970/7061): goal is the first block of the inode's group (X:2129); `i_file_acl_high` (16 bits) carries bits 32..47 (I:4831); allowed only when the inode's group is that high: not followed (allocator choice: `unobserved`).

---

## 10. POSIX ACLs

Records: EXT4-VAL-ACL-001/004/005/006/010/011.

- **Mount gating**: `acl` default on when built with `CONFIG_EXT4_FS_POSIX_ACL` (S:4428-4430), `noacl` clears; sets `SB_POSIXACL` (S:5442).
- On disk: xattr **name index 2 (access) or 3 (default), name empty (length 0)**: entry `LEN(0) = 16` bytes; value (ACLH:10-37, ACL:90-137): u32 `a_version = 1` then entries in the order the kernel list has them (`USER_OBJ`, named `USER`s, `GROUP_OBJ`, named `GROUP`s, `MASK`, `OTHER`); the four tags `USER_OBJ, GROUP_OBJ, MASK, OTHER` take 4 bytes (u16 tag, u16 perm), `USER`/`GROUP` 8 bytes (+ u32 id). Size = `4 + 4*min(n,4) + 8*max(n-4, 0)`. Tags: USER_OBJ 1, USER 2, GROUP_OBJ 4, GROUP 8, MASK 0x10, OTHER 0x20 (documented from posix_acl.h; not read here). Perm bits 4/2/1.
- `setfacl -m u:1000:r f`: USER_OBJ, USER 1000, GROUP_OBJ, MASK, OTHER = 5 entries, 28 bytes. The mask replaces the group permission bits in `i_mode` (`posix_acl_update_mode`, ACL:251-257; VFS part: documented). **An ACL equal to the mode bits is dropped and only the mode changes** (the `acl` becomes NULL; no xattr is written).
- **Default ACL on a non-directory** -> `EACCES` (ACL:204-205). Directories: `setfacl -d` stores index 3; `ext4_init_acl` copies the parent's default ACL to a new inode (default ACL for subdirectories, access ACL for all) with `XATTR_CREATE` before the first inode write (ACL:278-304).
- Placement by the section 9.1 algorithm: in-inode when it fits (256/32: access ACL with up to 6 named entries: value 68, `16 + 68 = 84 <= 88`; 7 named entries -> 76, `92 > 88` -> block; ACL-010), else block; EA inode only above `MIN_LARGE_EA_SIZE`: ACL value `4 + 16 + 8n > 4040` -> n >= 503 at 4096, `> 968` -> n >= 119 at 1024, with `ea_inode` (EXT4-VAL-ACL-005). The maximum entry count the VFS accepts is not followed: `unobserved`.
- In-inode ACL entries have `e_hash` 0; in a block, computed.

---

## 11. Inline data (`inline_data`, files; directories only their shared part)

Records: INLINE-001..016, 6010, 8220.

**Needs:** feature `inline_data`; inode size above 128 with an extra part (`ext4_get_max_inline_size` returns 0 when `i_extra_isize == 0`, IL:115-116). Mke2fs requires 256+ for the feature (mke2fs trace).

**Path:** `ext4_da_write_begin` (I:3148-3157; `ext4_write_begin` I:1305-1314 under `nodelalloc`, `data=journal`, low space) -> `ext4_generic_write_inline_data` (IL:695-774) -> `ext4_prepare_inline_data(pos + len)` (IL:406-433) -> `ext4_create_inline_data` (IL:266-333) or `ext4_update_inline_data` (IL:335-404); end: `ext4_write_inline_data_end` (IL:793-885) writes the bytes and `ext4_update_inode_size`.

| rule | value | pointer |
|---|---|---|
| state | `STATE_MAY_INLINE_DATA` set at creation (A:1310-1314) and by `ext4_iget` only when the inode already has `system.data` (I:5214-5217): **an empty file made on an inline volume reads back without it**; a direct-I/O write clears it (F:625) | traced |
| capacity | `60 + max system.data value`; `max value = SIZE(min_offs - LEN(4) - 3 - 4)` with `min_offs = s_inode_size - 128 - extra - 4`, minus the space other in-inode xattrs hold: 256/32 empty body -> 68, so **128 bytes**; 512 -> 384; 1024 -> 896; 8192 -> 8064 | IL:35-136; table in 9.2 |
| refuse | `pos + len > max` -> `ext4_convert_inline_data_to_extent` (or the delalloc variant): data moves to a normal block; `STATE_MAY_INLINE_DATA` cleared, never inline again for that inode in this mount | IL:787, 571-685, 896-943 |
| first write size 0..60 | `system.data` entry created with **empty value** (`""`, `e_value_size 0`, `e_value_offs 0`), data in `i_block[0..len-1]`, rest zero; `EXTENTS_FL` cleared, `INLINE_DATA_FL` (0x10000000) set; `i_inline_size = 60` | IL:289-325 |
| first write size > 60 | entry value = `len - 60` zero bytes (`EXT4_ZERO_XATTR_VALUE`), placed at the end of the body, the first 60 bytes in `i_block`; grows by `update_inline_data` which rewrites the value to the new `len - 60` (exact size, padded to 4 on disk) | IL:289-293, 335-404 |
| `system.data` entry | index 7, name `data`, `LEN(4) = 20`, `e_hash` 0 (in-inode) | IL:18, 273-276 |
| size fields | `i_size = i_disksize = pos + copied` (grows only) | E:3605-3617 |
| truncate to size s | `ext4_inline_data_truncate`: `s` below `i_inline_size` -> zero the freed part of `i_block` (when s < 60), rewrite the xattr value to `max(s - 60, 0)`, `i_inline_size = max(s, 60)`; the entry and `INLINE_DATA_FL` stay, so **an inline file truncated to 0 is still inline, with a zero-length `system.data` and zeroed `i_block`** | IL:1862-1972 |
| other xattr in the body | any in-inode xattr reduces the room; a set that no longer fits for `system.data` growth triggers conversion; an xattr that fits is stored in the body next to `system.data` (INLINE-008) and one that does not goes to the block (INLINE-009) | IL:44-99; section 9.1 |
| conversion to extents | `ext4_destroy_inline_data_nolock`: remove `system.data`, zero `i_block[0..59]`, set EXTENTS_FL and an empty extent tree (`ext4_ext_tree_init`), clear INLINE_DATA_FL; data then written to a block | IL:435-500 |
| `i_size` > capacity | `ext4_setattr` converts first when `ia_size > i_inline_size` (I:6105-6110) | traced |
| directory | `ext4_try_create_inline_dir` (IL:1577-1608): `prepare_inline_data(60)` (so a body `system.data` with empty value), `i_block[0..3]` = parent inode number, `i_block[4..]` one empty entry of rec_len 56, `i_size 60`, links 2 | traced |
| `casefold` | flag set only on an empty directory (`ext4_ioctl_setflags`); inline directories under casefold: directory area | |

INLINE-8220 (8192-byte inode, 8192 blocks): max inline `60 + 8004 = 8064`; `ext4_get_max_inline_size` has no PAGE_SIZE term (IL:110-136); but `ext4_read_inline_folio` fails with `EFSCORRUPTED` when the inline length exceeds PAGE_SIZE (IL:525-531). Whether a write past the first folio of an inline file reaches the disk intact on a 4 KiB-page kernel was not followed (`unobserved`); the record's own premise (page size at least 8192, or a kernel with large folios) avoids it.
Fast-commit and dirty-journal states of inline data: not followed.

---

## 12. Deleting an inode (`ext4_evict_inode`, unlink of the last link)

Records: TIME-015, INODE-1069, OWNER-008, XATTR-1079/3301.

Order (I:169-334): `i_size = 0`, `STATE_NO_EXPAND` set, inode dirtied; `ext4_truncate` when `i_blocks != 0` (frees data and tree blocks); `ext4_xattr_delete_inode` (EA inode refs dropped, xattr block released with `i_file_acl = 0`, X:2878-2975); `ext4_orphan_del`; **`i_dtime = now`** (I:306); inode dirtied (writes `i_dtime`, `i_links_count 0`, zero high uid/gid words, section 4); `ext4_free_inode`: inode bit cleared, `bg_free_inodes_count` +1, `bg_used_dirs_count` -1 for a directory, checksums; **`bg_itable_unused` and the rest of the inode table slot are not changed** (A:237-364). A fast symlink's `i_data` is zeroed first (I:265-266). The mode, flags, times, ownership low words stay in the slot.
A file still open stays on the orphan list; it is removed only at the last close (not at unlink): `i_dtime` is set only then (INODE-8220). On a no-journal volume `ext4_orphan_add` returns without doing anything (`orphan.c:110`, per the record; file not read here: documented).

---

## 13. Mount and format options of this unit (coverage of the options file)

| option (count) | effect on what the driver writes | section |
|---|---|---|
| `mkfs.ext4 -I 256` (40) | profile default; extra part present; 32 default extra | 0.3, 2 |
| `mount user_xattr` (25), `nouser_xattr` (1) | default on; `nouser_xattr` -> `EOPNOTSUPP` for `user.` and `gnu.` only | 9.1 |
| `-O ^extent` (17) / `-O extent` (13) | block-mapped vs extent-mapped regular files, directories, slow symlinks | 1, 7 |
| `-O inline_data` (16) | `MAY_INLINE_DATA`; needs inode > 128 | 11 |
| `-O ea_inode` (12), `-O ea_inode` bare (2) | xattr values above the block limit in EA inodes; changes fast-symlink test; seed for crc32c hash | 9.6, 1 |
| `mount acl` (6) | default on with POSIX ACL config | 10 |
| `-O huge_file` (6), `^huge_file` (3), `tune2fs -O huge_file` (1) | i_blocks beyond 2^32 sectors; `s_maxbytes` | 6 |
| `-o debug_want_extra_isize=<n>` (6), `=28` (1) | section 2 | 2 |
| `-I 128` (5), `-I 8192` (1) | no extra part; capacity tables | 0.1, 9.2 |
| `-O ext_attr` (5) | feature set by the first xattr if missing | 9.1 step 6 |
| `-O project` (4) | `i_projid` written when extra >= 32; inherited | 4 |
| `-O metadata_csum` (4) | xattr block checksum, inode checksum, seed | 0.3, 9.3 |
| `-O 64bit` (3) | `i_file_acl_high` honoured on read; block numbers above 2^32 | 9.7 |
| `-O bigalloc` (3) | xattr block = one cluster in i_blocks | 6 |
| `-O has_journal` (2), `^has_journal` (1) | recently-deleted inode skipped without a journal; orphan add no-op | 1, 12 |
| `-O ^large_file` (1) | set on first file > 2 GiB - 1 | 6 |
| `-O casefold` (1) | flag only on empty directories | 5 |
| `-b 8192`, `-b 65536` | block-size dependent capacities; large-folio mount | 9.5, 11 |
| `FS_IOC_SETFLAGS`, `chattr +s +u +S +d +A +t +D +T +x` (1 each) | section 5 | 5 |
| `-O orphan_file` (1) | EA inode orphan at ref 0 goes in the orphan file: orphan area | 9.6 |

---

## 14. Records traced to sections (cross-reference)

| records | sections |
|---|---|
| EXT4-VAL-ACL-001/004/005/006/010/011 | 10, 9.1, 9.2, 9.6 |
| BLOCKMAP-001..007/927/937, EXT4-VAL-INODE-001/002, EXT4-VAL-BLOCKMAP-010..007 | 7, 6 |
| EXT4-VAL-INODE-002/004/010/694, EXT4-VAL-EXTENT-018..011/031/050 | 6 here; tree/bigalloc in the extents trace |
| FILESIZE-005..009, EXT4-VAL-INODE-017..012 | 6 |
| HURD-002/004/008/950/951/7060 | 2 (Hurd), 4, 9.1 (gnu.), 5 |
| INLINE-001..016/6010/8220 | 11 (directories 011-013/015/016: directory area) |
| EXT4-VAL-INODE-013/002/003/851..856/018/019, EXT4-VAL-TIME-001/014 | 0.1, 2, 3 |
| INODE-015/017/020/025/029/042/1083 | 4, 5 |
| INODE-1023, SPECIALFILE-* | 1, 8 |
| INODE-1069, TIME-015, OWNER-008, INODE-8220 | 12 |
| OWNER-001/002/003 | 4 |
| EXT4-VAL-TIME-002..013/017/018/019 | 3 |
| XATTR-001..038, 1002/1004/1088/1089/4001/970/7061/990 | 9 |
| EXT4-CHK-XATTR-040..026/950/951/1079/3301/4204 | 9.6 |

---

## 15. Base layouts (bases whose last writer is the ext4 driver)

All start from a mke2fs image: fixed structures (boot area, superblock with backups, group descriptors, reserved GDT, bitmaps, inode tables, journal, root and lost+found, orphan file, resize inode) are in `mke2fs.md` 12.1-12.3 (geometries **G1** = `-t ext4` 64 MiB, 1024-byte blocks, 65536 blocks, 8 groups, itable group 0 at block 275, 2048 inodes per group; **G2** = `-t ext4 -b 4096` 64 MiB, 1 group, itable at block 41). Image sizes are not named by these bases: G1/G2 are the builder's choice; the smallest size mke2fs allows is not determined here. The kernel changes superblock fields (`s_free_*`, `s_mtime`, `s_wtime`, `s_mnt_count`, `s_kbytes_written`, `s_state` at mount/unmount), descriptors (free counts, flags, `bg_itable_unused`, checksums), bitmaps and the objects it creates; the file length never changes. `unobserved` for allocator choices below.

**Inode location:** `byte = itable_block(group) * bs + ((ino - 1) % ipg) * isize`. G2: itable block 41, isize 256: inode 13 at 41*4096 + 12*256 = 171008. G1: group 0 itable 275: inode 13 at 275*1024 + 3072 = 284672. First file on a fresh `-t ext4` image is inode 13 (12 is the orphan file); with `^orphan_file` it is 12. With `-I 128` the table is half the size (G1: 256 blocks per group; G2: 512 blocks) and every following structure moves: use `ceil(ipg * isize / bs)` per group in the mke2fs formulas.

### 15.1 A regular file made by the driver (all bases; extent-mapped, 256-byte inode, 32 extra) (traced)

| offset | size | value |
|---|---|---|
| 0 | 2 | mode 0x8000 | permission bits from the creator (umask): `unobserved` |
| 2 / 24 | 2 / 2 | uid / gid low 16 |
| 4 / 108 | 4 / 4 | i_size lo / hi (= i_disksize after writeback) |
| 8 / 12 / 16 | 4 each | atime / ctime / mtime (current time) |
| 20 | 4 | 0 |
| 26 | 2 | 1 |
| 28 | 4 | `i_blocks_lo` = (data + tree + xattr blocks) * (bs / 512) |
| 32 | 4 | 0x80000 (+ inherited bits) |
| 36 | 4 | i_version lo (usually 1) |
| 40 | 60 | extent root header and entries (extents trace 0.1) |
| 100 | 4 | `i_generation` random |
| 104 / 118 | 4 / 2 | `i_file_acl` lo / hi (0 without an xattr block) |
| 112 | 4 | 0 |
| 116 / 120 / 122 | 2 each | blocks_high / uid_high / gid_high |
| 124 / 130 | 2 / 2 | checksum lo / hi (`metadata_csum`, creator Linux) |
| 126 | 2 | 0 |
| 128 | 2 | 32 |
| 132 / 136 / 140 | 4 each | ctime / mtime / atime extra = `epoch | nsec << 2` |
| 144 / 148 | 4 / 4 | crtime / crtime_extra (creation time) |
| 152 | 4 | i_version hi |
| 156 | 4 | i_projid (0 without `project`) |
| 160 | 4 | xattr magic only if an in-inode xattr exists |
| 164..255 | 92 | in-inode entries and values (9.2); zero otherwise |

Variations: **block-mapped** (`^extent`): flags 0, i_block 12 direct + IND/DIND/TIND (7); **inline**: flags 0x10000000, `i_block` data, `system.data` at 164 (11); **device**: i_block per section 8; **fast symlink**: target in i_block, flags 0; **128-byte inode**: bytes 128.. do not exist, `s_time_max` S32_MAX; **Hurd (`-o hurd`, 128 or 256)**: no `i_extra_isize`, version, `i_file_acl_high` writes, no checksum (section 2).
Checksum: `crc32c(i_csum_seed, inode bytes with 124..125 and (if the extra part covers it) 130..131 zero)`, lo at 124, hi at 130 (I:60-126; extents trace 0.3).

### 15.2 Groups of bases

| group (writer, options, size) | bases | layout the driver leaves (beyond 15.1) |
|---|---|---|
| **G-A: default ext4, no extra option** (no mount option; G1 or G2) | ALLOC-001/011/018/022, EXT4-VAL-INODE-004/007 (ext4 profile), INODE-002, INODE-029, LINK-001/004, NAME-001/006/007/010/011, SB-072, EXT4-VAL-SPECIAL-001, EXT4-VAL-SYMLINK-001, TIME-015, ORPHAN-933 | new files / directories as 15.1: inode numbers 13, 14, ... (free bit order; deleted numbers are reused; no-journal: not within 60 s of a delete); data blocks first-fit after the last block mke2fs used in group 0 (the goal group is the second group of the flexgroup, which does not exist in G2 and is clamped to the first block, MB:5904-5906): `unobserved` exact numbers. Directories: block bitmap and used_dirs updates. Symlink 10 bytes: i_block holds `target\0`, size 10, no data block. `EXT4-VAL-INODE-004`: a 2^31-byte file sets `large_file` only on volumes lacking it (not in the ext4 profile). `EXT4-VAL-INODE-005`: extent file `truncate` to 4 GiB: `i_size` 4294967296 (lo 0, hi 1), no blocks, empty extent root, `i_blocks 0`. |
| **G-B: `-I 128`** (EXT4-VAL-INODE-013, XATTR-002 base, EXT4-VAL-TIME-001/019, EXT4-VAL-CSUM-007) | | 128-byte slots: no extra part, 32-bit seconds, `s_time_gran` 1 s; xattrs all in a block (9.3) |
| **G-C: `-I 256`** (INODE-002, XATTR-001/004, EXT4-VAL-TIME-002..) | | 15.1 |
| **G-D: `-O ^extent` and `-O ^extent -O huge_file`** (BLOCKMAP-001/002, EXT4-VAL-INODE-001, EXT4-VAL-SYMLINK-004) | | 7; `EXT4-VAL-SYMLINK-004`: a 100-byte symlink has `i_block[0]` = a data block holding target + NUL, i_size 100, i_blocks bs/512 |
| **G-E: `inline_data` -I 256** (INLINE-001/003/005/010/011, others) | | 11; INLINE-001: 20 bytes -> `i_block[0..19]` data, rest 0, flags 0x10000000, `system.data` entry at 164 (index 7, name `data`, 20 bytes, value empty), magic at 160, i_size 20, i_blocks 0 |
| **G-F: `user_xattr` bases** (XATTR-003/005/011/012/014/016/028, 001/004 with -I 256) | | one in-inode or block xattr set per 9.1-9.5; block: header 32 bytes, entries sorted, values from the end; `i_file_acl` set, `i_blocks += bs/512`; first block allocation `unobserved` number; with `metadata_csum` the block checksum (9.3) |
| **G-G: `ea_inode` bases** (EXT4-CHK-XATTR-040/019/020/021, with -I 256) | | EA inode(s) next to the parent: inode number = first free bit at/after `parent + 1` in the parent's group (goal), mode 0x8180, flags 0x280000 (EA_INODE + EXTENTS) or 0x200000 (`^extent`), links 1, ctime sec 0, atime sec = crc32c(seed, value), i_version 1, i_size = value length, data blocks zero padded, parent entry `e_value_inum` (9.6). XATTR-021: two files, same value: one EA inode with ref count 2 (version low word 2), both entries point to it (cache state: both written in one mount) |
| **G-H: `acl` base** (EXT4-VAL-ACL-001) | | access ACL (index 2, empty name) 28-byte value in the body (256/32), `i_mode` group bits = mask; `ctime` updated |
| G-I: bases whose structure is another unit's (journal, fast commit, jbd2, quota, htree/DIR/NAME dir blocks, fscrypt, verity, orphan lists, mmp, online resize, uninit_bg/flex_bg group tables, casefold) | CRYPT-*, FC-*, JOURNAL-*, QUOTA-*, VERITY-*, HTREE-*, DIR-*, CASEFOLD-*, CSUM-*(non-inode), ORPHAN-0xx, MMP-014, BG-*, ALLOC-006/007/012/014/020, EXTENTS-* (extents trace), EXT4-VAL-GROUP-022 | **not traced in this unit.** Only the inode-side part is covered by 15.1; the driver's journal, quota, orphan, verity, htree, crypt and resize writes belong to their own traces. |

(The count of bases in `bases.jsonl` with writer `ext4 driver` is 141 lines; the table lists them by group; G-I contains about half.)

**Concrete numbers for XATTR bases (4096-byte blocks, 256-byte inodes, a 100-byte value that does not fit the body because another 20+ byte attribute is present, or any 128-byte inode):** in-body capacity 92 bytes after the magic at 160 (9.2); block: 32-byte header; one `user.k` of 100 bytes: entry at 32..51 (`LEN(1) = 20`), terminator 52..55, `SIZE(100) = 100` so `e_value_offs = 4096 - 100 = 3996`, value at block bytes 3996..4095; `e_hash` = name hash of "k" followed by the 25 value words; `h_hash` = that same hash (one entry: `(0 << 16) ^ (0 >> 16) ^ e_hash`); `h_refcount` 1; at 1024-byte blocks `e_value_offs = 924`.

---

## 16. Traps (guards and defaults a build from what an option is for would miss)

1. **`user_xattr` and `acl` are mount defaults of the kernel regardless of the superblock** (S:4426-4430); `nouser_xattr` blocks `gnu.` as well; trusted and security are never gated.
2. **A 128-byte inode has no in-inode xattr space**: every xattr is a block (and `s_time_max` is 2038). "Two small attributes" overflow nothing on 256-byte inodes (92 bytes of room, 68 for one value).
3. **In-inode `e_value_offs` counts from the first entry, a block's from the block start**; in-inode entries are unsorted and hash 0, block entries sorted by (index, length, bytes) with hashes; mixing the two layouts when hand-building is the usual error.
4. **Setting the same value again is a no-op** (no ctime change, no block change); replacing with a value of the same padded size is done in place, otherwise the value is removed and re-added at the end (X:1656, 1740-1760).
5. **Block sharing is mount-local**: identical blocks are shared only through the in-memory cache, never found after a remount; `nombcache` disables it; 1024 references at most; a block with h_hash 0 is never shared (an entry hash of 0 = in-inode or unlucky hash).
6. **`ea_inode` changes block packing**: values from `bs - reserve + 1` up to `bs - 56` go to EA inodes by the retry path although they would fit the block; the fast-symlink test becomes size-based; the volume seed `s_csum_seed` is derived even without `metadata_csum`.
7. **EA inode ref count lives in `i_ctime` (high word) and `i_version` (low word); the content hash in `i_atime`**; these fields are not times. A hand-edited EA inode needs links 1 and ref >= 1 or `ext4_iget` refuses (X:469-476).
8. **Hurd volumes do not get `i_extra_isize` on disk from the driver**; an in-inode xattr set there is invisible on reread (section 2).
9. **`debug_want_extra_isize` accepts non-multiples of 4**, which `ext4_iget` then refuses; values below 32 drop fields from every new inode (section 0.1 table), and a value of 24 or 28 puts the xattr magic where `i_version_hi` / `i_projid` would sit. Growth later moves the magic and entries.
10. **Timestamps: the encoding uses the inode's own extra size, the clamp uses the superblock inode size.** On a 128-byte inode times past 2038 are clamped, not wrapped; with extra < 8..16 the nanoseconds and epoch bits of that field are not stored; the old (<= v3.16) epoch rule is different (2070 -> epoch 0).
11. **Deleted inodes have their uid/gid high words zeroed** and keep their blocks' pointers only where truncate left them (extents trace 5.3); `bg_itable_unused` is not raised again.
12. **`ext4_ioctl` flag set is all-or-nothing by type**: a request containing any bit the type cannot hold fails with `EOPNOTSUPP` (D/T on a file, anything but d/A on a symlink or device), while unknown/readonly bits (COMPRBLK, ENCRYPT, INDEX, VERITY, INLINE_DATA) are silently dropped.
13. **`large_file` is switched on by the driver** at the first inode whose size exceeds 2^31 - 1 (superblock write, synchronous); a `^large_file` build needs one file of 2147483648 bytes to flip it.
14. **Inline data**: an empty file made on an inline volume is not inline until written; `truncate(0)` of an inline file keeps it inline; capacity is exactly `60 + SIZE(avail - 20 - 3 - 4)` (128 at 256/32) and shrinks with any other in-inode xattr; a direct-I/O write kills the inline state; after a remount an empty file is no longer inline-capable.
15. **No-journal volumes avoid reusing an inode deleted in the last 60 s (300 s more when the table block is dirty)**: a delete-then-create test gets a different inode number, and `ext4_orphan_add` does nothing, so `i_dtime` is set only at the last release.
16. **Block-mapped limits depend on `huge_file`** (the no-`huge_file` bitmap maximum at 4096 is 2196873666560, below the tree maximum); extent files are limited by `s_maxbytes` (2^32 - 1 blocks, minus the 2^32-sector cap without `huge_file`).
17. **`i_blocks` above 2^48 sectors switches units** (HUGE_FILE_FL, counts of fs blocks); below that the flag is cleared, so a file shrinking back loses it.
18. **Creation time can be missing**: crtime needs `i_extra_isize >= 20`.
19. **Allocator placement, inode numbers of directories, i_generation, all current-time stamps are not deterministic**; anything depending on them needs a probe after the build.
20. Blocks larger than the page size mount only on kernels with large-folio support (v7.3 code, `CONFIG_TRANSPARENT_HUGEPAGE` dependence `unobserved`); `encrypt` refuses them.

---

## 17. Not traced here (named, so no one assumes it was)

- Orlov / flex group inode and block placement (`find_group_orlov`, `find_group_other`): inode group choice for directories: `unobserved`.
- mballoc goal normalization, preallocation, `ext4_ind_truncate`/`remove_space` stale pointer bytes, direct I/O, mmap writes, delalloc `i_disksize` update timing: `unobserved`.
- LSM-created `security.*` xattrs, fscrypt policy xattr, quota charge for EA inodes (quota trace), journal/orphan list contents.
- `posix_acl_update_mode`, `posix_acl_create`, `inode_init_owner`, `timestamp_truncate` internals: documented (VFS).
- Older kernel trees: v3.16 and v5.2 read only through `git grep` of named lines; v2.6.39, v3.6, v3.9, v4.3, v4.13 and the tag at which the epoch rule, the hash signedness and `want_extra_isize` 28 -> 32 changed are not in the sources.
