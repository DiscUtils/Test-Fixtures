# Trace: ext4 driver, directories (entry insert and delete, htree, inline directories, casefold, encrypted names, symlinks, link counts, rename)

Writer: `ext4 driver` (reference-writer, reference-reader). Sources: `linux` v7.3 (current); older forms from `linux` v2.6.28 and v3.1
(trees present) and from commits read with `git show` / `git log` on the v7.3 tree (v3.16 and v5.2 directories are empty; tags
v5.13, v4.13 and others are only reachable through git, so older-tag file text was not read: the commits' diffs were). Profile:
`e2fsprogs:misc/mke2fs.conf.in` v1.47.4 (see `mke2fs.md` section 1; not repeated).

Pointer abbreviations (all `linux:fs/ext4/...` unless noted): `N` = namei.c, `E` = ext4.h, `IL` = inline.c, `H` = hash.c, `D` = dir.c,
`IA` = ialloc.c, `IN` = inode.c, `IO` = ioctl.c, `S` = super.c, `C` = crypto.c, `X` = xattr.c, `XH` = xattr.h, `SY` = symlink.c, `IJ` =
ext4_jbd2.c, `B` = balloc.c, `IND` = indirect.c, `EX` = extents.c; `FP` = `linux:fs/crypto/policy.c`, `FN` = `fs/crypto/fname.c`, `FH` =
`fs/crypto/hooks.c`, `FK` = `fs/crypto/keysetup.c`; `U8` = `linux:fs/unicode/utf8-core.c`, `U8N` = `fs/unicode/utf8-norm.c`; `LF` =
`linux:fs/libfs.c`; `e2:` = `e2fsprogs:` v1.47.4.

Marks: `traced` = followed in the code; `documented` = a comment, commit message or header says so, the executed code not followed;
`unobserved` = the code does not settle it (runtime state, allocator choice, kernel config, a race, a path not followed; the reason is given).

The kernel is not run here. "Kernel builds" are syscalls on an image another writer made (mke2fs, `mke2fs.md`; resize2fs and tune2fs have their
own traces). Mount defaults of v7.3 are assumed except where an option is named. Block allocation (mballoc), the journal and orphan list
are not followed; `ext4-driver-extents.md` covers extent-tree creation and growth, which every directory block here relies on.

---

## 0. Constants and layouts used by every section

### 0.1 Directory entry and leaf block (traced)

| thing | value | pointer |
|---|---|---|
| `ext4_dir_entry_2` | inode @0 (4), rec_len @4 (2), name_len @6 (1), file_type @7 (1), name @8 (up to 255) | E:2528-2534 |
| `ext4_dir_entry` (no filetype) | name_len is 16 bits @6. The driver never writes the old struct: it writes `ext4_dir_entry_2` and `file_type` stays 0 when `filetype` is off | E:2504-2509; N:2088-2091 `ext4_insert_dentry`; E:3857-3862 `ext4_set_de_type` |
| entry size | `rec_len(n) = (n + 8 + 3) & ~3`, plus 8 when `ext4_hash_in_dirent(dir)` (dir is casefolded AND encrypted) | E:2601-2609 |
| entry size, worked | n = 1,2,4: 12; 5..8: 16; 9..12: 20; 16: 24; 149..152: 160; 255: 264. Hash-in-dirent dirs: 1..4: 20; 5..8: 24; 16: 32; 255: 272 | computed from E:2601-2609 |
| rec_len on disk | le16. Decode: 0 or 0xFFFF = block size, else `(len & 65532) \| ((len & 3) << 16)`. Encode: len < 65536 as is; len == blocksize >= 65536: 0xFFFF for a 65536 block (0 for a larger one, not mountable here). So a 64 KiB block without `metadata_csum` holds one empty entry with rec_len 0xFFFF; with `metadata_csum` it is 65524 plain | E:2611-2633 |
| file type byte | 0 unknown, 1 reg, 2 dir, 3 chr, 4 blk, 5 fifo, 6 sock, 7 symlink, written only when `filetype` is on; 0xDE = fake type of the checksum tail | E:2573-2584, 3857-3862 |
| checksum tail `ext4_dir_entry_tail` | 12 bytes at `bs - 12`: det_reserved_zero1 @0 (4) = 0, det_rec_len @4 (2) = 12, det_reserved_zero2 @6 = 0, det_reserved_ft @7 = 0xDE, det_checksum @8 (4). Present in every leaf block only when `metadata_csum` | E:2556-2567; N:301-310 `ext4_initialize_dirent_tail` |
| name-hash tail of a dirent | hash @`(8 + name_len + 3) & ~3` (4), minor_hash next (4); only when hash-in-dirent | E:2539-2545 |
| `dir_entry` checks on every add and delete | rec_len >= `rec_len(1)`, multiple of 4, >= `rec_len(name_len)`, entry inside the buffer, an entry may not end within `rec_len(1)` of the end unless it ends at the end, inode <= `s_inodes_count`, a `.` cannot be last; `.`, `..` and 0xDE entries are checked with `dir = NULL` (no hash space). A failure is `EFSCORRUPTED` | D:79-128; N:2051, 2674 |

Leaf capacity: `bs` bytes without `metadata_csum`, `bs - 12` with it (`csum_size`, N:2119-2124).

### 0.2 htree blocks (traced)

`dx_root` (block 0 of an indexed directory): `.` fake entry @0 (rec_len 12, name `.`), `..` fake entry @12 with rec_len `bs - 12` (**not** minus the
tail), `dx_root_info` @24: reserved_zero @24 (4) = 0, hash_version @28, info_length @29 = 8, indirect_levels @30, unused_flags @31
(a value with bit 0 set is refused by `dx_probe`); countlimit @32 (limit @32, count @34); entry 0's `block` @36; entry `i` @`32 + 8i` (hash @+0,
block @+4; entry 0's hash field is the countlimit); `dx_tail` (when `metadata_csum`) at `32 + 8*limit` = `bs - 8`: dt_reserved @0 (4),
dt_checksum @4. `dx_node` (an interior index block): fake entry @0 {inode 0, rec_len `bs`, name_len 0, file_type 0}, countlimit @8, entry `i`
@`8 + 8i`, dx_tail at `8 + 8*limit` (`bs - 8` when full). Pointers: N:221-292 (structs), N:2282-2297 (root init), N:2554-2556 (node init).

Limits (traced, N:577-596; the root formula always uses `rec_len(.., NULL)`, the node formula uses the directory, so a hash-in-dirent
directory has **one slot fewer per index node and the same root**):

- root limit `R = (bs - 12 - 12 - 8 - [8 if metadata_csum]) / 8`
- node limit `N = (bs - rec_len(0, dir) - [8 if metadata_csum]) / 8`, `rec_len(0, dir)` = 8, or 16 with hash-in-dirent.

| bs | csum | R | N (plain) | N (hash-in-dirent) | leaves at 1 level (R) | at 2 levels (R*N) | at 3 levels (R*N*N, `largedir`) |
|---|---|---|---|---|---|---|---|
| 1024 | no | 124 | 127 | 126 | 124 | 15748 | 1999996 |
| 1024 | yes | 123 | 126 | 125 | 123 | 15498 | 1952748 |
| 2048 | yes | 251 | 254 | 253 | 251 | 63754 | 16193516 |
| 4096 | no | 508 | 511 | 510 | 508 | 259588 | 132649468 |
| 4096 | yes | 507 | 510 | 509 | 507 | 258570 | 131870700 |
| 8192 | yes | 1019 | 1022 | 1021 | 1019 | 1041418 | 1064329196 |
| 16384 | yes | 2043 | 2046 | 2045 | 2043 | 4179978 | 8552234988 |
| 32768 | yes | 4091 | 4094 | 4093 | 4091 | 16748554 | 68568580076 |
| 65536 | yes | 8187 | 8190 | 8189 | 8187 | 67051530 | 549152030700 |

(Computed from the formulas; the 2048 row without csum is 252/255/254, the other no-csum rows are the csum rows plus 1 in R and N.) A
directory cannot address more than 2^32 - 1 logical blocks, so the largest 3-level counts are not reachable. `dx_get_block` masks the top 4 bits
(`& 0x0fffffff`, N:537-540) while `dx_set_block` writes all 32 bits (N:542-545): a leaf block number >= 2^28 is read back wrong; reaching
it needs a directory over 2^28 blocks (256 GiB at 1 KiB blocks, 1 TiB at 4 KiB; at 1 KiB the 3-level capacity is below 2^28 blocks, so only block sizes of 2 KiB and more can reach it) (`unobserved` in practice; the code is traced).

`dx_probe` (N:778-936) accepts root `hash_version` 0 (legacy), 1 (half_md4), 2 (tea) and 6 (siphash) only; the unsigned variants 3..5 are in-memory only
(refused when read from a root); siphash is required exactly when the directory is hash-in-dirent (N:796-816); `indirect_levels >=
ext4_dir_htree_level(sb)` (2, or 3 with `largedir`) is refused; the root limit must equal `R`, each node limit must equal `N`; count must be 1..limit; a block cycle is refused.

### 0.3 Checksums (traced)

- Leaf: `crc32c(i_csum_seed, block[0 .. bs-12))` into det_checksum (N:347-354, 386-402). Skipped silently (a warning) when the tail is not found
  at `bs - 12` with the exact shape above (`get_dirent_tail`, N:313-345).
- Index block: `crc32c(crc32c(crc32c(i_csum_seed, block[0 .. count_offset + 8*count)), dx_tail[0..4)), 4 zero bytes)` into dt_checksum;
  `count_offset` is 32 (root) or 8 (node); the sum covers `count` entries, not `limit`, and the stale `dt_reserved` (N:441-456, 488-512). Node versus root is decided by
  the first entry's rec_len (`bs` = node, 12 followed by `bs - 12` = root; N:412-439).
- `i_csum_seed`: `crc32c(crc32c(s_csum_seed, le32 ino), le32 i_generation)`, computed at inode creation (IA:1296-1304); the seed itself is in `ext4-driver-extents.md` 0.3.
- Only when `metadata_csum` is on (N:370, 391, 465, 494); no other directory structure has a checksum.

### 0.4 Features and mount state each path reads (traced unless marked)

| feature or option | what it changes | pointer |
|---|---|---|
| `dir_index` (compat 0x20) | `is_dx(dir)` needs it and `EXT4_INODE_INDEX`; the conversion of a one-block directory needs it; `ext4_update_dx_flag` clears `EXT4_INODE_INDEX` on any later directory change when the feature is off (a WARN when `metadata_csum`) | E:2640-2641, 3017-3025; N:2430-2431 |
| `filetype` (incompat 0x2) | `file_type` byte written by `ext4_set_de_type`, also by `ext4_setent` on rename | E:3857-3862; N:3654-3655 |
| `metadata_csum` | 12-byte tail in every leaf, 8-byte dx_tail in every index block, one slot less in each index block | 0.1-0.3 |
| `inline_data` (incompat 0x8000) | `EXT4_STATE_MAY_INLINE_DATA` on new inodes (not encrypted, not DAX/EA-inode unless a directory); needs `i_extra_isize != 0` | IA:1310-1314; IL:115, 154 |
| `casefold` (incompat 0x20000) | `EXT4_CASEFOLD_FL` can be set on an empty directory (IO:622-637); `s_encoding` loaded at mount only (S:4655-4694, 5434); refused without `CONFIG_UNICODE` | S:3658-3663 |
| `encrypt` (incompat 0x10000) | `FS_IOC_SET_ENCRYPTION_POLICY` (IO:1816-1819); the feature is not set by the ioctl; a block size above the page size is refused with it | S:5134-5150 |
| `largedir` (incompat 0x4000) | third htree level; `i_size_high` honoured for directories on read | E:2755-2759, 3532-3538 |
| `dir_nlink` (ro_compat 0x20) | allows `i_nlink` of an indexed directory to exceed 65000 (stored as 1). The driver (v4.13 and later) never sets this feature itself | E:2642-2643; N:2761-2767 |
| mount `max_dir_size_kb=N` | `ext4_append` returns `ENOSPC` once `i_size >> 10 >= N` | N:61-64 |
| mount `dirsync` / `chattr +D` | `ext4_handle_sync`; no layout effect | N:2794, 3050 |
| journal present | `find_inode_bit` skips the recently-deleted check only when `s_journal != NULL` | IA:727-746 |
| volume `s_flags` hash signedness | `s_hash_unsigned = 3` when `EXT2_FLAGS_UNSIGNED_HASH`; if neither flag is set the kernel sets one by the host `char` signedness, **writing the superblock** on a read-write mount (not on read-only) | S:5283-5299; E:1249-1250 |
| `s_def_hash_version` | copied at mount into `sbi->s_def_hash_version`; > 6 or == 6 (siphash) refused at mount | S:5268-5278 |

### 0.5 A new directory, file or symlink inode (`__ext4_new_inode`, traced)

| step | value | pointer |
|---|---|---|
| group choice, directory | `find_group_orlov`. A directory whose parent is the root (or has `TOPDIR`) is spread: start group = `half_md4(name, s_hash_seed).hash % ngroups` where `ngroups` counts **flex groups** when flex_size > 1 (`ceil(groups / flex_size)`, 16 by default), then the first flex group with free inodes, directories not above the maximum, free inodes and clusters not below average; inside the flex group the first group with a free inode. Any image of 16 groups or fewer with `flex_bg` (the ext4 default) is one flex group: group 0 | IA:424-570 |
| group choice, other | `find_group_other`: with `flex_bg` the first group with free inodes in the parent's flex group, else linear / quadratic search | IA:572-666 |
| inode number | `find_inode_bit`: first zero bit of the group's inode bitmap from 0; with `s_journal == NULL` an inode whose `i_dtime` is within the last 60 s (360 s if its table block is dirty) is skipped; bits 0..9 (inodes 1..10) are set by mke2fs, so the first inode is `s_first_ino` (11) or later | IA:677-746, 1077-1124 |
| group descriptor | `bg_free_inodes_count - 1`, `bg_used_dirs_count + 1` for a directory, `BG_INODE_UNINIT` cleared, `bg_itable_unused = ipg - ino` when `ino` is beyond the old used range, `BG_BLOCK_UNINIT` cleared (block bitmap initialised), `bg_checksum` and the inode-bitmap checksum recomputed (when `gdt_csum` or `metadata_csum`); the superblock free counts are percpu counters written back later (`unobserved`) | IA:1133-1248 |
| `i_flags` | `mask_flags(mode, parent.i_flags & FL_INHERITED)` | IA:1270-1273; E:545-550, 567-575 |
| inherited from the parent | for a **directory**: SECRM, UNRM, COMPR, SYNC, NODUMP, NOATIME, NOCOMPR, JOURNAL_DATA, NOTAIL, DIRSYNC, PROJINHERIT, **CASEFOLD**, DAX. For a regular file CASEFOLD, DIRSYNC, TOPDIR and PROJINHERIT are masked out. For every other type only NODUMP and NOATIME survive. `EXT4_INDEX_FL`, `EXTENTS_FL` and `INLINE_DATA_FL` are never inherited | E:545-575 |
| `ENCRYPT_FL` | set when the parent is encrypted (or a dummy policy is mounted) and the new inode is a regular file, directory or symlink; device nodes, fifos and sockets in an encrypted directory are not encrypted | FK:733-766; FP:726-738 |
| generation, times | `i_generation` random; `i_crtime` = `i_mtime` = now; `i_extra_isize = s_want_extra_isize`; `i_dtime` 0; `i_file_acl` 0 | IA:1262-1308 |
| extent flag | with the `extent` feature: directories, regular files and symlinks get `EXTENTS_FL` and an empty tree in `i_block` (see `ext4-driver-extents.md` section 1); a fast symlink clears it again (section 10) | IA:1341-1347 |
| inline-data eligibility | `MAY_INLINE_DATA` when feature on and not encrypted and (not DAX / EA inode, or a directory) | IA:1310-1314 |
| xattrs written at creation | the fscrypt context (index 9, name `c`) first; a default ACL copy from the parent if the parent has one; LSM `security.*` if an LSM is loaded (`unobserved`: kernel config) | IA:1320-1339; C:132-224 |
| on-disk write | `ext4_fill_raw_inode`: mode, uid/gid, `i_links_count = i_nlink`, times, `i_flags`, `i_file_acl`, `i_size_lo/hi = i_disksize`, generation, `i_block`, `i_disk_version`, `i_extra_isize`, `i_projid`, inode checksum (`i_size_high` is written for every type, even without `large_file`/`largedir`) | IN:4783-4876 |

---

## 1. `mkdir` and the first block of a directory

Records: DIR-001, 002, 003, 010, 011, NAME-001, 010, 011, DIR-2301, 6101 (and every base that says "create a directory").

- Path: `ext4_mkdir` (N:2997) -> `EXT4_DIR_LINK_MAX(dir)` guard (`EMLINK`, section 11) -> `ext4_new_inode_start_handle` (0.5) -> `ext4_init_new_dir`
  (N:2971) -> [`ext4_try_create_inline_dir` if `MAY_INLINE_DATA`, section 7] else `set_nlink(2)`, `i_size = 0`, `ext4_append` (N:53) ->
  `ext4_init_dirblock` (N:2925) -> `ext4_mark_inode_dirty` -> `ext4_add_entry` into the parent (section 2) -> `ext4_inc_count(parent)`, `ext4_update_dx_flag(parent)`, mark parent dirty.
- `ext4_append`: refuses with `ENOSPC` under `max_dir_size_kb`; checks the logical block is not mapped (`EFSCORRUPTED` if it is); `ext4_bread(CREATE)` -> `ext4_getblk` (IN:1006-1046: `ext4_map_blocks` result, `getblk`, then for a **new** mapping the buffer is zeroed **only if it is not already uptodate**, IN:1031-1034; a block number whose old buffer is still cached uptodate, for example a freed directory block reused soon after, keeps its stale bytes: `unobserved`); then `i_size += bs`, `i_disksize = i_size` (the on-disk size), inode dirtied. Block placement: goal = `ext4_inode_to_goal_block`, i.e.
  the **first block of the inode's group**, rounded down to the flex group's first group when flex_size >= 4 (`EXT4_FLEX_SIZE_DIR_ALLOC_SCHEME`; only regular files move to the next group),
  without pid colour because `delalloc` is the default (B:966-1006; extents path EX:215-275, 4444). Which free block mballoc returns is `unobserved` (allocator not followed;
  the lowest free block at or after the goal is the likely result).
- Block content (`ext4_init_dirblock`, traced): `.` = {ino, rec_len 12, name_len 1, type DIR if filetype, `.\0`}; `..` @12 = {parent ino, rec_len `bs - csum - 12`, name_len 2, type DIR, `..\0`};
  no other entry; with `metadata_csum` the tail at `bs - 12` with a valid checksum. `buffer_verified` set. Nothing else in the block is non-zero (new buffers are zeroed).
- Layouts: bs 1024 + csum: `..` rec_len 1000, tail @1012; bs 1024 no csum: `..` rec_len 1012; bs 4096 + csum: 4072, tail @4084; bs 4096 no csum: 4084; bs 65536 no csum: rec_len 65524 (the `..` entry; the empty-block case of section 0.1 does not apply here).
- Inode: `i_links_count 2`, `i_size = i_disksize = bs`, `i_blocks = bs/512` (one block; with `bigalloc` the cluster size), `EXTENTS_FL` + one extent (if `extent`) or `i_block[0]` = the block (if not), mode = `S_IFDIR | (mode & ~umask)`; flags per 0.5.
  The parent gains `i_links_count + 1`, `i_mtime = i_ctime = now`, and the entry (section 2).
- Guards: `EMLINK` when the parent is at 65000 links and not (`dir_nlink` and indexed); `ENOSPC` (retry once through `ext4_should_retry_alloc`); an inline-capable inode falls back to a block directory when
  `ext4_prepare_inline_data` returns `ENOSPC` (N:2978-2984; section 7); `EEXIST` comes from the VFS lookup first, `ext4_find_dest_de` repeats it (N:2054-2055).
- Old forms: before v5.13 the parent block is not wiped when entries leave it (section 3). `EXT4_FT_DIR_CSUM` tails and `metadata_csum` are v3.5 and later (not read; `unobserved` for the exact release).

## 2. Adding an entry to a directory (create, mknod, symlink, link, mkdir, rename target)

Records: EXT4-GRD-DIR-017, 017, 018, 021, NAME-001 .. 009, EXT4-VAL-SYMLINK-001, LINK-001, DIR-2302.

- Path: `ext4_create` / `ext4_mknod` / `ext4_symlink` -> `ext4_add_nondir` (N:2786) -> `ext4_add_entry` (N:2462, refuses a no-key name with `ENOKEY`) -> `__ext4_add_entry` (N:2358) ->
  [`generic_ci_validate_strict_name` -> `EINVAL`] -> `ext4_fname_setup_filename` (encrypts the name, computes the casefold fold and hash; sections 8 and 9) ->
  [inline: `ext4_try_add_inline_entry`, section 7] -> [`is_dx`: `ext4_dx_add_entry`, section 5] -> linear: for each block `0 .. i_size/bs - 1`: `ext4_read_dirblock(DIRENT)`
  (a hole at block > 0 returns NULL and the entry is added into a **new zeroed block created in place** with one empty entry; a hole at block 0 is `EFSCORRUPTED`; checksum verified when `metadata_csum`,
  `EFSBADCRC`) -> `add_dirent_to_buf` -> if `ENOSPC` and `blocks == 1 && !dx_fallback && dir_index`: `make_indexed_dir` (section 4); else next block; after the last block `ext4_append`.
- Dest search (`ext4_find_dest_de`, N:2037-2068): walk entries; `EEXIST` if `ext4_match`; an entry fits when `(de->inode ? rec_len - rec_len(de.name_len, dir) : rec_len) >= rec_len(new.name_len, dir)`.
  The search buffer ends at `bs - csum_size`. The new entry takes the **first** fitting entry in block order.
- Insert (`ext4_insert_dentry`, N:2070-2100): a live entry is shrunk to `rec_len(de.name_len, dir)` and the new entry placed behind it with the rest (`rlen - nlen`); an unused entry (inode 0) is reused with its whole `rec_len`.
  Writes inode, `file_type` (0 first, then by mode if `filetype`), name_len, name (not NUL-terminated), and with hash-in-dirent hash and minor_hash after the name. Slack bytes inside the new entry's rec_len are left as they were
  (zero in a block never used since creation).
- `rec_len(de.name_len, dir)` is evaluated with the directory for every entry including `.` and `..`: **in a hash-in-dirent directory the first insertion behind `..` shrinks `..` to 20 (not 12)**, and the first real entry starts at block offset 32. (traced N:2079-2086 with E:2601-2609.)
- After the write: `i_mtime = i_ctime = now` (the directory), `ext4_update_dx_flag`, `i_version` incremented, directory inode dirtied, `ext4_handle_dirty_dirblock` (checksum set). The new inode gets `EXT4_STATE_NEWENTRY`.
- A linear directory (no `INDEX_FL`) with more than one block is never converted by the driver, whatever the feature word says (`blocks == 1` condition, N:2430). It stays linear, entries go in the first block with room, in block order.
  This is the form after `tune2fs -O dir_index` on a volume made `^dir_index` (HTREE-001, DIR-021, DIR-2302): only a directory that is still one block, or that `e2fsck -fD` rehashes, becomes indexed.
- Guards on the whole path: block full everywhere -> `ext4_append` (new block with one empty entry of `bs - csum_size`, tail if csum; N:2446-2453); `ext4_append` can return `ENOSPC` (max_dir_size_kb, quota, disk full) and `EFSCORRUPTED`;
  a bad entry anywhere in the scanned block aborts the add (`EFSCORRUPTED`, N:2051-2053).
- With `dir_index` off but `EXT4_INODE_INDEX` still set in the inode (a corrupt or tune2fs'd volume), the flag is cleared on the next add (`ext4_update_dx_flag`).
- `ERR_BAD_DX_DIR` from `dx_probe` on an indexed directory: with `metadata_csum` the add fails (`EFSCORRUPTED`); without it `INDEX_FL` is **cleared** and the add continues linearly (N:2395-2411).

## 3. Removing an entry (unlink, rmdir, rename source)

Records: DIR-014, 016, 017, 2100, 2301, 6101.

- Path: `ext4_unlink` (N:3301) / `__ext4_unlink` (N:3228) or `ext4_rmdir` (N:3138) -> `ext4_find_entry` -> `ext4_delete_entry` (N:2709) -> [inline: `ext4_delete_inline_entry`] -> `ext4_generic_delete_entry` (N:2659).
  rmdir first requires `ext4_empty_dir` (N:3065: first block must hold `.` and `..` correctly, every other entry in every block must have inode 0; `ENOTEMPTY`).
- `ext4_generic_delete_entry` (traced, v7.3): scan the buffer (`bs - csum_size`); at the victim:
  - **has a predecessor in the same block**: predecessor `rec_len += victim.rec_len`; the whole victim is zeroed (`memset(de, 0, rec_len)`);
  - **first entry of the block**: `inode = 0` and everything from `name_len` to the end of its `rec_len` zeroed (rec_len kept);
  - `i_version` incremented. No block is ever freed and **no index entry is ever removed**: an htree leaf that loses all its entries stays, as one unused entry covering `bs - csum_size`; the dx_entry stays.
  The directory block is re-checksummed (`ext4_handle_dirty_dirblock`). The parent's `i_mtime = i_ctime = now`, `ext4_update_dx_flag`.
- **Older form (before v5.13, commit `6c0912739699`, first in v5.13)**: the predecessor is extended and the victim's inode and name bytes are **left in place** in the slack; for a first entry only `inode` was set to 0. `dx_move_dirents` set only `de->inode = 0` on moved entries (stale names stayed in the old leaf), and `make_indexed_dir` did not wipe the old block-0 entries after `..`. Era `older:ext4 driver <v5.13`.
- `unlink` then `drop_nlink(inode)`; at 0 links `ext4_orphan_add`; the inode is freed when the last reference goes (below). `rmdir`: `clear_nlink`, `i_size = 0` (not `i_disksize`), `ext4_orphan_add`, `ext4_dec_count(parent)` (section 11), parent times.
- Freeing (`ext4_evict_inode`, IN:169-334): at `i_nlink == 0` and no references: for a fast symlink `i_data` zeroed; `i_size = 0`; `ext4_truncate` frees the blocks (directories and symlinks use `EXT4_FREE_BLOCKS_METADATA | FORGET`,
  EX:2445-2449, which makes `ext4_forget` call `jbd2_journal_revoke` for each block unless `data=journal`, IJ:275-334, mballoc.c:6727-6781); xattrs released; `i_dtime = now`; `ext4_free_inode` clears the bitmap bit, bumps the group counts.
  The inode record keeps its mode, uid, times; `i_links_count` 0, `i_size_lo` 0 (the on-disk size is cleared by the truncate), `i_blocks` 0, empty extent header (`unobserved` in byte detail: `ext4_free_inode` and `ext4_ext_truncate` were not followed).
- `rmdir /lost+found` on a fresh mke2fs volume (DIR-2301, 6101): the root block is `.`(12), `..`(12), `lost+found`(rec_len to the end). `lost+found` has a predecessor `..`, so `..`.rec_len becomes `bs - csum - 12`, and the 20-byte entry is zeroed;
  root `i_links_count` 3 -> 2 (`ext4_dec_count` drops a directory only when `i_nlink > 2`, N:2773-2777). mke2fs left root at 3: `e2:lib/ext2fs/mkdir.c:180-189` increments the parent.
  A following `echo x > /lost+found` allocates the lowest free inode: with a journal, inode 11 again (the recently-deleted check is off), without a journal inode 11 is skipped for 60 s (IA:677-746). The entry lands behind `..` and `..` is shrunk to 12 again.

## 4. Making a directory indexed (`make_indexed_dir`) - option `dir_index`

Records: HTREE-001, 002, 003, 004, 010, 015, 016, 959, 2001, 2300, 6051, DIR-2100, DIR-021, LINK-006, EXT4-VAL-CASEFOLD-002, 013, HTREE-940, EXT4-VAL-CSUM-011 (base).

- Trigger (traced, N:2425-2436): the add into the **only** block (`i_size == bs`) of a non-indexed directory returned `ENOSPC` and `dir_index` is on (and the directory is not an inline one: inline directories go through section 7 first).
  No other trigger exists in the driver (the conversion is not done by `tune2fs`; `e2fsck -D` is a separate writer).
- Steps (N:2211-2346), all in one transaction:
  1. `ext4_check_dx_root`: `.` and `..` must be well formed, else `EFSCORRUPTED` (N:2161-2205).
  2. `ext4_append` a new block 1 (`bh2`); set `INDEX_FL` on the directory (in memory; written with the inode).
  3. Copy everything after `..` (`len` = from `..` + its rec_len up to `bs - csum_size`) to block 1; **`memset(de, 0, len)` in block 0** (the old tail is outside `len` and stays; v5.13 and later); in block 1 the last entry's `rec_len` is set to reach `bs - csum_size`;
     tail initialised in block 1 if csum.
  4. Block 0 becomes the root: `..`.rec_len = `bs - 12`; `dx_root_info` zeroed then `info_length = 8`, `hash_version = hash_in_dirent ? 6 : sbi->s_def_hash_version` (the **unsigned variant is never stored**: only the base 0, 1 or 2);
     `indirect_levels 0`; entry 0 = {block 1}, count 1, limit `R`. Hash version for the probe adds `s_hash_unsigned` (0 or 3), seed = `s_hash_seed`.
  5. The root is checksummed (`ext4_dx_csum_set`) and block 1 (`ext4_handle_dirty_dirblock`); `do_split` (section 5) splits block 1 around the median hash; the new entry is added to the half it belongs to (`add_dirent_to_buf`).
  Result: three blocks: root (0), the two halves (1 and 2). `i_size = 3 * bs`.
- Hash-collision continuation: a split between entries with the same hash stores `hash2 + 1` (low bit set) in the dx_entry (section 5).
- Old-tail overlay (record 6051, traced): with `metadata_csum` the old block-0 tail (12 bytes at `bs - 12`) is not cleared. The new root's dx_tail starts at `bs - 8`, i.e. on bytes 4..11 of the old tail: `dt_reserved` reads the old `det_rec_len` (0x000C), `det_reserved_zero2` (0) and `det_reserved_ft` (0xDE) = `0xDE00000C` as a le32;
  `dt_checksum` @`bs - 4` is overwritten by the dx checksum, which covers `dt_reserved`. Bytes `bs - 12 .. bs - 9` stay 0. (At 1 KiB the dx_tail is at 1016; at 4 KiB at 4088; `32 + 8R = bs - 8` for every power-of-two `bs`.)
- Which entry count triggers it (1 KiB + csum, 5-character names, rec_len 16): block 0 holds `.`(12) + `..` + entries in `1012 - 12 = 1000` bytes after `.`, i.e. 988 usable bytes after `..`'s own 12, so **61 entries fit** and the 62nd create converts (traced arithmetic; N:2119-2124, 2037-2068). Without csum: 62 fit, the 63rd converts.
- Guards: `dir_index` on; exactly one block; not inline; not already `dx_fallback`; the root must verify; blocks available. A directory of one block on a volume with `dir_index` **off** is never indexed.
  `s_def_hash_version` is read at mount (S:5268): changing the superblock afterwards (tune2fs, `EXT4_IOC_SET_TUNE_SB_PARAM` which sets only `es`, IO:1532-1533 sets the in-core copy) takes effect for this mount only in the ioctl case (`unobserved` for the race with a concurrent `make_indexed_dir`).
- Order of names for HTREE-015 (traced from N:1280-1359, 1905-2035): split map entries are collected back to front into `map[]`, sorted by `dx_sort_map` (comb sort then bubble sort, **not stable**: for count 3 equal-hash names end up in an order that depends on their position, N:1321-1345),
  the split index is the first position from the end at which the moved bytes would exceed half the block (using each entry's `rec_len` as stored, so the last entry of the block counts its slack), then `continued = (map[split].hash == map[split-1].hash)`,
  the index stores `map[split].hash + continued`, entries `split ..` move to the new block (`dx_move_dirents`), the rest are packed (`dx_pack_dirents`) and both blocks' last entry is extended to `bs - csum_size`. A new name goes to the new block when `hash >= hash2`.
  For the record's three 255-byte names (`rec_len` 264 each, last one extended to 484 at bs 1024 + csum): sorted order is B, A, C (B has the larger stored size 484 and ties with A), `move` = 2, split = 1, `hash2` = A's hash 0xade54e8c, continued = 1, index key 0xade54e8d. (The two hashes themselves were not recomputed.)

## 5. Growing an htree: leaf split, index split, new level (largedir)

Records: HTREE-002, 003, 004, 006, 008, 2001, 2300, 940, DIR-940, LINK-006.

- Path: `ext4_dx_add_entry` (N:2475-2653): `dx_probe` -> leaf at `dx_get_block(frame->at)` read as `DIRENT_HTREE` -> `add_dirent_to_buf` -> on `ENOSPC`:
  - if the lowest index block (`frame`) has `count < limit`: `do_split` (new leaf appended at the end of the directory, entries split by hash, `dx_insert_block` adds `{hash2 + continued, newblock}` after `at`; count + 1);
  - else (the index block is full): walk up while the parent is full (`restart = 1`); if every level up to the root is full and `levels == ext4_dir_htree_level(sb)` (2, 3 with `largedir`): **`ENOSPC`** and a kernel warning (N:2534-2545), nothing is changed;
    if a parent has room: split the full index node into halves (`icount1 = icount/2`, the upper half to a new node block, `dx_set_limit(entries2, N)`, `dx_insert_block(parent, hash of the first moved entry, newblock)`); if the root is the full one: **add a level**:
    a new node block takes all root entries (copied with `memcpy` including the countlimit, then `limit` reset to `N`, count unchanged), the root gets count 1, its single entry -> the new node, `indirect_levels += 1`; then the add is retried (`restart`).
  The retry repeats `dx_probe`, so the leaf split happens on the next loop.
- New blocks always go at the end (`ext4_append`): leaves, index nodes and levels interleave in block order by when they were created, not by tree position.
- Shape facts (traced): root count after k leaf splits at one level = k + 1 (until `R`); the first level-adding event happens when root count == `R` and the leaf to split is full; level 2 root then has count 1.
  A node split leaves `icount/2` and `icount - icount/2` entries. The number of names needed for a given depth depends on the hash values and name lengths (`unobserved`; the bounds are the capacities in 0.2).
- `largedir` guard: a third level exists only with the feature; the driver does not set the feature (E:2755-2759). With the feature on, `dx_probe` accepts `indirect_levels` 0..2.
  `i_size >= 2 GiB` is **not** blocked anywhere in the namei path (only `s_max_dir_size_kb` and the mapping limits apply; `largedir` appears in `fs/ext4` only at E:2757 and E:3532, by grep); the two-level capacity bounds it unless `largedir` (0.2 table: 258570 leaves, about 1.0 GiB, at 4 KiB blocks with csum).
  2 GiB is 2097152 blocks at 1 KiB, 1048576 at 2 KiB, 524288 at 4 KiB, 262144 at 8 KiB. At 1 KiB even 3 levels hold only 1952748 leaves: **a 1 KiB-block directory cannot reach 2 GiB**. At 2 KiB and 4 KiB it needs `largedir` and the third level. From 8 KiB the two-level capacity (1041418 leaves) is already above 2 GiB, so no `largedir` is needed (HTREE-008 `requires large_dir` is then not forced by the code; `unobserved`: the on-disk `i_size_high` is written regardless, E:3540-3544, IN:4834, but a reader without `largedir` ignores it, E:3532-3538).
- With hash-in-dirent (HTREE-940, EXT4-VAL-CASEFOLD-007): index nodes hold one fewer entry (`N - 1`, table 0.2); the dx_entry hashes are the dirent hash fields (`dx_make_map` reads `EXT4_DIRENT_HASH(de)`, N:1298-1301), root hash_version 6.
- Checksums: after every modification the touched index blocks are re-checksummed with `ext4_handle_dirty_dx_node` (N:514-520); a node's tail position uses its `limit`, so a block whose limit was wrong cannot be checksummed (a warning, not an error: N:504-508).

## 6. Name hashing (`ext4fs_dirhash`) - hash version, seed, signedness, length

Records: HTREE-010, 015, 016, 959, DIR-024-type cases (hash version/signedness variants).

| item | rule (traced, H:215-343) |
|---|---|
| default seed words | `0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476`; replaced by `s_hash_seed[0..3]` (le32) **unless all four are zero** |
| legacy (0, 3) | `dx_hack_hash_{signed,unsigned}`: ignores the seed; `hash0 << 1`; signed variant sign-extends each byte before the multiply |
| half_md4 (1, 4) | 32-byte chunks: `str2hashbuf(p, len, in, 8)` fills 8 words (length-clamped to 32, word values big-endian from the bytes; a tail shorter than 4 bytes is `pad << 8*n \| bytes` where `pad = len * 0x01010101`, **`len` being the bytes still unhashed**), then `half_md4_transform`; `hash = buf[1]`, `minor = buf[2]` |
| tea (2, 5) | 16-byte chunks, `in[4]`, `TEA_transform`; `hash = buf[0]`, `minor = buf[1]` |
| exact multiple | a name of exactly 16 (tea) or 32 (half_md4) bytes is one transform and the pad word is not used; 17 / 33 bytes take a second transform of a chunk of 1 byte padded with `pad = 0x01010101` words |
| siphash (6) | `fscrypt_fname_siphash(dir, name)` with the directory's dirhash key (needs the key; `EINVAL` otherwise); `hash = high 32 bits`, `minor = low 32 bits` |
| final | `hash &= ~1`; `hash == 0xFFFFFFFE` becomes `0xFFFFFFFC` (EOF marker); minor hash unmasked. So every stored dx hash is even and an odd stored key means "continued" (section 4). |
| signedness | signed variants use `signed char` for every byte in the full-word branch and in the tail; names with all bytes < 0x80 hash identically in both. The variant is `hash_version + s_hash_unsigned` (0 or 3), **in memory only** |
| casefold | `len != 0 && IS_CASEFOLDED(dir) && (!encrypted || key)`: the name is first folded with `utf8_casefold` into a 4096-byte buffer (`PATH_MAX`), then hashed; **if the fold fails (invalid UTF-8, unfoldable) the raw bytes are hashed** (`opaque_seq`, H:314-343) |
| `hash_alg` values | `s_def_hash_version` 0, 1, 2 are usable; 3..5 are accepted by the mount check (`<= DX_HASH_LAST`) but `dx_probe` refuses them in a root, and 6 is refused as a default |

The unsigned variant is selected from `s_flags` bit 0x2 set by mke2fs on a platform whose `char` is unsigned (`mke2fs.md` section 12.1); neither bit set -> the kernel picks by its own `char` and writes the bit (0.4).

## 7. Inline directories (`inline_data`)

Records: DIR-2000, DIR-010 (inline), INLINE-010, 011 (bases), DIR-2100 (excludes inline), CASEFOLD with inline.

- Enabling conditions (traced): feature `inline_data` (mke2fs refuses `-I 128`, `mke2fs.md` section 2); `i_extra_isize != 0`; the inode is not encrypted (IA:1310-1314). `ext4_get_max_inline_size` returns `0` when `i_extra_isize == 0` or the in-inode xattr space is too small (IL:110-136).
- Create (`ext4_try_create_inline_dir`, IL:1577-1608; from `ext4_init_new_dir` when `MAY_INLINE_DATA`): `ext4_prepare_inline_data(60)` -> `ext4_create_inline_data` creates the in-inode xattr **`system.data`** (name_index 7, name `data`, value empty) and clears `EXTENTS_FL`, sets `INLINE_DATA_FL`, zeroes `i_block`;
  then `i_block[0..3]` = parent inode number (the `..` of an inline directory), a fake entry at `i_block + 4` {inode 0, rec_len 56}; `set_nlink(2)`; `i_size = i_disksize = 60`. If the xattr cannot be created (`ENOSPC`), the flag state is cleared and a **block directory** is made instead (N:2978-2984). `.` is implied, not stored; there is no tail and no checksum other than the inode's.
- ibody layout in a 256-byte inode with `i_extra_isize` 32 (traced from X:2237-2310, IL:35-103, X:1636-1857): header magic 0xEA020000 at byte 160, first entry at 164: e_name_len 4, e_name_index 7, e_value_offs 0, e_value_inum 0, e_value_size 0, e_hash 0, `data`; entry length `EXT4_XATTR_LEN(4) = 20`; the empty value adds nothing.
  Free space for a value: `isize - 128 - extra - 28` = **68** bytes (256-byte inode: region 164..255 is 92 bytes; entry 20 + 4-byte terminator + value 68). 512-byte inode: 324.
- Add (`ext4_try_add_inline_entry`, IL:1198-1260): try the 56 bytes after the parent number (`inline_start = i_block + 4`, 56 bytes) with `ext4_find_dest_de`; if `ENOSPC` and the value is empty: `ext4_update_inline_dir` grows the xattr value to the maximum above if the gain is more than `rec_len(1)` (12): value 68 zero bytes at `IFIRST + e_value_offs` (24, i.e. inode bytes 188..255), `ext4_update_final_de` gives the new region one empty entry with rec_len 68, `i_size = i_disksize = i_inline_size = 128`; then the entry goes into the second region; if that also fails, **convert** (below).
  With 12-byte entries (names 1..4 bytes): the first insert reuses the unused 56-byte entry whole (an entry with inode 0 keeps its rec_len, N:2081-2087), each later insert splits the last entry; after four the last has rec_len 20 (12 + 8 spare) and a fifth does not fit (`20 - 12 < 12`). The second region (rec_len 68 initially) holds five (60 of 68, the last rec_len 20): **nine entries**; the tenth converts.
- Delete: `ext4_delete_inline_entry` (IL:1673-1725) merges within the region (`ext4_generic_delete_entry` with csum 0); the xattr value is **never shrunk**, `i_size` stays 128.
- Convert (`ext4_convert_inline_data_nolock`, IL:1099-1191): read the inline bytes, `ext4_check_all_de` (bad entry -> `EFSCORRUPTED`, nothing touched), `ext4_destroy_inline_data_nolock` (remove `system.data`, zero `i_block`, set `EXTENTS_FL` and an empty tree if the feature is on, clear `INLINE_DATA_FL`, clear `MAY_INLINE_DATA`), map block 0 (`ext4_map_blocks CREATE`, zeroed),
  `i_size = i_disksize = bs`, `ext4_init_dirblock(parent = i_block[0], inline_buf = buf + 4, inline_size - 4)`: `.` 12, `..` 12, the inline entries copied behind (offset 24), `ext4_update_final_de` extends the last entry to `bs - csum_size`, tail if csum. On failure the inline data is restored.
  The new entry is added in the same call to the now-linear one-block directory (an htree conversion happens later, section 4).
- Other inline-directory entries into `ext4_convert_inline_data`: `ext4_set_context` (FS_IOC_SET_ENCRYPTION_POLICY) converts an inline directory **before** writing the encryption context (C:159-161): an inline directory given a policy becomes a block directory.
- Rename inside one inline directory forces a re-read of the entry after a possible conversion (`force_reread`, N:3921-3950).
- `e2fsprogs` cannot make the growing form (`mke2fs.md`); `mke2fs` makes `lost+found` inline then expands it (`mke2fs.md` section 8), so on an `inline_data` volume `lost+found` is a block directory, not inline.

## 8. Casefolded directories

Records: CASEFOLD-003, 004, 005, 007, 008, 011, 024, 025, 2000, 2002, 2003, 3600, 012, 013, EXT4-VAL-NAME-003..007, DIR-040-type cases.

### 8.1 Enabling casefold on a volume made without it (CASEFOLD-003, route 0)

- Path: `EXT4_IOC_SET_TUNE_SB_PARAM` (since **v6.18**, commit `04a91570ac67`) -> `ext4_ioctl_set_tune_sb` (IO:1390-1536) -> `ext4_update_superblocks_fn` (IO:188-270) -> `ext4_sb_setparams` (IO:1319-1388).
- Guards: `CAP_SYS_ADMIN`; `set_flags` within `TUNE_OPS_SUPPORTED`; `EDIT_FEATURES` and `FEATURES` are exclusive; the casefold bit must be in `EXT4_TUNE_SET_INCOMPAT_SUPP` (it is: IO:1260-1266); `EXT4_TUNE_FL_ENCODING` and `ENCODING_FLAGS` are accepted only in the **same call that enables casefold** (`enabling_casefold`, else `EINVAL`); `encoding` must be 0 or `EXT4_ENC_UTF8_12_1` (1); `encoding_flags & ~(STRICT 1 | NO_COMPAT_FALLBACK 2)` -> `EINVAL`. Without those flags the call fills `encoding = 1`, `encoding_flags = 0`.
- Writes: `s_feature_incompat |= 0x20000`, `s_encoding = 1`, `s_encoding_flags` (2 or 3 in the record's call), `s_checksum` recomputed with `metadata_csum`, written to the primary and **every backup** superblock (only the primary and two backups are journalled). Order: the backup superblocks are updated one by one, a bad backup checksum is skipped (`ext4_update_backup_sb`, IO:107-176).
- After this call `sb->s_encoding` is still NULL until the next mount (`ext4_encoding_init` runs only in `ext4_fill_super`, S:5434); what a casefolded directory does before a remount is `unobserved` (`generic_ci_validate_strict_name` has `WARN_ON_ONCE(!s_encoding)`, FSH:3390).

### 8.2 Making a directory casefolded (`chattr +F`, CASEFOLD-004, 2000, 2002, 2003, 3600)

- Path: `FS_IOC_SETFLAGS` / `FS_IOC_FSSETXATTR` -> `ext4_fileattr_set` (IO:1011-1039) -> `ext4_ioctl_setflags` (IO:590-709).
- Guards: flags outside `EXT4_FL_USER_VISIBLE` -> `EOPNOTSUPP`; `ext4_mask_flags(mode, flags) != flags` -> `EOPNOTSUPP` (so +F on a regular file or symlink is refused here); changing `CASEFOLD_FL` needs the `casefold` feature (`EOPNOTSUPP`), a directory (`ENOTDIR`) and `ext4_empty_dir` (`ENOTEMPTY`); quota files refused; there is no encryption check in this path: `+F` on an empty directory that already has a policy is accepted (whether its dirhash key then exists is `unobserved`: FK:406-407 derives the key only when the directory is casefolded at key-setup time).
  `EXT4_INDEX_FL` is in `USER_VISIBLE` but not `USER_MODIFIABLE`: `chattr +I` is silently masked.
- Writes: `i_flags` bit 0x40000000, `i_ctime = now`, `i_version`, inode dirtied (one 1-block transaction). `S_CASEFOLD` set in `i_flags` of the VFS inode (IN:5165-5173).
- Inheritance: every new **directory** under a casefolded directory gets `CASEFOLD_FL` (0.5); files and symlinks do not.
- An existing inline empty directory gets the flag without being converted; an indexed directory cannot be empty, so the flag can never be added to one.

### 8.3 Lookup, create and the stored name (traced)

- The stored name is the **name as given** (not folded): `ext4_insert_dentry` copies `fname_name(fname)`, which for an unencrypted directory is the user's bytes (N:2091-2092). Only the hash and the match use the fold.
- Fold buffer for matching: `ext4_fname_setup_ci_filename` (N:1362-1397) folds into **255 bytes** (`EXT4_NAME_LEN`); a fold of 256 bytes or more (CASEFOLD-024: 127 x U+0130 folds to 381 bytes + `a`) makes `utf8_casefold` fail, `cf_name.name = NULL`, and the match falls back to the unfolded comparison (`utf8_strncasecmp`, LF:1937-1940). The hash folds into a 4096-byte buffer, so it uses the full fold.
- Match (`ext4_match`, N:1405-1451, `generic_ci_match` LF:1896-1950): byte-identical first, then fold compare; a name that cannot be folded (invalid UTF-8) is **never equal** by fold on either kind of volume (`utf8_strncasecmp` returns `-EINVAL`; the strict volume only adds a `pr_err`, LF:1944-1948) but is equal when byte-identical. Hence on a volume without the strict flag a name with bytes `C3 28` can be created (EXT4-VAL-CASEFOLD-003): it matches only byte-for-byte.
- Strict flag: `s_encoding_flags & SB_ENC_STRICT_MODE_FL` (1): `generic_ci_validate_strict_name` refuses an invalid-UTF-8 name in a casefolded directory with `EINVAL` before anything is written (FSH:3380-3394; N:2378). The flag is set by mke2fs (`-E encoding_flags=strict`, not traced here) or the ioctl of 8.1.
- Unicode tables: `UNICODE_AGE(12, 1, 0)` is the only encoding (S:1979-1998). Code points assigned after 12.1.0 are treated as **stoppers with no mapping**: valid, unfolded, unnormalised (`utf8byte` U8N:512-514, `utf8nlen` U8N:397-399); so U+1FA74 (assigned in 13.0) folds to itself.
  Normalisation is NFD with default-ignorable code points removed and full case fold (`UTF8_NFDICF`); a name that folds to an empty string (only ignorables) is valid; leading continuation byte -> invalid (U8N:438-440).
  Hangul syllables decompose to jamo (`HANGUL` leaf, U8N:196-198, 365).
- Equivalent spellings collide: creating a second name whose fold equals an existing one returns `EEXIST` from the VFS lookup or `ext4_find_dest_de`.
- Hash and hash version: section 6 (folded name hashed). A casefolded unencrypted directory uses the volume's `s_def_hash_version` like any other.
- `unlink` and `rmdir` on casefolded directories call `d_invalidate(dentry)` (N:3218, 3329); no on-disk effect.
- Version: casefold is v5.2 (`b886ee3e778e`, `git describe --contains` v5.2-rc1); hash-in-dirent v5.13 (`471fbbea7ff7`, v5.13-rc1); largedir v4.13 (`e08ac99fa2a2`); the `no_compat_fallback` encoding flag is present in v7.3 (release not determined).

## 9. Encrypted names and the stored hash

Records: EXT4-VAL-CASEFOLD-006, 013, 2000, 3600, NAME-2000, 2002, HTREE-940, CRYPT-009, 005, 011, 032 (bases).

### 9.1 Policy on a directory (`FS_IOC_SET_ENCRYPTION_POLICY`)

- Path: `ext4_ioctl` (IO:1816-1819, **`EOPNOTSUPP` without the `encrypt` feature**) -> `fscrypt_ioctl_set_policy` (FP:522-571) -> `set_encryption_policy` (FP:475-520) -> `ext4_set_context` (C:132-224).
- Guards (traced): owner or capable (`EACCES`); the inode already has a policy: equal -> 0, different -> `EEXIST`; not a directory -> `ENOTDIR`; `IS_DEADDIR` -> `ENOENT`; **not empty** (`ext4_empty_dir`) -> `ENOTEMPTY`;
  unsupported modes or flags, a v1 policy on a **casefolded** directory (FP:224-229) -> `EINVAL`; v2: the master key must have been added (`fscrypt_verify_key_added`); root inode refused (`EPERM`, C:144); `EXT4_INODE_DAX` -> `EOPNOTSUPP`; an **inline** directory is converted to a block directory first (C:159-161).
- Writes: the xattr `index 9 name "c"` with the context (v2: version 2, modes, flags, master key identifier, 16-byte nonce; nonce random), then `EXT4_ENCRYPT_FL` set and `S_ENCRYPTED` (C:206-215), inode dirtied. The in-inode vs block placement of the xattr follows 0.5 / section 10.4.
- Policy flags: the padding is **`flags & 3`: 0x00 = PAD_4, 0x01 = PAD_8, 0x02 = PAD_16, 0x03 = PAD_32**; the records' "padding flag 4" means PAD_4, value 0x00 (uapi `fscrypt.h:15-19`). DIRECT_KEY 0x04, IV_INO_LBLK_64 0x08, IV_INO_LBLK_32 0x10, mutually exclusive.

### 9.2 Creating names in an encrypted directory

- `fscrypt_setup_filename` (FN:342-417): not encrypted or name is `.`/`..` -> the name as given; key present: `fscrypt_fname_encrypted_size` = `max(len, 16)` rounded up to the padding (4/8/16/32), **capped at 255** (`NAME_MAX`); `ENAMETOOLONG` if `len > 255`; the name is NUL-padded to that size and encrypted (one block of the filename cipher, IV from the nonce);
  no key and not a lookup: `ENOKEY`.
- So ciphertext lengths: PAD_4: 1..16 -> 16, 17..20 -> 20, ..., 149..152 -> 152; a 255-byte name stays 255 (padding capped; FN:166-180). The stored `name_len` is the ciphertext length; the bytes are arbitrary and may contain `0x00` and `/`.
- The dirent stored is `{ino, rec_len, name_len = ciphertext len, file_type, ciphertext}`; the ciphertext is **not** NUL-terminated and may be shorter than a multiple of 4 (then `rec_len` pads).
- **Hash in dirent** (directory both encrypted and casefolded, E:2547-2550): `ext4_fname_setup_ci_filename` (N:1362-1397) sets `hinfo.hash_version = SIPHASH`, then `ext4fs_dirhash(dir, folded_plaintext)` -> the siphash of the **casefolded plaintext** with the directory's dirhash key (the key is derived at key setup only when the directory is casefolded **at that time**, FK:406-407, 702-703, 764-765); an unfoldable name is hashed unfolded.
  `hash = high 32 & ~1`, `minor_hash = low 32 bits`; both are stored right after the ciphertext at `(8 + name_len + 3) & ~3` (8 bytes), and `rec_len` includes them (0.1). The root's `hash_version` is 6 (section 4). `dx_make_map` and the index keys use the stored hash, so splitting never needs the key.
- `dx_probe` for such a directory skips hashing the user name (it is already in `fname->hinfo`, N:824-832).
- The `..`-shrinks-to-20 consequence (section 2) and the one-slot-fewer index nodes (0.2) apply.
- `CONFIG_FS_ENCRYPTION` and `CONFIG_UNICODE` are required (`unobserved`: kernel config).
- A **block size above the page size** with `encrypt` is refused at mount (S:5134-5150) (`EXT4-VAL-DIR-009`/`940` need `^encrypt`).
- Subdirectories, files and symlinks created in the directory inherit the policy (`fscrypt_prepare_new_inode`); `link` and `rename` across policies fail with `EXDEV` (FH:74-117). `fscrypt_set_context` writes the new inode's context first (IA:1325).

## 10. Symlinks

Records: EXT4-VAL-SYMLINK-001..008, 011, CRYPT-032 (base), DIR with `^extent`.

- Path: `ext4_symlink` (N:3363-3455): `fscrypt_prepare_symlink` (FH:240-283) computes `disk_link.len`: unencrypted `len + 1` (target plus NUL), `ENAMETOOLONG` if `> bs`, so the maximum target is `bs - 1`;
  encrypted: `sizeof(le16) + ciphertext_len + 1` with the padded ciphertext (min 16, `max_len = bs - 3`).
  -> `ext4_new_inode_start_handle(S_IFLNK | 0777)` (mode `0777`, owner from the caller) -> encrypted: `fscrypt_encrypt_symlink` (FH:285-339: `le16 ciphertext_len`, ciphertext, a NUL) and `i_op = encrypted symlink`.
- **Fast or slow** (traced, N:3412-3434): slow iff `disk_link.len > EXT4_N_BLOCKS * 4 = 60`. So a target of **59 bytes (len 60) is fast, 60 bytes (len 61) is slow**. An encrypted target is fast iff `2 + ciphertext + 1 <= 60`, i.e. ciphertext <= 57 (PAD_4: plaintext up to 56).
- Fast: `EXTENTS_FL` cleared (no tree), `memcpy(i_data, disk_link.name, disk_link.len)` (target **and** the NUL; the rest of `i_block` stays zero), `i_size = i_disksize = len - 1` (for encrypted: `2 + ciphertext`), no block; `i_blocks 0`.
- Slow: `ext4_init_symlink_block`: `ext4_bread(CREATE)` block 0 (zeroed), `memcpy(name, len)` (target + NUL), `i_size = i_disksize = len - 1`; mapping by the volume: **extent** -> `EXTENTS_FL` + one extent; **`^extent`** -> `i_block[0] = block` (direct block; the goal is the parent group start, `IND:217-263`, with delalloc on no pid colour: B:996-997);
  `i_blocks = bs/512`. A symlink target is never stored inline by v7.3 (`ext4_get_link` only reads legacy inline links, SY:73-91).
- Reader-side fast test (what a conformant reader must replicate): `ext4_inode_is_fast_symlink` (IN:151-164): without the `ea_inode` feature: `i_blocks - ea_blocks == 0` (`ea_blocks = cluster_size/512` if `i_file_acl`), not inline; **with `ea_inode`: `i_size != 0 && i_size < 60`**. The two agree for everything the writer makes.
- Symlink with an xattr (EXT4-VAL-SYMLINK-006, 008): `user.*` cannot be set on a symlink (VFS refuses: `xattr_permission`, `linux:fs/xattr.c:159-175` -> `EPERM`); `trusted.*` (needs `CAP_SYS_ADMIN`) and `security.*` are accepted. `ext4_xattr_set_handle` (X:2351-2480): value to the inode body first if the inode has xattr space (`i_extra_isize != 0` and room: for a fast symlink `i_block` is untouched, body is 256 - 128 - 32 - 4 = 92 bytes in a 256-byte inode; none in a 128-byte inode), else the external block (`ext4_xattr_block_set` allocates `ext4_new_meta_blocks`, sets `i_file_acl`, X:2064-2187; `i_blocks` + `bs/512`).
  With `ea_inode`: a value whose `EXT4_XATTR_SIZE(len) > bs - 20 - 32 - 4` (**968 at bs 1024, 4040 at bs 4096**) goes to an **EA inode** from the start (X:2444-2447, XH:90-91); a smaller value goes to the body, then the block, and to an EA inode only if the block cannot hold it (X:2466-2475).
  So "about 4000 bytes" is an EA inode at 1 KiB blocks and a block-resident value at 4 KiB blocks (EXT4-VAL-SYMLINK-007). The xattr area is traced only to this decision; EA-inode creation (`ext4_xattr_inode_create`, X:1476) was not followed.
- A fast symlink with an external xattr block keeps `i_blocks != 0` in a reader's view: a reader using only `i_blocks == 0` for fast misreads it (the kernel subtracts `ea_blocks`).
- Eras: the reader-side `i_blocks` test is the only branch when `ea_inode` is off; the release that added the `ea_inode` branch and the v2.6.28 writer threshold were not read (`unobserved`).

## 11. Link counts, `dir_nlink`, rename and whiteouts

Records: LINK-001, 004, 006, 007, 995, DIR (rename), whiteout forms.

- Counts: `ext4_inc_count` (N:2761-2767): `inc_nlink`; if the inode is indexed (`is_dx`: feature + `INDEX_FL`) and the count is now `> 65000` or `== 2`: `set_nlink(1)`. `ext4_dec_count` (N:2773-2777): drop only when the inode is not a directory or `i_nlink > 2` (a directory at 2 or 1 is not decremented).
  `EXT4_DIR_LINK_MAX(dir)` = `i_nlink >= 65000 && !(dir_nlink && is_dx(dir))` -> `EMLINK` on mkdir, directory rename into a full directory; `ext4_link` refuses `i_nlink >= 65000` on any inode (N:3500).
  A non-indexed directory therefore stops at 65000 links; an indexed directory on a `dir_nlink` volume continues: the 64999th subdirectory (count 65001) sets `i_links_count` 1 and later increments keep it at 1 (the `== 2` case re-sets 1); `rmdir` of a subdirectory then does not change it.
  `EXT4_DIR_LINK_EMPTY` (rmdir warning): 1 or 2.
- **The driver does not set `dir_nlink`** (v4.13 and later, commit `c74148920672`). Before it (era `older:ext4 driver v2.6.28..v4.12`, read in v2.6.28 N:1660-1675 and v3.1 N:1688-1702) `ext4_inc_count` set the feature on the first overflow or `== 2`, `i_nlink >= 65000` was already the threshold, and `EXT4_DIR_LINK_MAX` was `!is_dx(dir) && i_nlink >= 65000` (no feature needed).
  v7.3 needs `dir_nlink` from mke2fs (in the ext4 profile).
- Rename (`ext4_rename`, N:3799-4051), same-directory or across: find old and new entries; flags `RENAME_WHITEOUT` first creates a whiteout inode (`S_IFCHR | 0`, device 0:0, `WHITEOUT_DEV`, a new inode in the parent, N:3756-3789); a directory source needs an empty target if one exists (`ENOTEMPTY`) and, across directories, `EMLINK` when the new parent is full;
  order of writes: whiteout entry (the old entry now points at the whiteout inode with type CHRDEV) -> add or overwrite the new entry (`ext4_setent` rewrites inode and, with `filetype`, the type byte, keeping the old entry's type) -> source `i_ctime` -> delete the old entry (not with a whiteout) -> parent times;
  **a moved directory's `..` is rewritten last** (`ext4_rename_dir_finish`, N:3614-3641), after the new entry exists and the old one is gone (a window visible only without a journal, LINK-995). Counts: old parent -1 (`ext4_dec_count`), new parent +1 (`ext4_inc_count`), a replaced empty target directory `clear_nlink`, an overwritten file loses one link.
  Cross-directory moves of a directory need the `..` block loaded and journalled (`dir_bh`); inline directories rewrite `i_block[0]` (`ext4_mark_inode_dirty`). `ext4_fc_mark_ineligible` for directory renames (fast-commit not traced).
- Hard link (`ext4_link`, N:3457-3521): `i_ctime`, `ext4_inc_count`, add the entry, mark dirty; `EXDEV` for project-ID mismatch and encrypted policy mismatch; a link to an `O_TMPFILE` inode removes it from the orphan list.
- `RENAME_EXCHANGE` (`ext4_cross_rename`, N:4053-4194) was not read in full: `unobserved`.

## 12. Option and parameter rules for this unit (what each input option reaches)

| option key (count) | reaches | guards / defaults / combinations (all traced above) |
|---|---|---|
| `-O dir_index` (19) | section 4 | default in `base_features` (all profiles). Needed for any indexing by the driver. With it on, only directories that are **one block** at the time of the next `ENOSPC` are indexed. `-O ^dir_index` (1): directories stay linear; `EXT4_INODE_INDEX` cleared if found set |
| `-O casefold` (14), `^casefold` (1) | 8.1-8.3 | needs `CONFIG_UNICODE` (mount refused otherwise); `-E encoding` is mke2fs's; the volume can hold only utf8-12.1.0; the flag is per directory |
| `-O encrypt` (7) | 9 | the policy ioctl needs the feature; block size above the page size refused; `encrypt` + casefold needs a v2 policy |
| `-E encoding` (6), `encoding=utf8` (5) | 8 | sets `s_encoding` 1 (mke2fs); the driver accepts only 1 |
| `-O ^metadata_csum` (5), `metadata_csum` (3) | 0.1-0.3, 4, 5 | tail/dx_tail present or absent, limits +/- 1, entry area `bs` or `bs - 12`; independent of the inode-checksum seed |
| `chattr +F` (4) | 8.2 | empty directory, feature on, directory only; v1 encryption policy refused afterwards |
| `FS_IOC_SET_ENCRYPTION_POLICY` (4) | 9.1 | empty directory, key added for v2, not the root, not DAX |
| `-O inline_data` (3), `-I 256` (1) | 7 | refuses `-I 128` at mke2fs; capacity 56 + (isize - 188) bytes; encrypted inodes are never inline |
| `-b 1024` (3), `-b 65536` (2) | 0.1-0.2, 1 | tables of 0.2; 64 KiB blocks: rec_len 0xFFFF special case; mount of `bs > page size` needs a kernel with large-folio support (`blocksize_gt_pagesize`, a sysfs feature that exists only with `CONFIG_TRANSPARENT_HUGEPAGE`, sysfs.c:368-392; `s_min_folio_order = get_order(bs)`, S:5253) (`unobserved`: the block layer's own refusal path not followed) |
| `-O filetype` (2), `^filetype` (1) | 0.1, 2 | type byte 0 when off; the 16-bit name_len form is never written by the driver |
| `-O ^extent` (2) | 1, 10 | directories and slow symlinks are block-mapped: the first 12 blocks direct, block 13 needs a single-indirect block (DIR-2302); `mke2fs` refuses `^extent` with the default `64bit` (`mke2fs.md` trap 3) |
| `-O dir_nlink` (2), `-O large_dir` (1) | 11, 5 | `dir_nlink` is in the ext4 profile; `large_dir` raises the level limit to 3 |
| `-E hash_seed=<uuid>` (1) | 6 | stored by mke2fs at `s_hash_seed`; all-zero seed means the built-in default words |
| `-O extent` (1), `-O ea_inode` (1) | 10 | thresholds in section 10 |
| `-O dir_index` / `^dir_index` / tune2fs (HTREE-001) | 2, 4 | the driver never converts a multi-block directory |

Silent overrides: `s_flags` hash signedness is set by the kernel at a read-write mount if neither bit is present (0.4); a stored `hash_version` of 3..5 is rejected; the unsigned hash version is never stored; `INDEX_FL` is cleared when `dir_index` is off.
Refused combinations: casefold directory + v1 encryption policy; encrypt + block size above page size; casefold on a non-empty directory; inline_data + 128-byte inodes (mke2fs).

---

## 13. Base layouts (bases whose last writer is `ext4 driver`)

Geometry comes from `mke2fs.md` section 12: **G1** = `-t ext4` 64 MiB, bs 1024, 8 groups, one flex group, inode table at block 275, root dir block 4371, `lost+found` 4372-4383; **G2** = `-t ext4 -b 4096`, 64 MiB, 1 group, inode table at block 41, root block 10, `lost+found` 11-14;
256-byte inodes, `metadata_csum` on, 64-byte descriptors, journal inode 8, orphan file inode 12 (`mke2fs.md` 7; with `-O quota` the quota files take 3 and 4, with `project` the orphan file moves to 13), so for the default ext4 features **the first inode the driver allocates is 13** and, for every record listed here, in group 0 (0.5: all groups form one flex group). Inode `N` is at byte `itable * bs + (N - 1) * 256`:
inode 13 is at byte 284672 (G1) / 171008 (G2). The superblock, descriptors, bitmaps, journal and `lost+found` are as mke2fs left them except for the counters listed per table; what changes on a mount is `s_free_blocks_count`, `s_free_inodes_count`, `s_mnt_count`, `s_wtime`, `s_kbytes_written`,
`s_mtime`, `s_last_mounted` (unmounted cleanly: `s_state` valid; `s_last_orphan` 0 or the orphan file empty), the descriptor counts, `bg_flags` (`INODE_UNINIT` / `BLOCK_UNINIT` cleared for group 0), `bg_itable_unused`, `bg_used_dirs_count` and the bitmap checksums (`traced` for the fields touched: 0.5; their values are `unobserved`: they depend on the run). File length: unchanged (`blocks * bs`).
Block numbers the driver allocates are `unobserved` (mballoc not followed): the likely result is the lowest free block of group 0 after the goal; in G1 that is block 4385 for the first one, in G2 a hole between 10 and 24 or the first block after the journal.

### 13.1 Directory made by `mkdir` (DIR-002, 003, 010, 011, 001, NAME-001, 006, 007, 010, 011, LINK-001, EXT4-VAL-LINK-002, EXT4-VAL-SYMLINK-001's directory; EXT4-VAL-CSUM-011, ALLOC-018's directories)

| structure | where | size | content |
|---|---|---|---|
| directory inode N | `itable*bs + (N-1)*256` | 256 | mode `0040755 & ~umask` (the caller's), links 2 (3 later, one per subdirectory), `i_size = bs`, `i_blocks = bs/512`, `i_flags 0x80000` (extents) plus inherited flags, extent header at inode+0x28 (magic 0xF30A, entries 1, max 4, depth 0) + one extent {block 0, len 1, start = the allocated block}, `i_extra_isize` 32, `i_crtime` = `i_mtime`, checksum at 0x7C/0x82 |
| directory block | the allocated block | `bs` | 0.1 and section 1: `.` @0 rec_len 12; `..` @12 rec_len `bs - csum - 12`; tail @`bs - 12` if csum |
| parent block | parent's block 0 | `bs` | a new entry `{ino, rec_len 12 for names of 1..4 chars, ...}` behind the previous last entry, whose `rec_len` is cut back to its own size (section 2) |
| parent inode | | | `i_links_count + 1`, mtime = ctime = now |
| entry for `N` in a fresh root | root block 0 | | `.` 12, `..` 12, `lost+found` 20 (in the mke2fs image), then the driver's entries; each new entry is placed in the **first** entry that fits, i.e. behind `lost+found` (its slack `bs - csum - 44`) |

Worked, G1 (`bs 1024`, csum): the first `mkdir /d` takes inode 13 and one block; new block: `.` {13, 12, 1, 2, `.`}, `..` {2, 1000, 2, 2, `..`} at offset 12, 0xDE tail at 1012; the root block (4371) in the mke2fs image is `.`(12), `..`(12), `lost+found` @24 with rec_len 988 (to the tail; the shape is `assumed` from `ext2fs_new_dir_block` plus `ext2fs_link`, the latter not read); `d` goes behind `lost+found`: its rec_len is cut from 988 to 20 and `d` {13, name_len 1, type 2} is at offset 44 with rec_len 968; root `i_links_count` 4. Without csum (DIR-010, `^metadata_csum`): `..` rec_len 1012, no tail, root last entry reaches 1024. G2 (bs 4096): `..` 4072, tail @4084 (4084 without tail); the first entry after `lost+found` at 44 with rec_len 4040 (csum).
Marks: entries `traced`; block numbers `unobserved`.

### 13.2 Directory with `^filetype` (DIR-001)

Same as 13.1 but every `file_type` byte (`.`, `..`, each entry) is 0 and `s_feature_incompat` lacks 0x2; `traced` (0.1, N:2088-2090). mke2fs's own entries (root, lost+found) are written by `ext2fs_new_dir_block` with `filetype` 0 as well (`e2:lib/ext2fs/newdir.c:57-69`).

### 13.3 Non-directory entries (EXT4-GRD-DIR-017, LINK-001, NAME-001/006/007, EXT4-VAL-SYMLINK-001/005, DIR-017/018)

| structure | content |
|---|---|
| regular file inode | mode `0100666 & ~umask`, links 1, `i_size 0`, `i_blocks 0`, `EXTENTS_FL` + empty header (entries 0, max 4) when extents |
| entry | `{ino, rec_len, name_len, type}`: type 1 (reg), 3, 4, 5, 6, 7 per 0.1 when `filetype` |
| `ln` (LINK-001) | the inode's `i_links_count` +1 per name, ctime updated; entries in two directories point at one inode (type from the inode mode) |
| fast symlink (EXT4-VAL-SYMLINK-001, target 10) | inode mode `0120777`, `EXTENTS_FL` **clear**, `i_block` = target + NUL (11 bytes) + 49 zero bytes, `i_size = 10`, `i_blocks 0`, links 1, `i_extra_isize 32` |
| slow symlink, extent volume (target 100) | `EXTENTS_FL`, one extent {0, 1, block}, `i_size 100`, `i_blocks = bs/512`; the block holds the 100 bytes + NUL then zeros |
| slow symlink, `^extent` (EXT4-VAL-SYMLINK-004) | no `EXTENTS_FL`, `i_block[0]` = the block, `i_blocks = bs/512`, block as above; the volume is `^extent,^64bit` (`mke2fs.md` section 2 trap) |

### 13.4 Indexed directory (HTREE-002, 003, 004, 010, EXT4-VAL-CSUM-011, DIR-2100, HTREE-2001, 2300, 6051, LINK-006)

Formula, a directory of `L` leaf blocks at one level: blocks `0` (root), `1 .. L` (leaves and, after a level was added, index nodes, in creation order); `i_size = (L + 1) * bs` (+ index nodes); `INDEX_FL` 0x1000 in `i_flags` (`i_flags 0x81000`); root per 0.2.
Right after the conversion (`L = 2`): blocks 0, 1, 2; `i_size = 3 * bs`; root `count 2`, entries `{0 (countlimit), block 1}` and `{hash2 + continued, block 2}`; both leaves end at `bs - csum_size`. G1 / G2 worked numbers for the root: limit `R` = 123 / 507 (csum) and 124 / 508 (no csum), dx_tail @1016 / @4088,
`dx_root_info` {0, `hash_version` (1 = half_md4 for mke2fs's default `s_def_hash_version`, 0 for HTREE-010), 8, 0, 0}, the root's `..` rec_len `bs - 12`, the old tail bytes at `bs - 12 .. bs - 1` remain (section 4). HTREE-010 (legacy): the base is the same with `hash_version 0` and the stored hash values from `dx_hack_hash`, whose seed is ignored. The leaf hashes and which names sit in which leaf depend on `s_hash_seed` (random per image) and the names (`unobserved` without the seed).
After `k` leaf splits: root `count = k + 1`; each leaf holds the names whose hash is in its range; the dx_entry hash keys are even or odd-by-continuation. When the root count equals `R` and the next leaf split starts, a level is added (section 5): block `L + 1` becomes the first index node holding all `R` entries, root count 1, `indirect_levels 1`. HTREE-003 and HTREE-004 stop at exactly those two states (count == `R`, then level added).
The directory inode: `i_size`, `i_blocks = bs/512 * (blocks)`, `i_links_count` = 2 + subdirectories (or 1 once past 65000 with `dir_nlink`, section 11); extents: leaves appended in order are contiguous if the allocator allows (`unobserved`; the extent tree grows per `ext4-driver-extents.md`).
DIR-2100 (delete down to empty leaves): after the removals the leaf blocks remain with one unused entry each (section 3); the root and index nodes are unchanged; `i_size` unchanged.

### 13.5 Inline directory (INLINE-010, 011, DIR-2000)

| structure | G with 256-byte inode, extra 32 | content |
|---|---|---|
| inode | | mode `0040755`, links 2, `i_size 60`, `i_blocks 0`, `i_flags 0x10000000` (INLINE_DATA; no 0x80000), `i_block[0..3]` = parent inode number (le32); `i_block[4..59]`: one entry {0, 56 or the rest} until entries exist; `i_extra_isize 32` |
| ibody xattr | byte 160 (magic `EA 02 00 00`), entry at 164 {4, 7, 0, 0, 0, 0, `data`} | no value until the first growth |
| after growth | value 68 bytes at inode bytes 188..255; `i_size 128`; entry `e_value_size 68`, `e_value_offs 24` | second region first entry {0, rec_len 68} |
| entries (names 1..4 bytes) | 12 bytes each at `i_block + 4 + 12k` (first four), then at inode 188 + 12k | the last of region 1 has rec_len 20 (absorbs 8) |

No data block, no tail checksum (the inode checksum covers it); the parent holds the entry as usual. `traced`.

### 13.6 Casefolded directory (CASEFOLD-004 base) and encrypted casefolded directory (EXT4-VAL-CASEFOLD-006 base)

| structure | content |
|---|---|
| superblock | `s_feature_incompat` has 0x20000 (casefold) [+ 0x10000 encrypt]; `s_encoding 1`; `s_encoding_flags` as mke2fs set it (`-E encoding=utf8` alone: 0) |
| casefold dir inode | as 13.1 plus `i_flags |= 0x40000000`; a directory under it inherits the bit |
| encrypted dir inode | `i_flags |= 0x800` (`EXT4_ENCRYPT_FL`, E:494), the context xattr (index 9, name `c`) in the ibody of a 256-byte inode: a v2 context is 40 bytes (version, contents mode, filenames mode, flags, log2_data_unit_size, 3 reserved, 16-byte key identifier, 16-byte nonce; `fscrypt_private.h:78-87`, nonce size 16 `assumed`); entry length `EXT4_XATTR_LEN(1)` = 20, so 20 + 40 + 4 of 92 ibody bytes |
| entries | stored names are the user's bytes (casefold only) or ciphertext (encrypted); hash-in-dirent entries are 8 bytes longer (0.1); in block 0 `..` is 20 after the first entry (section 2); the first entry then starts at 32 |
| htree (EXT4-VAL-CASEFOLD-002, 013) | root hash_version 1 (casefold only: half_md4 of the folded name) or 6 (encrypted + casefold) |

Block number and nonce/key values: `unobserved`.

### 13.7 Other driver-made bases that contain directories (listed so they are not re-derived)

ALLOC-014 (10 files in one directory, `uninit_bg`), ALLOC-018 (directories in several groups: **with `flex_bg` and 16 groups or fewer every directory lands in group 0** by 0.5; separating groups needs `^flex_bg` or a flex size of 1, then top-level directories are spread by `hash(name) % ngroups`),
CRYPT-005/009/011/032 (encrypted tree: a regular file, a directory, a symlink get `ENCRYPT_FL`, special files do not: 0.5), JOURNAL-014/031/033 (a deleted directory revokes its blocks, section 3), ORPHAN-* and FC-* (not directory-specific; other traces).

---

## 14. Traps (what a build written from what an option is for would miss)

1. **A multi-block directory is never indexed by the driver.** `tune2fs -O dir_index` on a volume made `^dir_index` leaves linear multi-block directories linear (HTREE-001, DIR-2302). Only a directory that is one block when it fills (the 62nd small name at 1 KiB + csum) is converted; an existing 2+ block directory needs `e2fsck -fD` (N:2430).
2. **A directory never shrinks and never loses a leaf or index entry** on unlink: empty leaves stay with one unused entry covering the block; the index keeps their keys (DIR-2100, N:2659-2707). Only e2fsck -D rebuilds.
3. **`dir_index` is cleared lazily** (`ext4_update_dx_flag`), and a stored root `hash_version` is the base one (0, 1, 2): the unsigned variants exist only in memory; a record asking for "unsigned hash" is expressed by the **superblock flag**, not the root byte.
4. **`rec_len` of `..` is 20 in hash-in-dirent directories** after the first insertion, and index nodes have one slot fewer there (0.2, section 2).
5. **`.` does not exist in an inline directory**; the first 4 bytes are the parent number, entries start at i_block+4 for 56 bytes; the xattr region (68 bytes in a 256-byte inode) appears only on demand; 9 names of 1..4 bytes is the ceiling (section 7). `mke2fs` cannot make that form.
6. **Symlink fast/slow threshold is 59 vs 60 bytes**, not 60 vs 61 (the NUL counts), and an encrypted symlink target is capped at 56 plaintext bytes to stay fast (section 10).
7. **The encryption padding flag value is 0 for PAD_4**; "padding flag 4" in a record is the padding size, the policy byte is `0x00` (FP, `fscrypt.h:15`). Ciphertext length is capped at 255, even when padding would go beyond.
8. **`FS_IOC_SET_ENCRYPTION_POLICY` needs the `encrypt` feature at mkfs time and an empty directory; it does not set the feature.** A v1 policy on a casefolded directory is refused; the casefold flag must be set first or the policy must be v2 (and the order matters for the dirhash key, FK:406).
9. **`chattr +F` needs an empty directory and the feature**; casefold folding of names longer than 255 bytes after folding silently falls back to unfolded matching, while the hash still uses the full fold (section 8.3).
10. **Newly assigned Unicode characters (after 12.1.0) are neither folded nor normalised**; a test that expects `U+1FA74` to fold needs a newer table (there is none in v7.3).
11. **The kernel does not set `dir_nlink`** (v4.13 and later) - a volume that must pass 65000 subdirectories is made with the feature; before v4.13 the driver set it and used `>= 65000`, not `> 65000`.
12. **Block placement is not first-fit**: `ext4_inode_to_goal_block` + mballoc; only lost+found/root are placed by mke2fs first-fit. Do not predict directory block numbers without running.
13. **Without a journal the lowest-numbered recently freed inode is skipped for 60 s** (IA:677-746); with a journal it is reused at once (DIR-6101, DIR-2301).
14. **A 64 KiB block directory block without csum has `rec_len 0xFFFF`**; with csum 65524 plain; mounting `bs > page size` is a kernel/config matter (`unobserved`) and is refused with `encrypt`.
15. **`ext4_symlink` target of exactly `bs` bytes is refused** (`ENAMETOOLONG`; the maximum is `bs - 1`); `user.*` xattrs cannot be set on a symlink at all, so EXT4-VAL-SYMLINK-006/008 need `trusted.*` as root.
16. **`EA inode` vs block placement at 4000 bytes depends on the block size**: 1 KiB blocks (the default of a small image) use an EA inode, 4 KiB blocks use the block (section 10).
17. **Casefold enabled at runtime leaves `s_encoding` unloaded until remount** (8.1); build the image by `mke2fs -O casefold`, or remount before touching casefolded directories.
18. **A new directory block is zeroed only if its buffer was not already uptodate** (IN:1031-1034): the slack after the entries of a block reused from a freed directory may be stale; a record that expects zeros there needs a fresh image. **Pre-v5.13 deletions leave names in the slack**; `older:ext4 driver <v5.13` for a form with stale names (DIR-014/016/017 variants).
19. **`inode` allocation for directories is hash-spread only in the root**; below the root the parent's group is preferred, so test images with several groups put top-level directories in group `hash(name) % flex-groups`.

## 15. Not followed (named so Phase 2 can observe)

- mballoc placement and preallocation of directory blocks; `ext4_ext_map_blocks` internals (see `ext4-driver-extents.md`).
- `ext4_free_inode`, `ext4_ext_truncate`, `ext4_orphan_add/del` (byte-level result of a deleted inode and of the orphan file).
- `ext4_cross_rename` (RENAME_EXCHANGE); `ext4_xattr_inode_create`; fscrypt key setup and policy derivation; `fscrypt_get_symlink`.
- v2.6.28 and v3.1 read only for `ext4_inc_count`; v2.6.28 `make_indexed_dir`, hash defaults, and filetype-less entries were not compared; `metadata_csum` directory forms before v3.12 not read.
- The block layer's refusal of `blocksize > PAGE_SIZE` and the large-folio gate.
- Mount-time directory checks in `ext4_iget` (`EXT4_INDEX_FL` without `dir_index`, casefold flag without the feature: IN:5668).
