# Reader trace: ext4 driver, mount and superblock (reader-kernel-super)

## 0. Reading guide

- Reader: linux v7.3 `fs/ext4` (reference reader). Pointers are `file:line symbol` under `linux:fs/ext4/` unless a path is given; `@v2.6.28` / `@v3.16` mark the two older tags actually read. Tags v3.1, v5.2 and every other tag: not read, so version statements copied from the inputs stay `documented` (input text) or `unobserved`.
- Marks: `[T]` traced in the code, `[D]` documented (the input states it, code not followed here), `[U]` unobserved (code does not settle it; reason given).
- Outcome words (conventions section 3): `refuse-mount` = fill_super fails (rw and ro alike unless said); `mount-ro-only` = a read-only mount succeeds, a read-write mount is refused; `forced-ro` = a read-write request is mounted read-only with success (not in the vocabulary, kept apart); `error-on-access` = ext4_error* then -EFSCORRUPTED / -EFSBADCRC to the caller, then the errors policy of section 2; `warn-continue`; `remount-ro`; `reads-as-valid`; `not-detected`.
- Switches that change results, in order of weight:
  - mount: `ro`/`rw`, `errors=`, `sb=N` (1 KiB units, default 1), `noload`, `noblock_validity`, `init_itable`, `nojournal`-style absence of `has_journal`. Volume: `s_errors`, `s_default_mount_opts`, `s_mount_opts`.
  - kernel config: `CONFIG_UNICODE` (casefold feature refused without it, even ro, super.c:3658), `CONFIG_QUOTA`+`CONFIG_QFMT_V2` (quota/project features refused rw without them, super.c:3696-3703), `CONFIG_TRANSPARENT_HUGEPAGE` (block size above PAGE_SIZE, block/bdev.c:224), `CONFIG_EXT4_USE_FOR_EXT2` / mounting through the `ext3` fs type (ext2/ext3 feature-set tests, super.c:4771-4803; default `-t ext4`: IS_EXT2_SB 0, IS_EXT3_SB false). Whether any is on in a given build: `[U]` (config not in the tree).
  - device: logical block size (a filesystem block below it is refused, block/bdev.c:170), device size (super.c:4868-4874), read-only bdev.
  - arch: `__CHAR_UNSIGNED__` (hash signedness default, super.c:5288).
  - Default build where the code settles it: block_validity on (super.c:4451, regardless of s_default_mount_opts bit 0x200); init_itable on (4419); delalloc on unless DEFM_NODELALLOC (4462).

## 1. Order of a mount (`__ext4_fill_super`, super.c:5366-5777)

Each check below is a section; the first refusal wins. Earlier row fires first on the same bytes.

| # | Step | super.c | Section |
|---|---|---|---|
| 1 | ext4_load_super: magic, log sizes, block size, re-read | 5386 / 5152-5260 | 3 |
| 2 | ext4_init_metadata_csum: csum type, superblock csum, seed | 5393 / 4702 | 4 |
| 3 | ext4_set_def_opts (s_default_mount_opts, s_errors) | 5397 / 4412 | 6 |
| 4 | ext4_inode_info_init: revision, first_ino, inode size, extra_isize | 5413 / 4582 | 5 |
| 5 | parse_apply_sb_mount_options (s_mount_opts), then command-line options | 5417-5428 / 2536 | 6 |
| 6 | ext4_check_large_folio, ext4_encoding_init, ext4_check_journal_data_mode | 5430-5440 | 3, 7 |
| 7 | ext4_check_feature_compatibility: rev 0 warning, Hurd, feature_set_ok, encrypt level | 5448 / 4738 | 7 |
| 8 | ext4_block_group_meta_init: desc size, ipg, s_mount_state | 5452 / 5303 | 8 |
| 9 | ext4_hash_info_init | 5456 / 5262 | 9 |
| 10 | ext4_handle_clustersize | 5460 / 4469 | 10 |
| 11 | ext4_check_geometry | 5464 / 4842 | 11 |
| 12 | ext4_group_desc_init: first_meta_bg, read GDT, ext4_check_descriptors | 5473 / 4921 | 12, 13 |
| 13 | stripe size | 5481 / 3615 | 16 |
| 14 | needs_recovery computed | 5524 | 18 |
| 15 | MMP (read-write only) | 5530 | 19 |
| 16 | journal load / no-journal branch | 5541-5570 | 18 |
| 17 | overhead | 5596-5611 | 15.7 |
| 18 | root inode | 5630-5642 | 20 |
| 19 | ext4_setup_super | 5652 | 17 |
| 20 | ext4_setup_system_zone (block_validity) | 5660 | 14 |
| 21 | ext4_percpu_param_init, ext4_mb_init | 5684-5693 | 15 |
| 22 | ext4_fill_flex_info (flex_bg only) | 5703 | 15 |
| 23 | ext4_register_li_request (lazy itable) | 5712 | 15 |
| 24 | ext4_init_orphan_info | 5716 | 18 |
| 25 | ext4_orphan_cleanup | 5734-5736 | 18 |
| 26 | recovery complete (needs_recovery) | 5745 | 18 |

## 2. Error primitives and the errors policy

| Primitive | What it does | Pointer |
|---|---|---|
| `ext4_msg` + return | log, caller returns -EINVAL etc.; no errors policy. Every mount refusal in sections 3-13 is of this kind unless said | [T] |
| `ext4_warning` | log only | [T] |
| `ext4_error` -> `__ext4_error` | log (ratelimited), then `ext4_handle_error(force_ro=false)` | super.c:814-838 |
| `ext4_handle_error` | sets `s_mount_state |= ERROR_FS` (703); if not errors=continue and journal and not emergency: `jbd2_journal_abort` (707); if bdev not read-only: `save_error_info` and `ext4_commit_super` (or deferred `s_sb_upd_work` when continuing with a journal) (710-726); errors=panic: `panic` (733); errors=remount-ro or continue: return when continue (738); else set `EXT4_FLAGS_EMERGENCY_RO` (748): `sb_rdonly()` stays false but writes stop (`ext4_emergency_state`) | super.c:696-749 |
| `ext4_grp_locked_error` | errors=continue: ERROR_FS in mount state, `save_error_info`, schedule sb update (1078-1087), return; otherwise `ext4_handle_error` (1090) | super.c:1049-1104 |
| `ext4_mark_group_bitmap_corrupted` | sets the group's BBITMAP/IBITMAP corrupt bit, subtracts the group's free count from the percpu counter; later reads of that bitmap return -EFSCORRUPTED | super.c:1106-1134; balloc.c:418; ialloc.c:96 |

Errors policy resolution `[T]`: `set_def_opts` maps `s_errors` 3 -> panic, 1 -> continue, every other value (0, 2, 4 and up) -> remount-ro (super.c:4444-4449); an `errors=` mount option is applied afterwards (`ext4_apply_options`, 5428) and wins. mke2fs value is a writer matter, not read here. The ERROR_FS bit reaches disk through `ext4_update_super` (6293-6294) when the sb is written; under continue with a journal the write is deferred to a workqueue.

## 3. ext4_load_super (super.c:5152-5260)

- Reads the superblock at byte `s_sb_block*1024` (default `s_sb_block` 1, 5861): first with block size `max(1024, device logical block size)` (5163, bdev.c:249-255), then, if `1024 << s_log_block_size` differs, again at the real block size, offset = remainder (5173-5178, 5236-5238). A backup is reached only by `sb=N`; a backup at offset 0 of a block >= 2 KiB needs `sb=` equal to its byte offset / 1024. [T]
- `s_magic != 0xEF53` -> "Can't find ext4 filesystem" -> refuse (5192). Re-checked after the second read: "Magic mismatch, very weird!" (5247). [T]
- `s_log_block_size > 6` -> refuse (5198); `s_log_cluster_size > 18` (`EXT4_MAX_CLUSTER_LOG_SIZE 28 - 10`) -> refuse (5205). ext4.h:335-337. [T]
- `sb_set_blocksize` (5229): size above PAGE_SIZE needs the fs type flag FS_LBS (ext4 has it, super.c:7549) and CONFIG_TRANSPARENT_HUGEPAGE (bdev.c:218-233, 237); `set_blocksize` -> `bdev_validate_blocksize`: `blk_validate_block_size` (bdev.c:166; definition not in the tree: `[U]` for its bounds, input says power of two 512 to BLK_MAX_BLOCK_SIZE) and `block_size >= bdev_logical_block_size` (bdev.c:170). Failure: "bad block size", refuse. [T partly]
- `ext4_check_large_folio` (5430, 5134): `encrypt` feature with block size > PAGE_SIZE -> -EINVAL. [T]
- Not checked here: any other field. The reserved/unused fields of section 22 are never read.

## 4. ext4_init_metadata_csum (super.c:4702-4736, called 5393, before every other sanity check except magic and block size)

- metadata_csum and gdt_csum both set: `ext4_warning` only (4707-4710). [T]
- metadata_csum and `s_checksum_type != 1` -> -EINVAL "unknown checksum algorithm" (4713; super.c:290-297). [T]
- metadata_csum and `s_checksum != crc32c(~0, sb bytes [0, offsetof s_checksum))` -> -EFSBADCRC "invalid superblock checksum" -> refuse, ro mounts included (4722-4726; 299-316). [T]
- Seed: `csum_seed` feature -> `s_checksum_seed`; else metadata_csum or ea_inode -> `crc32c(~0, s_uuid)` (4729-4734). Without these: seed unset. `s_uuid` is never tested for zero (only `super_set_uuid`, 5511, and as seed/crc16 input). [T]
- Without metadata_csum `s_checksum_type`/`s_checksum` are not read. [T]

## 5. ext4_inode_info_init (super.c:4582-4652)

- `s_rev_level == 0`: `s_inode_size` 128, `s_first_ino` 11 forced; the superblock fields are not read (4587-4589). Any other revision (1, 2, ...) takes the dynamic branch. [T]
- Dynamic: `s_first_ino < 11` -> -EINVAL (4593); no upper bound on `s_first_ino`. `s_inode_size < 128`, not a power of two, or `> block size` -> -EINVAL (4598-4606). [T] Inodes of a first_ino above `s_inodes_count` then fail per inode in `ext4_iget` (`is_special_ino`: `ino < s_first_ino && ino != 2`, ext4.h:3229-3238; inode.c:5334-5342 `__ext4_error` "illegal inode #", -EFSCORRUPTED).
- `s_inode_size > 128`: `s_want_extra_isize = sizeof(struct ext4_inode) - 128` (4625; value 32 `[D]`, struct size not read). With the `extra_isize` ro_compat feature: `s_want_extra_isize > size-128` or `s_min_extra_isize > size-128` -> -EINVAL (4631-4645; refusal exists in v7.3, the v5.5 history is `[D]`); want becomes the maximum of 32, `s_want_extra_isize`, `s_min_extra_isize` (4637, 4646). Multiples of 4 are not tested here; per inode `i_extra_isize & 3` or `128 + extra > inode size` -> `ext4_error_inode` -EFSCORRUPTED in `ext4_iget` (inode.c:5386-5398). [T]
- Feature clear: `s_want_extra_isize`, `s_min_extra_isize` not read here (want stays 32). One reader outside this function reads `s_min_extra_isize` with no feature test: `ext4_expand_extra_isize_ea` (xattr.c:2776), only on the in-inode xattr growth path, not followed further. [T / U beyond]
- `s_inode_size == 128`: no extra-field handling. [T]
- Mount option `want_extra_isize` above `inode_size - 128` -> -EINVAL (super.c:2816). [T]

## 6. Options carried by the superblock

| Source | Effect | Pointer |
|---|---|---|
| `s_default_mount_opts` bits | 0x1 debug, 0x2 bsdgroups (GRPID), 0x10 uid16 (NO_UID32), 0x60 journal data mode (0x20 data, 0x40 ordered, 0x60 writeback), 0x100 set = nobarrier, 0x400 discard, 0x800 nodelalloc. Bits 0x4 (xattr_user), 0x8 (acl), 0x200 (block_validity) are not tested: user xattrs, POSIX ACL (only if `CONFIG_EXT4_FS_POSIX_ACL`) and block_validity are set regardless. Bits 0x80, 0x1000 and above: not read | super.c:4412-4467; ext4.h:2461-2473 [T] |
| `s_errors` | section 2 | 4444 |
| `s_mount_opts[64]` | first byte 0: nothing. No NUL within 64 bytes: `strscpy_pad` -E2BIG -> mount fails (5417-5419). Option string that fails to parse or fails `ext4_check_opt_consistency`: warning "failed to parse options in superblock", whole string ignored, mount goes on (2568-2573). Success: applied before the command-line options (command line applied later, 5424-5428) | super.c:2536-2588 [T] |
| `s_def_resuid/gid` | `lo | hi << 16` read always, no feature test | ext4.h:1930-1940 [T] |

## 7. Feature compatibility (ext4_check_feature_compatibility super.c:4738-4840; ext4_feature_set_ok 3647-3705)

In order:
1. `s_rev_level == 0` and any of the three feature words non-zero -> `ext4_msg` warning "feature flags set on rev 0 fs", continue; the bits are honoured (`ext4_has_feature_*` read the words whatever the revision, ext4.h:2239-2291). 4744-4750 [T]. ext4_update_dynamic_rev (super.c:1138) raises the revision only on a later kernel-side feature set; it leaves feature words alone.
2. `s_creator_os == 1` (Hurd): HURD_COMPAT set; `64bit` -> -EINVAL "The Hurd can't support 64-bit file systems"; `ea_inode` -> -EINVAL "ea_inode feature is not supported for Hurd". No `ro` test: refused ro and rw. 4752-4769 [T]. Other `s_creator_os` values (0, 2..N) are not tested at mount; the only other readers are the inode osd layout choices (inode.c:95, 116, `s_creator_os != HURD`). [T]
3. ext2 / ext3 fs-type tests (4771-4803): only when the volume is mounted through those names; `[U]` mount type.
4. `ext4_feature_set_ok(sb, sb_rdonly)` (4810), returns 0 -> -EINVAL:
   - incompat bits outside `EXT4_FEATURE_INCOMPAT_SUPP` (FILETYPE, RECOVER, META_BG, EXTENTS, 64BIT, FLEX_BG, EA_INODE, MMP, INLINE_DATA, ENCRYPT, CASEFOLD, CSUM_SEED, LARGEDIR; ext4.h:2353-2365) -> refuse, ro too (3649-3656). Refused: COMPRESSION 0x1, JOURNAL_DEV 0x8, DIRDATA 0x1000, every other bit. [T]
   - `casefold` without CONFIG_UNICODE -> refuse, ro too (3658). [T]
   - read-only request: return 1 here, no ro_compat test at all (3665). [T]
   - read-write request: `READONLY` (0x1000) set -> `SB_RDONLY` set, return 1: a rw request is **forced-ro** and the three tests below are skipped (3668-3672). [T]
   - unknown ro_compat bits (outside SUPP: SPARSE_SUPER, LARGE_FILE, GDT_CSUM, DIR_NLINK, EXTRA_ISIZE, BTREE_DIR, HUGE_FILE, BIGALLOC, METADATA_CSUM, QUOTA, PROJECT, VERITY, ORPHAN_PRESENT; ext4.h:2366-2378) -> refuse rw (3675). Undefined/unsupported: 0x80, 0x800, 0x4000, 0x20000 and above; BTREE_DIR 0x4 is supported and logs nothing. There is no fall-back to ro: the user must ask for ro. [T]
   - `bigalloc` without `extents` -> refuse rw (3682); `bigalloc` with `s_first_data_block != 0` -> refuse rw (3688); `quota`/`project` without CONFIG_QUOTA+QFMT_V2 -> refuse rw (3696). [T]
5. DAX options: not on-disk (4813-4831), skipped. `encrypt` with `s_encryption_level != 0` -> -EINVAL (4833); the field is not read without the feature. [T]

The compat word is never tested at mount (`ext4_has_unknown_ext4_compat_features` has no caller in fs/): dir_prealloc 0x1, imagic_inodes 0x2, lazy_bg 0x40, exclude_bitmap 0x100, snapshot bits and unknown compat bits are ignored. [T by grep of fs/]
Not checked (the reader uses the bits as they are): `64bit` without `extents`; `meta_bg` together with `resize_inode` (nothing in mount compares them; online resize does, section 20); `flex_bg`, `dir_index`, `filetype`, `sparse_super`, `huge_file`, `large_file`, `dir_nlink` consistency; `s_reserved_gdt_blocks` against `resize_inode` (the reserved count is added to the group overhead whenever the group has a superblock, regardless of the feature: balloc.c:943-946).

## 8. ext4_block_group_meta_init (super.c:5303-5352)

- `s_desc_size`: with 64bit, `< 64`, `> 1024` (`EXT4_MAX_DESC_SIZE = EXT4_MIN_BLOCK_SIZE`, ext4.h:455) or not a power of two -> -EINVAL (5316-5323); without 64bit the value is replaced by 32 (5325). Group descriptors are then read at that stride (balloc.c:286-304); descriptor hi words are used when `EXT4_DESC_SIZE >= 64` (super.c:328-382), so a 64-byte table without 64bit is read as 32-byte descriptors. [T]
- `s_inodes_per_block = block size / s_inode_size`; `== 0` or `s_blocks_per_group == 0` -> "Can't find ext4 filesystem", -EINVAL (5330-5335). [T]
- `ipg < inodes per block`, `ipg > 8 * block size`, `ipg & 7`, `ipg % inodes_per_block` -> -EINVAL (5336-5343): the equal value 8*bs passes; no e2fsprogs cap (65536 minus one block of inodes) exists here. [T]
- `s_mount_state = s_state & ~EXT4_FC_REPLAY` (5347): only 0x20 is removed; ORPHAN_FS (0x4) and undefined bits stay in the state the driver writes back (section 17). [T]

## 9. ext4_hash_info_init (super.c:5262-5301)

- `s_def_hash_version > 6` -> -EINVAL "Invalid default hash set"; `== 6` -> -EINVAL "SIPHASH is not a valid default hash value"; 0..5 accepted. Checked whether or not `dir_index` is set. [T]
- With `dir_index`: `s_flags & UNSIGNED(0x2)` -> `s_hash_unsigned = 3` (tested first, so both flags set = unsigned); else if SIGNED(0x1) clear: unsigned-char arch sets 3 and (rw only) writes UNSIGNED into `es->s_flags`, signed-char arch writes SIGNED (rw only) (5283-5299; arch `[U]`). Without `dir_index` `s_flags` is not read. [T]
- Use: a new indexed directory stores `s_def_hash_version` as is (namei.c:2288-2292, no unsigned increment there); readdir of an unindexed directory adds `s_hash_unsigned` when version <= TEA (namei.c:1167-1176). [T]

## 10. ext4_handle_clustersize (super.c:4469-4522)

- `clustersize = 1024 << s_log_cluster_size`.
- bigalloc: `clustersize < block size` -> -EINVAL (4478); `s_cluster_bits = log_cluster - log_block`.
- no bigalloc: `clustersize != block size` -> -EINVAL (4487; v7.3 has no clamp, the warn-and-clamp era is `[D]` v3.2-v4.17); `s_blocks_per_group > 8 * block size` -> -EINVAL (4493). [T]
- both: `s_clusters_per_group > 8 * block size` or `& 7` -> -EINVAL (4502); `s_blocks_per_group != clusters_per_group * (clustersize / block size)` -> -EINVAL (4508); `s_cluster_ratio` set; `STD_GROUP_SIZE` flag when `bpg == clustersize << 3` (4518). [T]
- Resulting lower bounds: `bpg == 0` is refused earlier (section 8); `cpg` 0 with `bpg != 0` fails the equality; values 1-7 fail `& 7` (the v7.3 commit for that is `[D]`). Upper cap 65528 (`EXT2_MAX_BLOCKS_PER_GROUP`) is not tested: any `bpg <= 8 * block size` passes. [T]

## 11. ext4_check_geometry (super.c:4842-4919)

In order, all `ext4_msg` + -EINVAL (not the errors policy), ro and rw alike:
1. `s_reserved_gdt_blocks > block size / 4` (equal passes) 4849.
2. `generic_check_addressable(blocksize_bits, blocks_count)` fails -> "too large to mount safely", returns its error 4859 (body not read: `[U]`, sector_t width and page cache limit are config/arch).
3. `blocks_count_of_device != 0 && fs blocks > device blocks` 4869 (strict `>`; equal passes; image longer than the volume passes). Device blocks = `sb_bdev_nr_blocks` in fs block units.
4. `s_first_data_block >= blocks_count` 4880.
5. `s_first_data_block == 0 && s_log_block_size == 0 && s_cluster_ratio == 1` 4887.
6. `groups = ceil((blocks_count - s_first_data_block) / bpg)`; `groups > 2^32 - descriptors per block` 4894-4898.
7. `groups * s_inodes_per_group != s_inodes_count` (64-bit product) 4910.
Block count/ r_blocks / free blocks use the `_hi` word only when the 64bit feature is set (ext4.h:3488-3506); `s_desc_size` and hi words follow section 8. Not checked: `s_first_data_block` values other than 0/1 or 1 on blocks above 1 KiB (used as is by `ext4_group_first_block_no`, ext4.h:2740), `s_r_blocks_count` against the block count, `s_free_*` counts against anything (overwritten from descriptors, section 15). [T]

## 12. Group descriptor table: where it is and which copies are read

- `db_count = ceil(groups / descriptors per block)`; `meta_bg` and `s_first_meta_bg > db_count` -> -EINVAL (super.c:4931-4940); equal passes. [T]
- `descriptor_loc(nr)` (super.c:3576-3602): not meta_bg or `nr < s_first_meta_bg`: block `logical_sb_block + nr + 1`; else `bg = descriptors_per_block * nr`, `has_super = ext4_bg_has_super(bg)`, +1 more when block size 1024, `nr == 0` and `s_first_data_block == 0`, block = `has_super + first block of bg`. Only that one copy of each descriptor block is read at mount (the second/last-group copies of a metablock group and every backup GDT are never read); read failure -> "can't read group descriptor", error returned. [T]
- `ext4_bg_has_super` (balloc.c:858-879): group 0 -> 1; sparse_super2: group equals `s_backup_bgs[0]` or `[1]` -> 1 else 0 (each entry compared alone: order does not matter; a zero entry matches no group other than 0; `s_backup_bgs` is read only inside the sparse_super2 branch; entries are not range-checked); else group <= 1 or no sparse_super -> 1; even -> 0; odd: power of 3, 5 or 7 -> 1. [T]
- `ext4_bg_num_gdb` (balloc.c:914-925, 881-903): classic region (no meta_bg, or `group/descriptors_per_block < s_first_meta_bg`): `has_super ? (meta_bg ? s_first_meta_bg : s_gdb_count) : 0`; meta_bg region: 1 if the group is first, second or last (`first + descriptors_per_block - 1`) of its metablock group. A last metablock group shorter than `descriptors_per_block` simply never matches `last`, so no third copy is expected and absence is tested nowhere. [T]
- `ext4_num_base_meta_blocks` (balloc.c:931-951): `has_super` + (classic region: if has_super, gdb + `s_reserved_gdt_blocks`; meta region: `num_gdb_meta`). Reserved GDT blocks are not counted in the meta region. [T]
- Consequence for sparse_super2 with 0, 1 or 2 backups, clamped small group counts, packed layouts: the kernel computes nothing about clamps; it only asks `bg_has_super` per group. [T]

## 13. ext4_check_descriptors (super.c:3333-3450; failure -> "group descriptors corrupted!", -EFSCORRUPTED, refuse, 4973-4975)

Per group `i`, `gdp = ext4_get_group_desc` (descriptor `i % dpb` in table block `i / dpb`, balloc.c:286-304):
- `last_block` = `blocks_count - 1` for the last group or with flex_bg, else `first_block + bpg - 1`; `first_block` starts at `s_first_data_block` and is advanced by bpg per group only without flex_bg (3355-3359, 3444). [T]
- Block bitmap, then inode bitmap, then inode table, each in this order:
  - equals `sb_block` (the logical block holding the superblock: 1 for 1 KiB blocks, 0 for larger, or the `sb=` block) -> message; refuse rw, continue ro (3366-3372, 3388-3394, 3410-3416).
  - lies in `[sb_block + 1, sb_block + ext4_bg_num_gdb(0)]` (group 0's descriptor blocks only) -> message; refuse rw, continue ro (3373-3380 etc.).
  - bitmap `< first_block` or `> last_block` -> refuse always (3381-3386, 3403-3408); table `< first_block` or `table + itb_per_group - 1 > last_block` -> refuse always (3425-3431). `<`/`>` as written: a table whose last block is exactly `last_block` passes.
- `ext4_group_desc_csum_verify` (only with gdt_csum or metadata_csum, ext4.h:3482): mismatch -> message; rw refuse, ro continue (3433-3442). crc16 over `uuid, group, bytes 0..29, [32..desc_size) only if 64bit`; metadata_csum: crc32c(seed, group, bytes 0..29, 2 zero bytes, `[32, s_desc_size)`) low 16 bits (3270-3312) -- the checksum covers every byte up to `s_desc_size`, padding included. [T]
- Returned `first_not_zeroed` = first group without `INODE_ZEROED` (3361-3363).
- Not checked here: overlap of the three structures with each other, with reserved GDT blocks, with other groups' blocks (section 14); free counts; `bg_itable_unused`; flag values; reserved bytes (`bg_exclude_bitmap_lo/hi`, `bg_reserved`, bytes 64.. : never read, ext4.h:411-426 only declarations; the checksum alone covers them); hi words when `desc_size` is 32. [T]
- Non-flex_bg groups: the whole inode table must lie inside the group; a table that straddles into the next group is refused (rw and ro). With flex_bg the bounds are the whole volume, so a straddling table passes this test.

## 14. Block validity / system zone (super.c:5660-5667; block_validity.c:211-271)

- Runs when `BLOCK_VALIDITY` is set: default on (super.c:4451); `noblock_validity` is a mount option. [T]
- For each group: `add_system_zone(first block of group, ext4_num_base_meta_blocks)` (skipped when 0), the block bitmap (1), the inode bitmap (1), the inode table (`s_itb_per_group`) (229-248). Then, if `has_journal` and `s_journal_inum != 0`: every mapped block of that inode (`ext4_protect_reserved_inode`, 147-191; inode number `< 2` or `> s_inodes_count` -> -EINVAL; iget SPECIAL errors propagate). [T]
- `add_system_zone` returns -EFSCORRUPTED when a new range **starts inside** an existing one (block_validity.c:77-86); it compares only the start block, so detection depends on add order: a range added first that runs into a range added later is caught when the later one is added (its start lies inside), a range added later that starts before an existing one and runs into it is not. Any error -> "failed to initialize system zone", `failed_mount4a`: refuse, ro and rw (5660-5666). [T]
- Add order per group `i` (ascending): base metadata of `i`, block bitmap, inode bitmap, inode table; then the journal's blocks. So with block_validity on, a bitmap or table that starts inside the base metadata of any group (superblock copy, GDT, reserved GDT), inside another group's bitmap/table, or inside the journal's blocks refuses the mount when the later of the two is added; a table of group `g` that runs on into group `g+1` is refused when group `g+1`'s base metadata (if it has any) or one of its bitmaps/tables starts inside the run, and passes when nothing of `g+1` starts inside it. Two ranges that merely touch merge (`can_merge`, same `ino` 0). [T]
- Allocation and extent/indirect-block validation later use `ext4_sb_block_valid` (295-336): a range is invalid if `start <= s_first_data_block` (the first data block itself is invalid), wraps, ends above `blocks_count`, or intersects a zone of another inode. `ext4_mb_mark_diskspace_used` then logs `ext4_error` "Allocating blocks ... which overlap fs metadata", marks the blocks used and returns -EFSCORRUPTED (mballoc.c:4219-4236). [T]

## 15. Group descriptor values at run time

### 15.1 Counters at mount (`ext4_percpu_param_init`, super.c:1215-1246)
`s_free_blocks_count` and `s_free_inodes_count` of the in-memory superblock are overwritten with the sums of `bg_free_blocks_count` / `bg_free_inodes_count` over the descriptors (1220-1227; balloc.c:820-834 skips groups already marked bitmap-corrupt); dirs count from `bg_used_dirs_count`. Written back at the next superblock commit (rw). The on-disk superblock totals are therefore not authoritative. Hi halves only when `desc_size >= 64`. [T]

### 15.2 Block bitmap (`ext4_read_block_bitmap_nowait` balloc.c:467-568; `ext4_validate_block_bitmap` 403-454)
- Bitmap block `<= s_first_data_block` or `>= blocks_count` -> `ext4_error` "Invalid block bitmap block", group marked corrupt, -EFSCORRUPTED (484-491). [T]
- Group csum feature (gdt_csum or metadata_csum) and `BLOCK_UNINIT`: group 0 -> `ext4_error` "Block bitmap for bg 0 marked uninitialized" -EFSCORRUPTED (517-523); other groups: `ext4_init_block_bitmap` (182-234): verify the descriptor checksum (193; mismatch: both bitmaps marked corrupt, -EFSBADCRC, `ext4_error` "Failed to init block bitmap", 529); then zero the bitmap, set bits `[0, base_meta_clusters)` (superblock copy, GDT, reserved GDT of that group), set the group's own bitmap/table blocks only when they lie in that group (`ext4_block_in_group`), set padding from the group's cluster count to `8 * block size` (231). The on-disk bitmap block is not read. Without a group csum feature the UNINIT flags are ignored and the bitmap is read from disk. Whether the flag is correct is never checked against the data (no cross-check of data blocks in a UNINIT group; last group with BLOCK_UNINIT is handled the same, padding via `num_clusters_in_group`). [T]
- Read from disk: `metadata_csum` bitmap checksum failure -> `ext4_error` "bad block bitmap checksum", corrupt mark, -EFSBADCRC (424-431); `ext4_valid_block_bitmap` (348-401): **without flex_bg only**, the bits of the group's own bitmap block, inode bitmap block and every inode-table block must be inside the group and set, else `ext4_error` "invalid block bitmap" -EFSCORRUPTED (432-440); with flex_bg it returns 0 at once (360-367). Padding bits from `num_clusters_in_group` to `8*bs` must be 1 (310-324, 441-449; error "padding at end of block bitmap is not set"). All of these run on first use of the group (allocation, free, buddy build), not at mount `[U]` which groups are touched at mount (mballoc loads buddies on demand; prefetch config `[U]`). [T]
- Free-count cross-check: `ext4_mb_generate_buddy` counts free clusters in the bitmap; `!= grp->bb_free` (descriptor value, or the after-init value for UNINIT groups, mballoc.c:3472-3479) -> `ext4_grp_locked_error` "block bitmap and bg descriptor inconsistent: %u vs %u free clusters", `bb_free` replaced by the bitmap count, group marked BBITMAP_CORRUPT (mballoc.c:1313-1325). Outcome follows `errors=` (section 2): continue = ERROR_FS in mount state and goes on; remount-ro/panic via `ext4_handle_error`. The descriptor itself is not rewritten by the kernel at that point; it is rewritten when the group is later modified. [T / U which operation triggers the buddy build first]
- `UNINIT` after-init free count: `ext4_free_clusters_after_init` = clusters in group minus overhead (base meta clusters + inode-table clusters inside the group + bitmap clusters inside the group not already counted) (balloc.c:88-160, 239-245). [T]

### 15.3 Inode bitmap (`ext4_read_inode_bitmap` ialloc.c:125-219, validate 81-116)
- Bitmap block `<= s_first_data_block` or `>= blocks_count` -> `ext4_error` "Invalid inode bitmap blk", ibitmap corrupt, -EFSCORRUPTED (138-145). [T]
- Group csum feature and `INODE_UNINIT`: group 0 -> `ext4_error` "Inode bitmap for bg 0 marked uninitialized" -EFSCORRUPTED (165-172); other groups: bitmap synthesized (`(ipg+7)/8` zero bytes, bits from `ipg` to `8*bs` set), **no descriptor checksum check**, the on-disk bitmap and the inode table are not read (173-181). So a directory entry naming an inode of an UNINIT group is not refused on read (ext4_iget never tests the flag or `bg_itable_unused`: the only mention is a readahead length, inode.c:4998-4999), and allocation in that group may hand out the number. [T]
- Inode table on read (`__ext4_get_inode_loc`, inode.c:4895-4919): `ino < 2` or `> s_inodes_count` -> -EFSCORRUPTED; the group's table start `<= s_first_data_block` or `>= blocks_count` -> `ext4_error` "Invalid inode table block", -EFSCORRUPTED (policy of section 2). The table end is not range-checked here (mount-time test of section 13 does that, the system zone of section 14 covers overlaps). [T]
- Read from disk: `metadata_csum` inode-bitmap checksum failure -> `ext4_error` "Corrupt inode bitmap", -EFSBADCRC (103-111). Free inode counts and used-dir counts come from the descriptor and are not compared with the bitmap in the paths read. [T / U elsewhere]

### 15.4 Lazy inode-table initialisation (super.c:3758-3814, 3994-4122; ialloc.c:1524-1632)
- Thread request exists only for a rw mount (`!sb_rdonly`, 4083), with `INIT_INODE_TABLE` (default on, 4419) and at least one group without `INODE_ZEROED` (checked only with a group csum feature, 4005; `first_not_zeroed` from section 13). Read-only mounts never initialise. [T]
- `ext4_init_inode_table` for a group lacking `INODE_ZEROED`: if not `INODE_UNINIT`: `used_inos = ipg - bg_itable_unused`, `used_blks = ceil(used_inos / inodes_per_block)`; `used_blks < 0` or `> itb_per_group` -> `ext4_error` "Something is wrong with group", return 1; `used_blks != itb_per_group` and `used_inos + group*ipg < s_first_ino` -> `ext4_error`, return 1 (1558-1588). Return 1 removes the lazy-init job of this filesystem (3905-3908). Otherwise zero the tail blocks, set `INODE_ZEROED`, recompute the group csum (1591-1620). [T]
- Inodes beyond `ipg - bg_itable_unused` are never rejected by the read path; the field only drives readahead and the lazy thread. [T]

### 15.5 Flags, undefined bits
`bg_flags` is tested bit by bit (`desc->bg_flags & cpu_to_le16(BIT)`); clearing a defined bit is `&= ~BIT` (ialloc.c:823, 846; mballoc.c:4134), leaving undefined bits as read; the descriptor checksum is recomputed on write (`ext4_group_desc_csum_set`, super.c:3324). No code reports undefined bits. [T]

### 15.6 flex_bg bookkeeping and the flex size
- `ext4_mb_init_backend` (mballoc.c:3505-3572; its caller `ext4_mb_init`, called super.c:5688, was not read, `[U]` whether anything else in `ext4_mb_init` fails first): flex_bg set and `s_log_groups_per_flex >= 32` -> "too many log groups per flexible block group", `goto err_freebuddy`, `ext4_mb_init` fails, "failed to initialize mballoc", mount refused (5688-5693). 31 and below pass this step. [T; the exact errno of err_freebuddy is not read]
- `ext4_fill_flex_info` (super.c:3236-3268, only with flex_bg): `s_log_groups_per_flex < 1` or `> 31` -> set to 0, return 1: flex accounting off, mount continues (a value of 0 is accepted silently, "flex_bg with every group self-contained"). Otherwise per-flex totals from the descriptors. [T]
- Without flex_bg `s_log_groups_per_flex` is not consulted for refusal (the first use is `s_log_groups_per_flex` after the feature test: mballoc.c:3543). [T]
- Flex placement is nowhere assumed: bitmaps and tables are taken from each descriptor (section 13); no test that a flex run is contiguous, that consecutive groups' bitmaps are consecutive, or that tables of one flex group share a group (checked only for overlaps, section 14). [T]

### 15.7 Overhead (`__ext4_fill_super` 5596-5611; count_overhead 4194-4252; ext4_update_overhead ioctl.c:2017-2028)
- `sbi->s_overhead = s_overhead_clusters`; `> blocks_count` (compared in blocks, not clusters) -> 0; **without bigalloc it is zeroed anyway** (5605) and recomputed by `ext4_calculate_overhead` (4257): `first_data_block (in clusters)` + per group `has_super + ext4_bg_num_gdb + (has_super ? s_reserved_gdt_blocks : 0) + itb_per_group + 2` + journal (internal journal blocks, 4294-4310; `can't get journal size` if the journal inode cannot be read). So `s_overhead_clusters` is used only on bigalloc volumes; it is ignored (never validated) otherwise. [T]
- Bigalloc with stored value 0: `count_overhead` walks all descriptors (`b >= first_block && b <= last_block` tests), sets cluster bits, so metadata of several groups in one cluster is counted once (bitmap `buf`); `ext4_error` "Invalid number of block group descriptor blocks" and clamp only in this bigalloc walk (4239-4243), not for non-bigalloc. [T]
- rw mount (and after `ext4_fill_super`, 5886): `ext4_update_overhead(sb, false)` rewrites `s_overhead_clusters` in the primary and all backup superblocks when the computed value is non-zero and differs from the stored one (ioctl.c:2017-2028). Read-only mounts do not. [T]

## 16. Stripe and other mount-time derived values
- `ext4_get_stripe_size` (super.c:3615-3639): mount option stripe, else `s_raid_stripe_width`, else `s_raid_stride`, each only if `<= s_blocks_per_group`; a result `<= 1` becomes 0; with bigalloc a stripe not a multiple of the cluster ratio is disabled with a warning (5481-5488, 5359-5364). Fields are used as read; nothing refuses. [T]
- `s_kbytes_written` copied at mount (5391) and rewritten at each superblock commit (6279). [T]

## 17. State, mount counters, times (`ext4_setup_super` super.c:3131-3187; `ext4_put_super` 1290-1343)

- `s_rev_level > 1` -> "revision level too high, forcing read-only mode", return -EROFS; caller sets `SB_RDONLY` and the mount **succeeds read-only** (5652-5654); the same call in remount-to-rw makes the remount fail (6810-6812). Everything else about the volume has already been read with dynamic-revision rules (section 5). [T]
- ro mount: return before any change (3143). rw mount, an if/else chain on `s_mount_state` (= `s_state & ~0x20`): `!VALID_FS` -> warning "mounting unchecked fs"; else `ERROR_FS` -> warning "mounting fs with errors"; else `(s_max_mnt_count as signed) > 0 && s_mnt_count >= (unsigned short)s_max_mnt_count` -> warning "maximal mount count reached"; else `s_checkinterval != 0 && lastcheck + checkinterval <= now` -> warning "checktime reached" (3145-3163, lastcheck as 32-bit + hi byte via `ext4_get_tstamp`). Warnings only; the kernel never forces a check. [T]
- then: without a journal `es->s_state &= ~VALID_FS` (3164); `s_max_mnt_count == 0` -> 20 (3166-3167); `s_mnt_count += 1` as 16-bit (wraps 0xFFFF -> 0, 3168); `s_mtime = now` via the 40-bit helper `lo = low 32 bits, hi = bits 32..39` (3169; super.c:440-446: `clamp(0, 2^40-1)`); with a journal: set RECOVER, and `orphan_present` if `orphan_file` (3170-3174); `ext4_commit_super`. `s_max_mnt_count` -1 (0xFFFF) and 0 never warn. [T]
- Error info: `s_error_count != 0` at mount only arms a timer (5758-5762); `print_daily_error_info` (3713-3756) prints "error count since last fsck" and the first/last error records when that timer fires (first run 5 minutes after mount, then daily): not at mount. `%.*s` bounded by `sizeof(field)` so unterminated 32-byte function names are safe. The time of the records is `lo + (hi << 32)` with the whole hi byte (3726, 6296-6312; the 2-bit epoch is an e2fsprogs matter). First-error record is overwritten only when both `s_first_error_time` and `s_first_error_time_hi` are zero (6295). [T]
- Unmount (rw, not emergency, not aborted): clears RECOVER and `orphan_present`, `es->s_state = s_mount_state` (ORPHAN_FS was cleared in memory after the cleanup, 5736; undefined bits stay; ERROR_FS if raised), commit (1336-1343). In a no-journal rw mount the VALID_FS bit was cleared in `es->s_state` at mount (3164) but `s_mount_state` still holds the original, so unmount restores it. A crash leaves the cleared bit. [T]
- `s_state` undefined bits and 0x4 are never tested except `ORPHAN_FS` (inode.c:5449-5452, 5626) and `VALID_FS`/`ERROR_FS`; they are written back as read (1340). [T]
- Not read anywhere in fs/ext4 (grep): `s_mkfs_time`, `s_volume_name` (label ioctl only, ioctl.c:43-45, 1166), `s_last_mounted` (written once on first open, file.c:951), `s_block_group_nr` (written by online resize, resize.c:1119), `s_algorithm_usage_bitmap`, `s_prealloc_blocks`, `s_prealloc_dir_blocks`, `s_reserved_pad`, `s_snapshot_*`, `s_lpf_ino`, `s_minor_rev_level`, `s_reserved`, the `TEST_FILESYS`/snapshot `s_flags` bits (only 0x1, 0x2 read, 5284), `s_jnl_blocks`, `s_jnl_backup_type`, `s_encryption_level` (only with `encrypt`), `s_encoding`/`s_encoding_flags` (only with `casefold`: `ext4_encoding_init` returns 0 at once otherwise, super.c:4661; with `casefold` an unknown encoding -> -EINVAL 4664-4668, a missing unicode table -> -EINVAL 4671-4681), `s_mmp_block`/`s_mmp_update_interval` (only with `mmp`), `s_backup_bgs` (only with sparse_super2), `s_first_meta_bg` (only with meta_bg), `s_uuid` as an identity, `s_def_resuid/gid` as a bound, `s_r_blocks_count` as a bound (statfs/`ext4_has_free_clusters` only). [T by grep, files super.c ioctl.c file.c resize.c balloc.c mballoc.c ialloc.c inode.c]

## 18. Journal, recovery, orphans at mount

### 18.1 needs_recovery and the journal branch (super.c:5524-5570, 4981-5063, 6126-6257)
- `needs_recovery = s_last_orphan != 0 || orphan_present || RECOVER` (5524-5526): read from whichever superblock was loaded (a backup loaded with `sb=` carries its own copies of these fields). [T]
- `has_journal` and not `noload`: `ext4_load_and_init_journal`. Inside `ext4_load_journal`: `s_journal_inum != 0` and `s_journal_dev != 0` -> -EINVAL "both journal inode and journal device"; inum path `ext4_get_journal_inode` (5927): `ext4_iget(SPECIAL)` failure -> "no journal found"; `i_nlink == 0` -> -EFSCORRUPTED "journal inode is deleted"; not `S_ISREG` or encrypted -> -EFSCORRUPTED "invalid journal inode". `s_jnl_blocks` is never read. `s_journal_inum == 0` with `has_journal` falls to the external-device path (`ext4_open_dev_journal`, not followed: `[U]`). [T]
- **RECOVER clear**: `jbd2_journal_wipe(journal, !really_read_only)`; a journal whose `j_tail != 0` is cleared (rw) or ignored (read-only device) with "JBD2: Clearing/Ignoring recovery information", with **no replay** (fs/jbd2/journal.c:2493-2514). RECOVER set: read-only mount on a read-only bdev -> -EROFS refuse; otherwise `jbd2_journal_load` replays (body not read: `[U]`); ro mounts of a recoverable journal write to the device ("write access will be enabled during recovery"). After load: `es->s_state |= s_mount_state & ERROR_FS` and a journal-recorded errno sets ERROR_FS and commits (`ext4_clear_journal_err`, 6425-6463). [T]
- `has_journal` clear (or `noload`): `needs_recovery = 0` (5569), journal mount options (`journal_checksum`, `commit=`, `data=`, ...) -> -EINVAL (5553-5562), no replay, **no clearing of RECOVER**: a set `RECOVER` stays on disk and is not reported. `noload` with RECOVER on a rw mount -> refuse (5547-5551). [T]
- `needs_recovery` true after orphan cleanup: "recovery complete", `ext4_mark_recovery_complete` (6385-6418): journal flush; **read-only mount**: clears RECOVER and `orphan_present` and commits the superblock (6404-6413) unless the orphan file is non-empty (`ext4_error` "Orphan file not empty on read-only fs", -EFSCORRUPTED, mount fails, 6406-6410); a journal-less volume skips the call, so `orphan_present` without a journal stays (5569, 5745). [T]

### 18.2 Orphan file load (`ext4_init_orphan_info`, orphan.c:567-647)
Only with `orphan_file`: `ext4_iget(s_orphan_file_inum, SPECIAL)` failure -> "get orphan inode failed", refuse (583-587): range `< 2` or `> s_inodes_count` -> `__ext4_error` "illegal inode #" (inode.c:5334-5342; the policy of section 2 runs first, so errors=panic panics); `i_nlink == 0` with SPECIAL -> `ext4_error_inode` "special inode unallocated" -EFSCORRUPTED (inode.c:5449-5460). `i_size > 512 blocks` -> -EFSCORRUPTED (593-598; constant orphan.c:12). `of_blocks = i_size >> blkbits` (truncates a partial last block: not detected, 599). Each block `ext4_bread`: error -> that error; **hole** (NULL buffer) -> -EIO with no message (607-615); tail `ob_magic != 0x0b10ca04` -> `ext4_error` "bad magic" -EIO (617-622); metadata_csum: `ob_checksum != crc32c(inode csum seed, block number, data bytes)` -> `ext4_error` "bad checksum" -EIO (623-628, 528-546). Any failure fails the mount (5716-5718). Not checked: the inode is a regular file, its mode, its size multiple of the block size, `orphan_present`. [T]
`is_special_ino` also tests `s_orphan_file_inum` (and the quota inode numbers) whatever the features say, so a non-SPECIAL `ext4_iget` of that number (a directory entry naming it) is refused "illegal inode #" even when `orphan_file` is clear (ext4.h:3229-3238; inode.c:5334-5342). [T]

### 18.3 Orphan cleanup (`ext4_orphan_cleanup`, orphan.c:379-506; `ext4_orphan_get`, ialloc.c:1378-1448; called super.c:5734-5736 with `ORPHAN_FS` set in the mount state)
In order:
1. `s_last_orphan == 0` and orphan file empty (`ext4_orphan_file_empty`, 649-662: true when the feature is off) -> return. `orphan_present` alone does nothing here. (392)
2. bdev read-only -> message, return (397).
3. `!ext4_feature_set_ok(sb, 0)` -> "Skipping orphan cleanup due to unknown ROCOMPAT features", return (404). With the `readonly` feature this call sets `SB_RDONLY` and passes.
4. `s_mount_state & ERROR_FS` -> if `s_last_orphan` and not a ro mount: message, `s_last_orphan = 0` (orphan **file** untouched, nothing deleted); return (410-419). On a ro mount the list is left.
5. A ro mount is switched to rw for the cleanup (`SB_RDONLY` cleared, 421-424, restored 505): orphan cleanup runs on read-only mounts and writes. [T]
6. List: `while (s_last_orphan)`: if ERROR_FS appeared meanwhile -> `s_last_orphan = 0`, stop (460-464); `ext4_orphan_get`: `ino < s_first_ino` or `> s_inodes_count` -> bad; inode-bitmap read error -> that error; bit clear -> bad; `ext4_iget(NORMAL)` error -> `ext4_error_err` "couldn't read orphan inode" and that error; `(i_nlink && !ext4_can_truncate) || is_bad_inode` -> bad; `NEXT_ORPHAN(inode) (i_dtime) > s_inodes_count` -> bad. "bad" = `ext4_error` "bad orphan inode" + -EFSCORRUPTED (1428-1447). Any error from get: `s_last_orphan = 0`, stop (466-470): the remainder of the list is dropped, nothing else. Note the bounds: upper bound `>` (an orphan equal to `s_inodes_count` is allowed); the lower bound `s_first_ino`, not 11.
7. Orphan file: every non-zero slot -> `ext4_orphan_get`; an error skips that slot and the next is tried (476-488); entries are not range-checked other than inside `ext4_orphan_get`.
8. Each member: `i_nlink != 0` -> `ext4_truncate` ("N truncate cleaned up"), `0` -> deleted by `iput` ("N orphan inode deleted") (322-360). A duplicate number (list then slot): the first visit frees the inode, the second finds the bitmap bit clear -> "bad orphan inode". Self-loop in the chain: each freed inode's next pointer is copied by `ext4_orphan_del` (not read here, `[D]` from the input) so the head re-reads an inode already freed -> "bad orphan inode" and the list is dropped.
All errors in 6-8 are `ext4_error` since the inputs' v4.7 `[D]`; the older `ext4_warning` era is not read (v2.6.28 not read at that place). With errors=continue the mount goes on; remount-ro sets the emergency flag and the mount goes on; panic panics (section 2). [T for v7.3]
`ORPHAN_FS` on disk survives the mask (section 8), so inodes with `i_nlink == 0` and a valid mode pass `ext4_iget` from the start of the mount (inode.c:5449-5452); it is cleared in memory after the cleanup (5736) and written back without it at unmount. e2fsck is not a source here. [T]

## 19. MMP (mmp.c, whole file; super.c:5530-5534, 6815-6820)

- Called at mount only when `mmp` is set **and the mount is read-write** (5530); the other call is a remount from ro to rw (6815). A ro mount never reads `s_mmp_block`. [T]
- `ext4_multi_mount_protect(s_mmp_block)`: `mmp_block < s_first_data_block` or `>= blocks_count` -> warning "Invalid MMP block", -EINVAL (285-290): block 0 fails with 1 KiB blocks (first data block 1) and passes the range test on larger blocks; the last block (`blocks_count - 1`) and `s_first_data_block` itself pass. Then `read_mmp_block` (71-112): read error; `mmp_magic != 0x004D4D50` -> -EFSCORRUPTED; `metadata_csum` and `mmp_checksum != crc32c(seed, first 1020 bytes)` -> -EFSBADCRC; both after `ext4_warning` "Error %d while reading MMP block". The mount fails with that error; **errors= is not consulted**. Without metadata_csum the checksum is not verified (22-28), `mmp_pad1/pad2` and bytes after 1024 are never read. [T]
- Interval: `iv = s_mmp_update_interval`, floored to 5 (298); if `mmp_check_interval > iv` use the block value (305). `mmp_seq == CLEAN (0xFF4D4D50)` -> skip waiting (`wait_time` stays 0); `== FSCK (0xE24D4D50)` -> "fsck is running on the filesystem", -EBUSY; any other value (including 0xE24D4D4F = SEQ_MAX and above-MAX values other than FSCK) -> `wait_time = min(2*iv + 1, iv + 60)` seconds, re-read, changed -> -EBUSY "already active on another node", else continue (308-341). Then a random new sequence `<= SEQ_MAX` is written, a second wait of `wait_time` (0 for clean: `schedule_timeout_interruptible(0)`, return value taken as "interrupted" only when non-zero `[U]` for the exact return at 0), re-read, mismatch -> -EBUSY (343-376). `mmp_nodename`, `mmp_bdevname` are never read for a decision (printed bounded `%.*s`, 121-125); the kernel writes `mmp_nodename` from `init_utsname()->nodename` (64-byte memcpy, no terminator guarantee, 157-158) and `mmp_bdevname` via `%pg` (381). [T]
- `kmmpd` (131-251): start value `max(2 * s_mmp_update_interval, 5)` stored into the 16-bit `mmp_check_interval` with **no upper clamp** (153-155; a value of 600 for 300; for intervals >= 32768 the product wraps in the 16-bit store); sequence cycle `++seq > SEQ_MAX -> 1` (166-167); writes every `s_mmp_update_interval` s (an interval of 0: `diff < 0 * HZ` false, no sleep, 187-189); after the sleep if `diff > mmp_check_interval*HZ` re-reads and aborts with -EBUSY on a changed sequence or nodename (196-221); then `mmp_check_interval = clamp(2 * diff / HZ, 5, 300)` (229-232): the runtime value is clamped, the start value is not. Normal stop writes `SEQ_CLEAN` (238-241). [T]
- Remount to ro stops the thread (`ext4_stop_mmpd`, super.c:6873-6874) which ends with the CLEAN write: current form. Past form `@v3.16`: kmmpd stops itself on `MS_RDONLY` with `goto failed` and never writes CLEAN, leaving the sequence running (mmp.c@v3.16 kmmpd, "remounted as readonly"); in v3.16 every failure of `ext4_multi_mount_protect` returns 1 (not -EBUSY/-EINVAL) and the same checks hold. [T for v7.3 and v3.16]
- MMP block size/placement: the kernel treats `s_mmp_block` as a plain block number, reads one block, uses the first 1024 bytes (`struct mmp_struct` is 1024 bytes, `mmp_checksum` last, offset 1020, ext4.h:2810-2832; the checksum covers `[0, offsetof(mmp_checksum))`, mmp.c:11-20); bigalloc cluster allocation is not consulted. The bitmap bit for the MMP block is never read, set or tested (no allocator reservation in the files read). [T / U for allocator beyond the grep]
- Tool-side (e2fsck, e2fsprogs) halves of the MMP records: `not covered`.

## 20. Inodes the mount reads or refuses; checks other records rely on

- Read at mount: root inode 2 (`EXT4_IGET_SPECIAL`, 5630): iget error -> "get root inode failed"; then `!S_ISDIR || !i_blocks || !i_size` -> "corrupt root inode, run e2fsck", -EFSCORRUPTED (5637-5642). Journal inode and orphan-file inode (section 18); quota inodes (feature `quota`, not traced). Inodes 1 (bad blocks), 3-6, 9, 10 and every reserved number below `s_first_ino`: never read at mount; a non-SPECIAL `ext4_iget` of them is refused "illegal inode #" (inode.c:5334-5342). Inode 7 (resize) is read only by online resize (resize.c:1738, 2080); inode 1's block list is never read (the only use of `EXT4_BAD_INO` is the buddy-cache inode number, mballoc.c:3528); inode 5 only by the swap ioctl (ioctl.c:387) and by the iget branch that makes a bad inode of an unrecognised-mode inode 5 (inode.c:5660). Zeroed reserved inodes (with or without checksums) are therefore never examined. [T]
- `ext4_iget` generic checks that records depend on: extra_isize (section 5); inode checksum when metadata_csum (inode.c:5413-5420, `-EFSBADCRC`; not applied to inodes of a volume without the feature); `i_nlink == 0` rule (5449-5468); `INLINE_DATA` and `EXTENTS` both set -> error (5472-5478); size bounds (5486); **an inode with `INDEX_FL` on a volume with `metadata_csum` and without `dir_index` is refused (-EFSCORRUPTED, "Dir with htree data on filesystem without dir_index feature")**; without `metadata_csum` it is read as an ordinary directory, htree blocks treated as the linear format (5497-5504; directory code not read: `[U]` for what the linear read does with a dx root); mode dispatch (5598-5667; unknown mode -> "bogus i_mode"); casefold flag without the feature -> error (5668). The `EXTENTS_FL` choice of mapping is per inode: the `extents` feature is not consulted on the read path (feature reads: ialloc.c:1341, extents.c:3110/3137, migrate.c, inline.c:479, ioctl.c:449). [T]
- File type bytes: `ext4_dir_entry_2` (8-bit name_len at offset 6, file_type at 7) is the only dirent layout the driver uses; `get_dtype` returns `DT_UNKNOWN` when `filetype` is off or the byte is out of range (ext4.h:3030-3036); the 16-bit-name_len `ext4_dir_entry` (ext4.h:2507) is declared, not used. [T]

## 21. Remount, freeze (super.c:6529-6578, 6596-6921)

- ro -> rw (`__ext4_remount` 6757-6824): `READONLY` feature or `!ext4_feature_set_ok(sb, 0)` -> -EROFS; each group descriptor csum re-verified, failure -> -EFSBADCRC "ext4_remount: Checksum for group %u failed"; `s_last_orphan != 0` or orphan file non-empty -> -EINVAL "unprocessed orphan inode list"; journal error cleared; `s_mount_state` re-read from `s_state` (6807); `ext4_setup_super(sb, es, 0)` (an error, e.g. revision too high, fails the remount); `mmp` -> `ext4_multi_mount_protect` (section 19). On a failure the options are restored; setup_super's superblock commit has already happened. [T]
- rw -> ro: `VALID_FS` restored from `s_mount_state` when cleared, `ext4_mark_recovery_complete`, MMP thread stopped (6873). [T]
- Freeze (6529-6558): journal flushed, RECOVER cleared, `orphan_present` cleared only when the orphan file is empty, superblock committed; unfreeze sets RECOVER (and `orphan_present` with the feature) again and commits (6564-6578). A volume cleaned this way keeps `s_last_orphan` as it was. [T]

## 22. Online resize (what the mount does not check)

- The resize inode and `s_reserved_gdt_blocks` are not examined at mount. `ext4_resize_begin` (resize.c:46-96) refuses: no `CAP_SYS_RESOURCE` (-EPERM); `s_reserved_gdt_blocks != 0` without `resize_inode` -> `ext4_error` "resize_inode disabled but reserved GDT blocks non-zero", -EFSCORRUPTED (58-62); not the primary superblock (`sb=`) -> -EPERM; `ERROR_FS` -> -EPERM; `sparse_super2` -> -EOPNOTSUPP "Online resizing not supported with sparse_super2" (86-89); concurrent -> -EBUSY. [T]
- `ext4_resize_fs` (2061-2084): `resize_inode` and `meta_bg` together -> `ext4_error` "resize_inode and meta_bg enabled simultaneously", -EINVAL (2062-2066); reads inode 7 with SPECIAL; growth beyond `o_desc_blocks + s_reserved_gdt_blocks` is capped to the reserved room (2067-2077) (`s_reserved_gdt_blocks 0`: no growth past the current descriptor block, the retry/EPERM wording is `[D]`). [T partly]
- `ext4_convert_meta_bg` (1909-1988): used when growth needs meta_bg; `s_reserved_gdt_blocks != 0` -> `ext4_error` "Unexpected non-zero s_reserved_gdt_blocks", -EPERM; inode 7 quick check (`i_blocks` == one block, only the double-indirect slot set) else `ext4_error` "corrupted/inconsistent resize inode" -EINVAL; then clears `resize_inode`, sets `meta_bg`, `s_first_meta_bg = num_desc_blocks`. [T]
- Group-descriptor/superblock out of step after an interrupted tool (the resize2fs/tune2fs records): the kernel derives the group count from `s_blocks_count` and reads exactly that many descriptors (section 12); descriptors beyond are never read; a descriptor of zero fails section 13 (`bitmap < first_block`) and refuses. [T for the derivation]

## 23. Fields the reader uses without a check (pointers)

| Field(s) | Used how | Pointer |
|---|---|---|
| `s_first_ino` above `s_inodes_count` (rev 1) | lower bound only | super.c:4593 |
| `s_r_blocks_count` vs block count; `s_free_blocks_count` / `s_free_inodes_count` | no bound; counts overwritten from descriptors | ext4.h:3488-3506; super.c:1220-1227 |
| `s_blocks_count_hi`, `s_r_blocks_count_hi`, `s_free_blocks_hi` without 64bit | ignored | ext4.h:3488 |
| `s_desc_size` without 64bit | replaced by 32 | super.c:5325 |
| `s_min_extra_isize`, `s_want_extra_isize` without `extra_isize` | not read at mount; `s_min_extra_isize` read by xattr growth | super.c:4627; xattr.c:2776 |
| `s_reserved_gdt_blocks` without `resize_inode` | counted as reserved in every group with a superblock | balloc.c:943-946 |
| `s_overhead_clusters` without bigalloc | ignored, rewritten on rw mount | super.c:5605; ioctl.c:2017 |
| `s_log_groups_per_flex` 1..31 with `flex_bg` set | used for accounting only; 0 or above 31 disables it; >= 32 refuses (section 15.6) | super.c:3245; mballoc.c:3548 |
| `s_backup_bgs` without `sparse_super2` | not read | balloc.c:864 |
| `s_jnl_blocks`, `s_jnl_backup_type` | never read | grep fs/ext4 |
| `s_block_group_nr` | never read | grep fs/ext4 |
| `bg_flags` undefined bits | ignored, preserved on write | ialloc.c:823, 846 |
| `bg_exclude_bitmap_*`, `bg_reserved`, descriptor padding | never read; covered by the checksum | ext4.h:411-426 |
| backup superblocks / GDT copies | never read when mounting from the primary | section 12 |
| mmp pad bytes, `mmp_nodename`, `mmp_bdevname` | never read | mmp.c |
| `s_uuid` | seed / label for `%pU`; not tested for zero | super.c:5511 |
| `s_creator_os` (not Hurd) | only inode osd layout choices | inode.c:95, 116 |
| `s_default_hash_version` 0..5 | accepted; 3-5 are used as the new directory's version as read | super.c:5270; namei.c:2292 |

## 24. Past tags actually read

- `@v2.6.28` super.c:1985-2285 (ext4_fill_super): order is options -> rev 0 warning -> incompat refuse -> ro_compat refuse only when rw (2005-2018) -> block size `< 1024 || > 65536` (2036) -> inode size tests (2081-2088) -> `s_desc_size` rules identical to v7.3 (2093-2103) -> zero `inodes_per_group` or `inode size` -> cantfind (2106-2110) -> `bpg > 8*bs`, `ipg > 8*bs` (2122-2133; no lower bound, no `& 7`, no multiple-of-inodes-per-block test) -> addressability (2135) -> `bpg == 0` cantfind (2145) -> group count without any 2^32 or inodes-count test (2158-2164) -> descriptors read (2184) and `ext4_check_descriptors(sb)` (call at 2194; body not read) -> flex_bg info (2198). No metadata_csum, no clusters, no MMP, no `s_first_meta_bg` test in that range. Whether v2.6.28 tests `s_first_data_block` against the count: not in that range (`[U]`).
- `@v3.16` mmp.c read in full: see section 19.
- Everything else version-specific (v3.1, v4.x, v5.x, v6.x tags, the commits the inputs name) was not read: `[D]` where an input states it.

## 25. Not covered (records whose reader result the kernel code read here does not settle)

Listed in the index with the reason: e2fsck/e2fsprogs-only behaviour; directory-block, extent and indirect-block interpretation (other units); interrupted-tool states (outcome depends on the on-disk mix, not on a branch); kernel-config-dependent values.

## 26. Index: record ID -> section

Sections refer to this file. `T` = settled by the traced code; `U`/`not covered` explained after the lists.

**Group layout and descriptors**
- 12 (locating copies, has_super, meta_bg, packed): EXT4-BG-001, BG-002, BG-003, BG-004, EXT4-VAL-GROUP-005, EXT4-VAL-GROUP-006, EXT4-VAL-GROUP-007, BG-6208, BG-920, BG-921, BG-989, BG-991, BG-992.
- 13 + 14 (descriptor table positions of bitmaps and tables, overlap tests): EXT4-VAL-GROUP-008, BG-009, BG-010, BG-011, BG-012, BG-1001 (13: refused without flex_bg, passes with it; 14: refused if it overlaps another range), BG-1028 (13, 8), BG-3002 (8, 13), BG-984 (13), BG-801 (13, 23).
- 15.2-15.5 (UNINIT, flags, inode table init): EXT4-ALLOC-009, BG-015, BG-016, BG-017, BG-018, BG-650, BG-6205, BG-922 (15.2 after-init count, 15.7 overhead, 14 overlap rules).
- 15.2 (free counts vs bitmap): EXT4-ALLOC-013.
- 15.6: EXT4-BG-028.
- 7 and 22: EXT4-VAL-GROUP-005 (no mount-path comparison of meta_bg and resize_inode: 7; online resize refuses: 22).

**Geometry**
- 3, 11: EXT4-VAL-GROUP-018, EXT4-VAL-GROUP-019, GEOM-003, EXT4-VAL-GROUP-020 (15.2 padding), EXT4-VAL-GROUP-025, GEOM-087, GEOM-095, GEOM-3050, GEOM-4000 (10, 3 block-size-above-page note).
- 8, 12: EXT4-VAL-GROUP-021, EXT4-VAL-GROUP-022, GEOM-008.
- 15.7: EXT4-ALLOC-013.
- 5, 23: EXT4-GEOM-010.
- 13 and 14: EXT4-VAL-GROUP-002 (positions from each descriptor), EXT4-SPECIAL-002 (bad blocks inode never read: 20; e2fsck half not covered).

**Layout invariants**
- 10: EXT4-INV-LAYOUT-001, -002, -003, -004; LAYOUT-3800.
- 3, 10: EXT4-GRD-GROUP-031.
- 8: EXT4-GRD-GROUP-030, -007, -008, LAYOUT-5000.
- 11: EXT4-GRD-GROUP-033, -010, -011, -012, -013.
- 12: EXT4-INV-LAYOUT-014.
- 7: EXT4-VAL-GROUP-034, -016.
- not covered: EXT4-INV-LAYOUT-017 (bigalloc extent cluster alignment: extent code, not in this unit).
- 13, 14, 15.2, 15.3 (mount refusal at check_descriptors; read: inode table block range at `__ext4_get_inode_loc`; write: bitmap block range at bitmap read): EXT4-GRD-GROUP-035.
- 13, 21, 15.2-15.3: EXT4-CHK-GROUP-036 (mount: 13 ro continues / rw refuses; remount: 21; write: 15.2 for BLOCK_UNINIT, 15.3 for INODE_UNINIT).
- 15.2: EXT4-INV-LAYOUT-020, -028; 15.3: -027; 15.4: -025, -026.
- 15.7 (overhead): EXT4-INV-LAYOUT-025 (15.7: the error exists only on the bigalloc overhead walk; non-bigalloc does not reach it).
- 15.6: EXT4-INV-LAYOUT-026 (refusal is at mballoc init for >= 32 only; 32 is not the field test of the record; value 0 or above 31 only disables flex accounting).
- 22, 20: EXT4-INV-LAYOUT-027, -033, -034 (resize inode and reserved GDT: not read at mount), -035 (bad blocks inode never read: 20).

**MMP**
- 19: EXT4-MMP-001, MMP-004, MMP-005, MMP-007, MMP-009, MMP-010 (past form @v3.16), EXT4-VAL-SUPER-003, MMP-012, MMP-013, MMP-014, MMP-015, MMP-016, MMP-017, MMP-019 (a block with MMP magic that is free: the kernel only reads s_mmp_block; with the feature cleared nothing reads it), MMP-3050, MMP-3800, MMP-4000, MMP-4001, MMP-4002, MMP-4003, MMP-4004, MMP-4005, MMP-4120, MMP-7100, MMP-801, MMP-802, MMP-838, EXT4-INV-MMP-001, INV-MMP-002, INV-MMP-003, INV-MMP-004, INV-MMP-007 (the allocator never tests the MMP block: no pointer found; `[U]` beyond the files grepped).

**Resize**
- 22, 20: EXT4-RESIZE-001, RESIZE-003, RESIZE-004, RESIZE-313, RESIZE-314, RESIZE-920 (22: online resize refuses sparse_super2), RESIZE-921, RESIZE-925 (11), RESIZE-927 (22), RESIZE-951.
- not covered: a removed case and RESIZE-958 (interrupted tool: only the derivation of the group count is settled, section 22).

**Superblock fields**
- 3: a removed case.
- 5, 7: EXT4-SB-002, EXT4-VAL-SUPER-006.
- 7: a removed case, SB-008, EXT4-VAL-SUPER-008, SB-6200, SB-096, SB-097, SB-801, SB-8220, SB-3100.
- 6: EXT4-SB-025, SB-060, SB-061, SB-062, EXT4-INV-SUPERBLOCK-008, SB-018, SB-021.
- 17, 23: EXT4-VAL-SUPER-020, SB-022, SB-023, SB-024, SB-025, SB-027, SB-029, SB-030, SB-031, SB-033, SB-035, SB-036, SB-038, SB-040, SB-041, SB-046, EXT4-VAL-SUPER-016, SB-065, SB-067, SB-068, SB-069, SB-072, EXT4-VAL-SUPER-019, SB-075, SB-076, SB-078, SB-081, SB-085, SB-086, SB-087, SB-094 (16), SB-986, SB-4000, SB-805, SB-1139, SB-664, SB-6206.
- 12, 17: EXT4-BG-001, SB-091, SB-092, SB-1049, SB-920, SB-7100, SB-7101 (also 18.1).
- 9: EXT4-VAL-SUPER-015, SB-1145.
- 8, 11, 23: EXT4-VAL-SUPER-012, SB-804, SB-901, SB-7201, EXT4-SB-053 (12).
- 23, 18: EXT4-VAL-JOURNAL-004 (s_journal_dev: only the external-journal path, 18.1 `[U]` body not followed).

**State**
- 17, 18.3: a removed case, STATE-002, STATE-003, STATE-004, STATE-005, STATE-006, STATE-008, STATE-010, STATE-011, STATE-015, STATE-016, STATE-664, STATE-668, STATE-670.
- 17: a removed case (nothing in the superblock to read: no branch).
- not covered (interrupted offline tools, the kernel branch is the plain mount of the mixed state): EXT4-STATE-006, STATE-683.

**Invariants (state, orphan)**
- 18.3: EXT4-INV-STATE-001, -002, -003, -2000, -2002.
- 18.3 for the `ext4_orphan_get`/iget step only; not covered for the rest (block free path in mballoc/extents.c, extent validity at iget: other units): EXT4-INV-STATE-004, EXT4-INV-ALLOC-002.
- 18.2: EXT4-INV-STATE-005, -007, -008, -009, -011, -2003 (18.3 step 1), -8160, EXT4-INV-STATE-010 (18.1).

**Superblock invariants**
- 3: EXT4-CHK-SUPER-021.
- 17 (revision too high is a forced ro mount, `mount-ro-only` in the record reads: rw request mounts ro, not refused): EXT4-CHK-SUPER-022.
- 7: EXT4-CHK-SUPER-022, EXT4-GRD-GROUP-031, SUPERBLOCK-801.
- 5: EXT4-GRD-GROUP-031, EXT4-VAL-SUPER-011, SUPERBLOCK-4000.
- 11, 23: EXT4-INV-SUPERBLOCK-007.
- 12: EXT4-INV-SUPERBLOCK-010 (backups never read).

**Special inodes, convert**
- 20: EXT4-SPECIAL-002, SPECIAL-002, SPECIAL-003, SPECIAL-005, SPECIAL-006, EXT4-VAL-INODE-028, EXT4-VAL-EXTENT-001, EXT4-VAL-HTREE-001, CONVERT-944, CONVERT-919 (a bitmap/i_blocks mismatch is not read at mount).
- 15.2, 12: a removed case (flags), EXT4-VAL-HTREE-002 (flex size 0: 15.6), CONVERT-945 (backup layout vs sparse_super: kernel computes from the feature only, 12; the state bit: 17).
- 7, 23: EXT4-RESIZE-001 (the reserved count applies regardless of the feature: 12; the online-resize refusal: 22).
- 18.1: EXT4-VAL-JOURNAL-002, CONVERT-023, CONVERT-316, CONVERT-956.
- 4, 20: EXT4-VAL-SUPER-002 (without the feature no checksum is verified; the dirent-tail/dx_tail reading is directory code: not covered beyond that).
- not covered (directory code): EXT4-VAL-HTREE-001 (`ext4_dx_csum_verify` and the dx limit are in namei.c, not read here).
- not covered (interrupted tool state, kernel branch is a plain mount of the mixed bytes): a removed case, CONVERT-958.
- not covered (extent code): EXT4-VAL-EXTENT-009.
