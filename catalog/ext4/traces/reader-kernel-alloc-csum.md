# Reader trace: ext4 driver, bitmaps, allocation and checksums

Reader: linux `v7.3` `fs/ext4` (reference reader). Older forms: `@v2.6.28`, `@v5.2`, `@v5.9` where named. Paths are `fs/ext4/<file>:line symbol`
(source `linux`). Marks: `traced` (followed in code), `documented` (a comment or text says it), `unobserved` (code does not settle it).
Vocabulary of conventions section 3: refuse-mount, mount-ro-only, error-on-access, remount-ro, warn-continue, reads-as-valid, not-detected.
e2fsck is not traced here (checker halves of the inputs: not covered; e2fsprogs source not read).

## 0. Default build, switches and the error policy

| Switch | State in a default build | Pointer | Mark |
|---|---|---|---|
| `EXT4FS_DEBUG` | `#undef` (nothing defines it): the bitmap-reading branches of `ext4_count_free_clusters` and `ext4_count_free_inodes` are not compiled; both only sum descriptor counts | ext4.h:66-73; balloc.c:781-835; ialloc.c:1455-1497 | traced |
| `AGGRESSIVE_CHECK` | not defined (`#define AGGRESSIVE_CHECK__` with trailing underscores): no `EXT4_MB_BITMAP_MARKED_CHECK` in alloc or free, no `BUG_ON(changed != ...)` | ext4.h:57; mballoc.c:4238-4250, 6594-6606 | traced |
| `DOUBLE_CHECK` | not defined (`DOUBLE_CHECK__`): no shadow bitmap in `mb_free_blocks_double` | ext4.h:63; mballoc.c:556 | traced |
| `block_validity` | on (`set_opt(sb, BLOCK_VALIDITY)`); `noblock_validity` clears it | super.c:4450-4451 | traced (default); option parse not read: documented by the inputs |
| `noprefetch_block_bitmaps` | off: lazy-init request starts in `EXT4_LI_MODE_PREFETCH_BBITMAP`; with it, mode is itable-only | super.c:4049-4054 | traced |
| `init_itable` (`INIT_INODE_TABLE`) | default value not read | super.c:3778, 4085 | unobserved |
| `ext4_simulate_fail` (`EXT4_SIM_*`) | fault injection hooks inside the csum/IO tests; body and Kconfig gate not read | ext4.h:1987-1996; balloc.c:425; ialloc.c:104 | unobserved |
| `errors=` | from the mount option, else `s_errors`: PANIC -> `ERRORS_PANIC`, CONTINUE -> `ERRORS_CONT`, any other value (RO, 0, unknown) -> `ERRORS_RO` | super.c:4444-4449 | traced |
| `CONFIG_*` of the kernel actually used | unknown | | unobserved |

**Error response** (every "reported" below goes through one of three helpers):

| Helper | Where | continue | remount-ro (default for non-continue/panic) | panic |
|---|---|---|---|---|
| `ext4_error` -> `__ext4_error` -> `ext4_handle_error(force_ro=false)` | super.c:696-749 | sets `EXT4_ERROR_FS` in `s_mount_state` (always, any policy), saves error info, schedules sb update, returns | also `jbd2_journal_abort` if journalled, `ext4_commit_super`, then sets `EXT4_FLAGS_EMERGENCY_RO` ("Remounting filesystem read-only"); `SB_RDONLY` is not set | `panic()` unless `system_going_down()` |
| `ext4_grp_locked_error` | super.c:1049-1104 | logs, `s_mount_state |= ERROR_FS`, schedules sb update, returns | unlocks group, `ext4_handle_error`, relocks, returns | via `ext4_handle_error` |
| `ext4_std_error(sb, err)` -> `__ext4_std_error` | super.c:958-982 | same as `ext4_error` (`ext4_handle_error(false, -errno)`) | same | same |

All three return at once when `ext4_emergency_state(sb)` is already set (super.c:964, 1059). The caller's own return value is independent of the policy: it is the
`-EFSBADCRC` / `-EFSCORRUPTED` / `-EIO` that the check produced. `ext4_orphan_cleanup` is `void`: it never fails the mount (orphan.c:379). traced.
`mke2fs` setting `s_errors = continue`: not in the sources of this unit (unobserved here).

`ext4_mark_group_bitmap_corrupted` (super.c:1106-1136): sets `BBITMAP_CORRUPT` (bit 2) and/or `IBITMAP_CORRUPT` (bit 3) in `bb_state` (ext4.h:3649-3662); on the
first set it subtracts the group's `bb_free` (block) or the descriptor free-inode count (inode) from `s_freeclusters_counter` / `s_freeinodes_counter`. In-memory only;
nothing is written to the descriptor. Cleared never (until unmount). traced.

## 1. Mount: superblock checks that decide csum, geometry and bigalloc (order of `__ext4_fill_super`)

Order (super.c:5386-5473): `ext4_load_super` -> `ext4_init_metadata_csum` (5393) -> `ext4_set_def_opts` (5397) -> options -> `ext4_check_feature_compatibility` (5448) ->
`ext4_block_group_meta_init` (5452) -> `ext4_hash_info_init` -> `ext4_handle_clustersize` (5460) -> `ext4_check_geometry` (5464) -> `ext4_group_desc_init` (5473, calls
`ext4_check_descriptors`). Each failure `goto failed_mount*` (mount refused, read-only mount too, unless the row says RW only). traced.

| Check | Condition (exact) | Outcome | Pointer | Mark |
|---|---|---|---|---|
| unknown csum type | `metadata_csum` set and `es->s_checksum_type != EXT4_CRC32C_CHKSUM(1)`; with `metadata_csum` off the function returns 1 before reading the byte | `-EINVAL`, "unknown checksum algorithm", refuse-mount (RO too). Runs before the sb checksum test | super.c:290-297, 4713-4717 | traced |
| sb checksum | `metadata_csum` set and `es->s_checksum != crc32c(~0, es, offsetof(s_checksum))` | `-EFSBADCRC`, "invalid superblock checksum", refuse-mount (RO too); seed not used | super.c:299-316, 4722-4726 | traced |
| csum + gdt both | `metadata_csum` and `uninit_bg` both set | `ext4_warning` "redundant flags; please run fsck", mount goes on (warn-continue); `ext4_has_group_desc_csum` is the OR; `ext4_group_desc_csum` takes the `metadata_csum` branch first | super.c:4707-4710, 3278, ext4.h:3482 | traced |
| seed | `ext4_has_feature_csum_seed` -> `s_csum_seed = es->s_checksum_seed` (no test of `metadata_csum`); else if `metadata_csum` or `ea_inode` -> `crc32c(~0, s_uuid)`; else `s_csum_seed` stays 0 | no refusal for a stale or wrong `s_checksum_seed`; with the bit clear the field is never read | super.c:4729-4734 | traced |
| creator OS Hurd | `s_creator_os == HURD` with `64bit` or `ea_inode` | `-EINVAL` refuse-mount | super.c:4752-4769 | traced (not bitmap related; context for CSUM-029) |
| feature set | unknown incompat bit: refuse; RW mount only: unknown ro_compat refuse, `bigalloc` without `extents` refuse, `bigalloc` with `s_first_data_block != 0` refuse (`readonly` mount skips these three) | refuse-mount (RW) / mounts RO | super.c:3647-3694, 4810 | traced |
| descriptor size | `64bit`: `s_desc_size` must be a power of 2 in [64, 1024]; no `64bit`: `s_desc_size` forced to 32 whatever the field says | `-EINVAL` / none. So `bigalloc` without `64bit` mounts with 32-byte descriptors and no test ties the two | super.c:5314-5325 | traced |
| ipg | `s_inodes_per_group < inodes_per_block` or `> blocksize*8` or `& 7` or `% inodes_per_block` or `s_inodes_per_block == 0` or `s_blocks_per_group == 0` | `-EINVAL` refuse-mount. The stated minimum (one itable block of inodes) is accepted (`<`, not `<=`) | super.c:5331-5343 | traced |
| clustersize | bigalloc: `clustersize < blocksize` refuse; no bigalloc: `clustersize != blocksize` refuse and `s_blocks_per_group > blocksize*8` refuse; both: `s_clusters_per_group > blocksize*8` or `& 7` refuse; `s_blocks_per_group != clusters_per_group * (clustersize/blocksize)` refuse | `-EINVAL`. No lower bound on `s_blocks_per_group` beyond non-zero and `% 8` (through cpg); 16..255 and 8 are accepted. `s_cluster_bits = log_cluster - log_block` (bigalloc) else 0; ratio 1 allowed with bigalloc (`s_cluster_bits` 0). `STD_GROUP_SIZE` set when `s_blocks_per_group == clustersize << 3` | super.c:4469-4522 | traced |
| max cluster log | the upper bound of `s_log_cluster_size` (18) is enforced in `ext4_load_super`, not read here | | | unobserved (load_super not read) |
| geometry | blocks beyond device (`sb_bdev_nr_blocks`): refuse; `s_first_data_block >= blocks_count`: refuse; `s_first_data_block == 0 && s_log_block_size == 0 && s_cluster_ratio == 1`: refuse (1 KiB block, ratio 1); groups count > 2^32 - desc_per_block refuse; `groups_count * ipg != s_inodes_count`: refuse | `-EINVAL`. So 1 KiB bigalloc with ratio > 1 and `first_data_block` 0 passes this test; 1 KiB bigalloc ratio 1 does not | super.c:4842-4918 | traced |
| `s_overhead_clusters` | `> blocks_count` -> 0; without `bigalloc` -> 0 always; if 0 -> `ext4_calculate_overhead` | stored value used only on bigalloc and only when sane; otherwise recomputed every mount. Value is never an error | super.c:5596-5611, 4257-4315 | traced |
| overhead write-back | after mount `ext4_update_overhead(sb, false)`: skipped on emergency/RO; skipped when `s_overhead == 0` or equal to `es->s_overhead_clusters`; else `ext4_update_superblocks_fn(set_overhead)` writes primary and backups | RW mount of a volume whose stored value differs rewrites all superblocks (journalled for the primary and two backups); see 10 for the backup checksum test it reaches | super.c:5886; ioctl.c:2017-2028, 188-279 | traced |

`ext4_calculate_overhead` (super.c:4257-4315): first-data-block clusters + `count_overhead` per group (no bigalloc: `has_super + bg_num_gdb + reserved_gdt (if has_super) + itb + 2`;
bigalloc: walks every group's descriptor and counts distinct clusters) + journal blocks. Needs no bitmap. traced.

## 2. Mount: group descriptors (`ext4_check_descriptors`)

Called from `ext4_group_desc_init` (super.c:4973), after the descriptor blocks are read; a `0` return gives "group descriptors corrupted!" and `-EFSCORRUPTED` (4974-4975):
refuse-mount. traced.

Per group `i` (super.c:3352-3446): `last_block = blocks_count - 1` for the last group or with `flex_bg`, else `first_block + blocks_per_group - 1`; `first_block` advances per group only without `flex_bg`.

| Test (in this order, per field) | Condition | Outcome | Mark |
|---|---|---|---|
| block bitmap = sb block | `block_bitmap == sb_block` | message; `return 0` if mount is read-write, continue if read-only | traced (3366-3372) |
| block bitmap in the GDT | `sb_block+1 <= block_bitmap <= sb_block + ext4_bg_num_gdb(sb,0)` | same RW-only refusal | traced (3373-3380) |
| block bitmap outside group | `< first_block` or `> last_block` | message, `return 0` for RW and RO alike | traced (3381-3386) |
| inode bitmap | the same three tests | same (3387-3408) | traced |
| inode table | `== sb_block`, in GDT range: RW-only refusal; `< first_block` or `table + itb - 1 > last_block`: refuse always | | traced (3409-3431) |
| descriptor checksum | `ext4_group_desc_csum_verify`: `ext4_has_group_desc_csum` and `bg_checksum != ext4_group_desc_csum(...)`; with neither feature the verify returns 1 | message "Checksum for group %u failed"; `return 0` if RW; RO mount continues | traced (3432-3443, 3314-3322) |

Not tested here: bitmap-to-bitmap or bitmap-to-table overlap between two groups; bitmap or table landing on another group's backup superblock/GDT beyond group 0's range;
`bg_free_*_count`, `bg_itable_unused`, `bg_flags` values, `bg_used_dirs_count` bounds. traced (no code in the function reads them).
Overlap among metadata is tested separately by the system zone (section 3). RW remount re-runs only the checksum part, `-EFSBADCRC` (super.c:6768-6780). traced.

`ext4_group_desc_csum` (super.c:3270-3312):
- `metadata_csum`: `crc32c(seed, le32 group)` -> `crc32c(.., desc, offsetof(bg_checksum)=30)` -> `crc32c(.., 2 zero bytes)` -> `crc32c(.., desc+32, s_desc_size - 32)` if `s_desc_size > 32`; low 16 bits. Independent of the `64bit` flag, but `s_desc_size` is 32 without it. traced.
- `gdt_csum` only: `crc16(~0, s_uuid[16])`, `crc16(.., le32 group)`, `crc16(.., desc, 30)`, then `crc16(.., desc+32, s_desc_size-32)` only if `ext4_has_feature_64bit` and `32 < s_desc_size`. traced.
- neither feature: returns 0; verify returns 1. traced.

## 3. Mount: counters, system zone, lazy init, orphan cleanup

| Step | What it does | Outcome | Pointer | Mark |
|---|---|---|---|---|
| `ext4_percpu_param_init` | `s_freeclusters_counter` = `ext4_count_free_clusters` = sum of `bg_free_blocks_count` over groups whose `BBITMAP_CORRUPT` is clear (at mount nothing is flagged yet, `s_group_info` still NULL); writes `EXT4_C2B(sum)` into `es->s_free_blocks_count` (lo and hi, in memory); `s_freeinodes_counter` = sum of `bg_free_inodes_count`, written to `es->s_free_inodes_count`; `s_dirs_counter` = sum of `bg_used_dirs_count`. No comparison with anything, no bitmap read, no error | superblock free counts are overwritten in memory (and written back at the next sb commit: `ext4_update_super` copies the counters, super.c:6283-6290); BLOCK_UNINIT groups contribute their descriptor count, not the computed one | super.c:1215-1246, 5684; balloc.c:774-835; ialloc.c:1450-1513 | traced |
| `ext4_mb_init` -> `ext4_mb_add_groupinfo` | per group `bb_free` = `ext4_free_clusters_after_init` if `ext4_has_group_desc_csum` and `BLOCK_UNINIT`, else `bg_free_blocks_count`; `NEED_INIT` set. So the allocator's in-group count for a BLOCK_UNINIT group is computed from layout, not read from the descriptor | no error | mballoc.c:3465-3479; super.c:5688 | traced |
| `ext4_fill_flex_info` | adds descriptor `free_clusters`, `free_inodes`, `used_dirs` into `flex_groups` (read-only use by Orlov) | none | super.c:3259-3262, 5703-5710 | traced |
| system zone (`block_validity`) | after root inode and `ext4_setup_super`: `ext4_setup_system_zone` adds, per group, `[group first block, +ext4_num_base_meta_blocks)` (if non-zero), the block bitmap block, inode bitmap block, inode table (`itb_per_group`), then the journal inode's blocks (owner = journal ino) via `ext4_protect_reserved_inode`. `add_system_zone` returns `-EFSCORRUPTED` when `start_blk` falls inside an existing entry (`start_blk >= entry->start && start_blk < entry->start+count` by the rbtree walk); only the start of the new range is compared | `-EFSCORRUPTED` -> "failed to initialize system zone", `goto failed_mount4a`: refuse-mount, RO mount too (the setup is not conditional on RW). Bitmap/table ranges of unrelated groups that merely abut do not conflict; a range that starts before an existing entry and extends into it does not conflict (only the start is tested). The journal inode's blocks inside metadata: message "blocks %llu-%llu from inode overlap system zone" and the same refusal | block_validity.c:69-123, 147-191, 211-271; super.c:5660-5667 | traced |
| lazy init request | `ext4_register_li_request`: no request when emergency/RO mount, or (`noprefetch_block_bitmaps` and (`first_not_zeroed == ngroups` or `!init_itable`)). Else a request in prefetch mode is queued and the kernel thread `ext4lazyinit` started | async after the mount call returns; see 6 | super.c:4065-4122, 5712 | traced |
| `ext4_init_orphan_info` | with `orphan_file`: for each block of the orphan file inode, magic != `EXT4_ORPHAN_BLOCK_MAGIC` -> `ext4_error` "bad magic" -> `-EIO`; `ext4_orphan_file_block_csum_verify` fails (only if `metadata_csum`; seed = the orphan inode's `i_csum_seed`, i.e. seed + inode number + generation) -> `ext4_error` "bad checksum" -> `-EIO` | refuse-mount (`failed_mount8`), also read-only. Runs before orphan cleanup | orphan.c:528-546, 567-647; super.c:5716 | traced |
| `ext4_orphan_cleanup` | called on every mount (RO included) at super.c:5735 with `s_mount_state |= ORPHAN_FS`. Returns at once if no `s_last_orphan` and orphan file empty; if `bdev_read_only`; if `!ext4_feature_set_ok(sb,0)`; if `s_mount_state & EXT4_ERROR_FS` (the on-disk `s_state` error bit read at mount, or set by an earlier error in this mount): with RW mount and a list, it zeroes `s_last_orphan` ("Errors on filesystem, clearing orphan list"). Else clears `SB_RDONLY` for the duration ("orphan cleanup on readonly fs"). Chain: `ext4_orphan_get(s_last_orphan)`; `IS_ERR` -> `s_last_orphan = 0`, break (rest of chain dropped); each loop turn also tests `EXT4_ERROR_FS` again (an `ext4_error` in the previous orphan, any policy, sets it: the rest of the chain is dropped). Orphan file entries: `ext4_orphan_get`; `IS_ERR` -> continue to next entry (no `ERROR_FS` test). `ext4_process_orphan`: `i_nlink` -> `truncate_inode_pages` + `ext4_truncate` (frees blocks via `ext4_free_blocks`); `i_nlink == 0` -> `iput` deletes (frees blocks and `ext4_free_inode`) | mount succeeds in every case; volume may be in emergency RO afterwards (`errors=remount-ro`) | orphan.c:322-506 | traced |

## 4. Block bitmap: load and validation (`ext4_read_block_bitmap_nowait` / `ext4_wait_block_bitmap` / `ext4_validate_block_bitmap`)

Entry points that reach it (all go through `ext4_read_block_bitmap` or the `_nowait` + `ext4_wait_block_bitmap` pair): see section 12. In order, for one group:

| # | Where | Condition (exact) | Outcome | Mark |
|---|---|---|---|---|
| 1 | `ext4_read_block_bitmap_nowait` balloc.c:480-491 | `ext4_get_group_desc` NULL (group >= count / descriptor not loaded) | `ERR_PTR(-EFSCORRUPTED)` after `ext4_error` inside the getter | traced |
| 2 | balloc.c:483-491 | `bitmap_blk <= s_first_data_block` or `bitmap_blk >= blocks_count` | `ext4_error` "Invalid block bitmap block", `BBITMAP_CORRUPT`, `-EFSCORRUPTED`. Note `<=`: a bitmap at `s_first_data_block` is refused; and this test is the only bound on the bitmap block on this path (mount already bound it to the group) | traced |
| 3 | balloc.c:506-513 | `bitmap_uptodate(bh)` already: skip to 8 (verify) | | traced |
| 4 | balloc.c:515-539 | `ext4_has_group_desc_csum` and `bg_flags & BLOCK_UNINIT`: group 0 -> `ext4_error` "Block bitmap for bg 0 marked uninitialized", `-EFSCORRUPTED`, nothing flagged corrupt. Other groups -> `ext4_init_block_bitmap` (5) then `set_bitmap_uptodate/uptodate/verified`: the on-disk block is never read; no checksum, flex_bg, padding or location test is applied to it | | traced |
| 5 | `ext4_init_block_bitmap` balloc.c:182-234 | (a) `ext4_group_desc_csum_verify` fails -> flags both `BBITMAP_CORRUPT|IBITMAP_CORRUPT`, `-EFSBADCRC`, then `ext4_error` "Failed to init block bitmap for group %u" at the caller. (b) `memset 0`; `bit_max = ext4_num_base_meta_clusters`; `(bit_max >> 3) >= bh->b_size` -> `-EFSCORRUPTED`. (c) set bits `[0,bit_max)`; set own block-bitmap bit, own inode-bitmap bit, own inode-table blocks **only if each lies in this group** (`ext4_block_in_group`, via `s_blocks_per_group` or the std-group-size shift); (d) `ext4_mark_bitmap_end(num_clusters_in_group, blocksize*8)`: bits from the group's cluster count (last group: `ceil((blocks_count - group_first_block)/ratio)`) to the end of the block set. So other groups' bitmaps/tables hosted here are NOT set; the last group works; bigalloc counts clusters | traced |
| 6 | balloc.c:540-559 | not UNINIT: if `buffer_uptodate` -> verify; else submit read (`ext4_read_bh_nowait`) and return the bh; I/O completion in 7 | | traced |
| 7 | `ext4_wait_block_bitmap` balloc.c:571-596 | `!buffer_new` -> 0 (no wait, already verified path). Else wait; `!buffer_uptodate` -> `ext4_error_err(EIO)` "Cannot read block bitmap", `BBITMAP_CORRUPT`, `-EIO`. Else clear `buffer_new` and call 8 | traced |
| 8 | `ext4_validate_block_bitmap` balloc.c:403-454 | `s_mount_state & EXT4_FC_REPLAY` -> 0. `buffer_verified` -> 0. group `BBITMAP_CORRUPT` already set (or `grp` NULL) -> `-EFSCORRUPTED` with **no new message**. Then under the group lock: (i) checksum | traced |
| 8i | balloc.c:424-431 | `!ext4_block_bitmap_csum_verify` (or simulated fail) | `ext4_error` "bg %u: bad block bitmap checksum", `BBITMAP_CORRUPT`, `-EFSBADCRC` | traced |
| 8ii | balloc.c:432-440 -> `ext4_valid_block_bitmap` 348-401 | skipped entirely (`return 0`) when `flex_bg`. Else: block-bitmap block offset `blk - group_first`: `offset < 0` or `B2C(offset) >= clusters_per_group` or its bit clear -> returns blk; same for inode bitmap; inode table: `offset < 0`, `B2C(offset) >= cpg`, `B2C(offset+itb-1) >= cpg`, or any clear bit in `[B2C(offset), B2C(offset+itb-1)]` -> returns blk | `ext4_error` "bg %u: block %llu: invalid block bitmap", `BBITMAP_CORRUPT`, `-EFSCORRUPTED` | traced |
| 8iii | balloc.c:441-449 -> `ext4_valid_block_bitmap_padding` 310-324 | `offset = num_clusters_in_group`; if `blocksize*8 <= offset` -> 0 (no padding region); else `ext4_find_next_zero_bit(bitmap, blocksize*8, offset) < blocksize*8` -> the zero bit number | `ext4_error` "padding at end of block bitmap is not set", `BBITMAP_CORRUPT`, `-EFSCORRUPTED`. Last group: `offset` is its real cluster count | traced |
| 8iv | balloc.c:450 | all pass: `set_buffer_verified` (never re-checked until the buffer is dropped) | traced |

Not checked on this path: that bits of other groups' metadata hosted in the group are set (flex_bg); that bitmap bits for blocks of files, the journal, or extent/indirect blocks are set; that `bg_free_blocks_count` matches (that is the buddy build, section 6); the checksum of a BLOCK_UNINIT group's bitmap field. traced.

Checksum (bitmap.c:61-82): `sz = clusters_per_group / 8` bytes of the bitmap; `provided = bg_block_bitmap_csum_lo`; `calculated = crc32c(s_csum_seed, bitmap, sz)`; if `s_desc_size >= 58`
(`offsetof(bg_block_bitmap_csum_hi)+2`, ext4.h:432-434) `provided |= csum_hi << 16` and compares 32 bits, else compares `calculated & 0xFFFF`. `!metadata_csum` returns 1 (no check, a stale field is not
looked at). With `s_desc_size` 32 (no `64bit`) 16 bits; with `64bit` (>= 64) 32 bits. traced.

## 5. Inode bitmap: load and validation (`ext4_read_inode_bitmap`, ialloc.c:124-219)

| # | Condition | Outcome | Mark |
|---|---|---|---|
| 1 | descriptor NULL | `ERR_PTR(-EFSCORRUPTED)` | traced |
| 2 | `bitmap_blk <= s_first_data_block` or `>= blocks_count` | `ext4_error` "Invalid inode bitmap blk", `IBITMAP_CORRUPT`, `-EFSCORRUPTED` | traced (138-145) |
| 3 | `bitmap_uptodate`: go to verify | | traced |
| 4 | `ext4_has_group_desc_csum` and `INODE_UNINIT`: group 0 -> `ext4_error` "Inode bitmap for bg 0 marked uninitialized", `-EFSCORRUPTED` (not flagged corrupt). Else `memset(b_data, 0, (ipg+7)/8)` then `ext4_mark_bitmap_end(ipg, blocksize*8)` (bits `[ipg, blocksize*8)` set), uptodate+verified. The block is not read; **the descriptor checksum is not verified here** (unlike the block-bitmap UNINIT path); the descriptor's free-inode count is not consulted | traced (163-182) |
| 5 | not uptodate: `ext4_read_bh` (synchronous); `!uptodate` -> `ext4_error_err(EIO)` "Cannot read inode bitmap", `IBITMAP_CORRUPT`, `-EIO` | traced (198-209) |
| 6 | `ext4_validate_inode_bitmap` (81-116): FC_REPLAY -> 0; `buffer_verified` -> 0; group `IBITMAP_CORRUPT` (or NULL) -> `-EFSCORRUPTED` silently; else `!ext4_inode_bitmap_csum_verify` -> `ext4_error` "Corrupt inode bitmap - block_group", `IBITMAP_CORRUPT`, `-EFSBADCRC`; else `set_buffer_verified` | traced |

Inode bitmap checksum (bitmap.c:19-41): `sz = inodes_per_group / 8`; `provided = bg_inode_bitmap_csum_lo`; `calculated = crc32c(s_csum_seed, bitmap, sz)`; `s_desc_size >= 60`
(ext4.h:429-431) adds `csum_hi << 16`, else `calculated & 0xFFFF`; `!metadata_csum` returns 1. traced.

Not checked: the tail bits `[ipg, blocksize*8)` of an on-disk inode bitmap (no padding test, unlike the block bitmap); bit population against `bg_free_inodes_count`, `bg_used_dirs_count`, `bg_itable_unused`;
reserved-inode bits (tested only by the allocator, section 8). traced.

## 6. Buddy cache build and group loading (mballoc.c), including the lazy-init thread

| Where | Condition | Outcome | Mark |
|---|---|---|---|
| `ext4_mb_load_buddy_gfp` 1675 | `NEED_INIT` -> `ext4_mb_init_group` -> `ext4_mb_init_cache` (1373) -> `ext4_read_block_bitmap_nowait` + `ext4_wait_block_bitmap` for every group on the folio (4. above); a load error returns to the caller | the error is the one from section 4 (`-EFSBADCRC`, `-EFSCORRUPTED`, `-EIO`) | traced |
| `ext4_mb_init_cache` 1450-1463 | groups whose bh `!buffer_verified` are skipped ("Skip faulty bitmaps") and **`err = 0` is assigned after the skip test**; so with several groups per folio (blocksize < page, e.g. 1 KiB blocks) a failed group's error is cleared if a later group on the folio verifies; with one group per folio (4 KiB block on 4 KiB page: `groups_per_folio = DIV_ROUND_UP(blocks_per_folio,2) = 1`) the error stays. The failed group's buddy is never generated and keeps `NEED_INIT`; the group is already flagged corrupt | | traced |
| `ext4_mb_generate_buddy` 1281-1334 | `free` (clear bits in `[0, clusters_per_group)` of the in-core bitmap = on-disk bitmap plus in-memory preallocations) `!= grp->bb_free` | `ext4_grp_locked_error` "block bitmap and bg descriptor inconsistent: %u vs %u free clusters"; `bb_free = free`; `BBITMAP_CORRUPT` (the allocator skips the group). Runs once per group per mount at first buddy build (BLOCK_UNINIT group: `bb_free` from `ext4_free_clusters_after_init`, bitmap synthesized: consistent by construction, unless the descriptor's own geometry gives a different overhead in the two calculations) | traced |
| `ext4_mb_good_group` 2708 | `grp` NULL or `BBITMAP_CORRUPT` -> false; `bb_free == 0` -> false; `bb_fragments == 0` -> false | group skipped | traced |
| `ext4_mb_good_group_nolock` 2777 | `bb_free == 0` -> skip without load; `cr < ANY_FREE && free < goal len` skip; `BBITMAP_CORRUPT` skip. If `NEED_INIT`: for the cheap criteria (`!ext4_mb_cr_expensive`), non-first-in-flexgroup, non-BLOCK_UNINIT groups return 0 **without loading**; otherwise `ext4_mb_init_group`; a negative return is remembered in `ac->ac_first_err` (2973) and the group skipped | allocation fails with that error only if nothing was found (`out:` 3108); otherwise the allocation succeeds from another group | traced |
| `ext4_mb_simple_scan_group` 2524 / `complex_scan_group` 2575-2624 | buddy counter non-zero but no zero bit found; bitmap has no free bit though `bb_free > 0`; extent longer than remaining `free` | `BBITMAP_CORRUPT` + `ext4_grp_locked_error` ("%d free clusters of order %d. But found 0", "%d free clusters as per group info. But bitmap says 0", "...But got %d blocks"); scan of that group stops | traced |
| lazy-init thread, prefetch mode (`ext4_run_li_request` 3770-3785) | RW mount only (`ext4_register_li_request` returns on RO/emergency). `ext4_mb_prefetch(sb, group, nr=s_mb_prefetch)` reads (`_nowait`, `ignore_locked`) the bitmap of each group with `NEED_INIT`, not yet tried (`TEST_AND_SET_READ`), and descriptor `ext4_free_group_clusters > 0` (the descriptor count, also for BLOCK_UNINIT: such a group is "read" = synthesized, with the csum test of section 4 step 5); `ext4_mb_prefetch_fini(next_group, nr)` walks the same batch downward and calls `ext4_mb_init_group`; **a non-zero return `break`s the batch** (the lower groups of that batch are not initialised by this pass); return value is dropped, `lr_next_group` already advanced: the thread continues with the next batch. When the whole range is done it switches to itable mode if `first_not_zeroed != ngroups`, RW, `init_itable` | validation errors are reported by the section 4 code (`ext4_error`, policy applies) from the kthread, after the mount call returned | traced |
| lazy init, itable mode (`ext4_init_inode_table` ialloc.c:1523-1632) | skips groups with `INODE_ZEROED` (1543). If not `INODE_UNINIT`: `used_inos = ipg - itable_unused`, `used_blks = ceil(used_inos / inodes_per_block)`; `used_blks > itb_per_group` -> `ext4_error` "Something is wrong with group %u: used itable blocks" -> ret 1; `used_blks != itb && used_inos(+group*ipg) < first_ino` -> `ext4_error` "itable unused count" -> ret 1 (request removed). Reads `INODE_UNINIT` and `bg_itable_unused` **without testing `ext4_has_group_desc_csum`**. `first_not_zeroed` (the first group without `INODE_ZEROED`) is computed in `ext4_check_descriptors` (3361-3363) with no csum-feature test; `ext4_has_uninit_itable` (4000-4018, returns ngroups without a csum feature) is defined but its caller was not found in the code read | sets `INODE_ZEROED`, rewrites descriptor csum (no-op without a csum feature) | traced; caller of `ext4_has_uninit_itable`: unobserved |
| `ext4_mb_mark_context` 4089-4190 | reads (validates) the bitmap, then under the group lock: `ext4_has_group_desc_csum` and `BLOCK_UNINIT` -> clear flag and set `bg_free_blocks_count = ext4_free_clusters_after_init`; sets or clears bits **with no check of the previous bit value** (the `MARKED_CHECK` flag only in `AGGRESSIVE_CHECK`/fast-commit); adds or subtracts `len` (or `changed`) from `bg_free_blocks_count`; recomputes bitmap and descriptor csums | | traced |

## 7. Block allocation and free paths

| Operation | Check (exact) | Outcome | Pointer | Mark |
|---|---|---|---|---|
| allocate: range validity | `ext4_mb_mark_diskspace_used`: `!ext4_inode_block_valid(inode, block, len)` where `ext4_sb_block_valid`: `start_blk <= s_first_data_block` or overflow or `start+count > blocks_count` -> invalid; else, if `s_system_blks` exists, an overlap with an entry is invalid unless `entry->ino == inode->i_ino` (journal inode's own range) | `ext4_error` "Allocating blocks %llu-%llu which overlap fs metadata"; `ext4_mb_mark_context(set)` anyway (bits set and counts reduced: the range leaks); returns `-EFSCORRUPTED`. With `noblock_validity` `s_system_blks` is NULL: only the bounds test applies | mballoc.c:4197-4236; block_validity.c:295-347 | traced |
| allocate onto a cluster whose bit is clear but is not in the system zone (data, extent-tree, indirect block of a file) | only the bitmap decides (the buddy is built from the clear bits); no owner check | silent double allocation; later free finds the first owner's free (below) | mballoc.c:4219-4254 | traced |
| allocate: group choice | section 6 (`good_group*`, `first_err`) | skip corrupt groups | | traced |
| free: validity | `ext4_free_blocks` 6716-6721: `!ext4_inode_block_valid` -> `ext4_error` "Freeing blocks not in datazone", return (no error code, `void`); `ext4_mb_clear_bb` 6549-6555: `ext4_error` "Freeing blocks in system zone" -> `error_out` | policy applies; blocks not freed | mballoc.c:6692-6721, 6531-6555 | traced |
| free: group already `BBITMAP_CORRUPT` | `ext4_mb_clear_bb` 6562-6564 | `return` silently (no message, no error), blocks not freed. `mb_free_blocks` 2014: same silent return | mballoc.c:6562-6564, 2014-2015 | traced |
| free: buddy load | `ext4_mb_load_buddy_gfp` fails (first load of the group: section 4 errors) | `goto error_out` -> `ext4_std_error(sb, err)` (policy applies); nothing freed | mballoc.c:6581-6584, 6679-6680 | traced |
| free: clear bits | `ext4_mb_mark_context(false)` clears the on-disk bitmap bits and adds `count_clusters` to `bg_free_blocks_count`, **unconditionally** (no test that the bits were set) | an already-clear bit is cleared again and the descriptor count still grows | mballoc.c:6597-6606, 4152-4156 | traced |
| free, no journal handle, or `data=writeback` and not metadata: `ext4_handle_valid(handle) && (METADATA flag || !ext4_should_writeback_data)` false | branch 6631-6652: `mb_free_blocks(inode, &e4b, bit, count)` at once on the in-core (buddy) bitmap: `mb_test_and_clear_bits` returns a bit number != -1 when some bit was already clear -> `BBITMAP_CORRUPT`, `ext4_grp_locked_error` "freeing already freed block (bit %u); block bitmap corrupt.", return without updating `bb_free` | policy applies (group-locked error) | mballoc.c:2025-2051 | traced |
| free, journalled (`data=ordered`/`journal`, or metadata blocks): branch 6614-6630 | `ext4_mb_free_metadata`: only the to-be-freed rbtree is tested: a cluster inside an entry -> `ext4_grp_locked_error` "Block already on to-be-freed list", new entry dropped. The in-core bitmap bit is **not** tested now. At journal commit `ext4_free_data_in_buddy` (3974-4014) calls `mb_free_blocks(NULL, ...)`: the bit-already-clear test (above) is applied then, on the buddy copy of the bitmap (which was built from the on-disk bits at first load), and its error is reported from the commit callback context | mballoc.c:6434-6506, 3974-4014 | traced |
| `ext4_mb_regular_allocator` exit | see 6 | | | traced |

`mb_free_blocks` reports with `ext4_grp_locked_error` (ERRORS_CONT: continue; else group unlock, `ext4_handle_error`, relock). The commit-time report uses the same helper. traced.

## 8. Inode allocation, free, orphan lookup, `iget`

| Where | Check (exact) | Outcome | Pointer | Mark |
|---|---|---|---|---|
| `__ext4_new_inode` group loop | per group: `ext4_free_inodes_count == 0` -> next group (no load); `IBITMAP_CORRUPT` -> next; `ext4_read_inode_bitmap` IS_ERR (any error of section 5) -> next group (the error is not returned); all groups fail -> `-ENOSPC` | corrupt group silently skipped after the first report | ialloc.c:1043-1131 | traced |
| reserved inode cleared | `group == 0 && (ino + 1) < EXT4_FIRST_INO(sb)` for the first clear bit found by `find_inode_bit` (searches `[ino_goal, ipg)` for a zero bit; `EXT4_FIRST_INO` = `s_first_ino`, or 11 for rev 0) | `ext4_error` "reserved inode found cleared - inode=%lu", `IBITMAP_CORRUPT`, next group. Only the **first** clear bit is tested, and only on allocation | ialloc.c:1081-1087, 727-759 | traced |
| doubly allocated | `insert_inode_locked(inode) < 0` (inode number already in the inode cache, bitmap said free) | `ext4_error` "failed to insert inode %llu: doubly allocated?", `IBITMAP_CORRUPT`, `-EIO` returned to the caller | ialloc.c:1282-1293 | traced |
| in-use inode with clear bit, not cached | not detected: the number is given out, the on-disk record is overwritten | none | ialloc.c:1077-1124 | traced |
| `find_inode_bit` | with no journal (`s_journal == NULL`) prefers inodes not recently deleted (`dtime` within 60 s, +300 s if the block is dirty); a set bit is simply skipped | none | ialloc.c:677-759 | traced |
| `ext4_free_inode` | `ino < EXT4_FIRST_INO` or `ino > s_inodes_count` -> `ext4_error` "reserved or nonexistent inode"; load of inode bitmap IS_ERR -> `fatal = err` -> `ext4_std_error`; group `IBITMAP_CORRUPT` -> `-EFSCORRUPTED` -> `ext4_std_error`; `ext4_test_and_clear_bit` returns 0 (bit already clear) -> skip counter and checksum updates, `ext4_error` "bit already cleared for inode %lu", `IBITMAP_CORRUPT` | policy applies; descriptor free count not changed in the already-clear case | ialloc.c:237-364 | traced |
| `ext4_orphan_get` | in order: `ino < EXT4_FIRST_INO` or `> s_inodes_count` -> bad_orphan; `ext4_read_inode_bitmap` IS_ERR -> return that error (its own `ext4_error` from section 5); bit clear -> bad_orphan; `ext4_iget(NORMAL)` error -> `ext4_error_err` "couldn't read orphan inode"; `(i_nlink && !ext4_can_truncate) || is_bad_inode` -> bad_orphan; `NEXT_ORPHAN(inode) > s_inodes_count` -> bad_orphan. bad_orphan: `ext4_error` "bad orphan inode %lu", `-EFSCORRUPTED` (if the inode was loaded and `i_nlink == 0`, `i_blocks` is zeroed first so no blocks are freed) | cleanup consequence in section 3 | ialloc.c:1378-1448 | traced |
| `ext4_mark_inode_used` (fast commit replay) | `ino < FIRST_INO` or `> max` -> `-EFSCORRUPTED`; bitmap error propagated; bit already set -> ok | | ialloc.c:761-874 | traced (not a normal mount path) |
| `iget` | `ino < EXT4_ROOT_INO`, `> s_inodes_count`, or special ino without `EXT4_IGET_SPECIAL` -> `ext4_error` "illegal inode #", `-EFSCORRUPTED`. Inode-table block bound: `block <= s_first_data_block` or `>= blocks_count` -> `ext4_error` "Invalid inode table block", `-EFSCORRUPTED`. No test of the inode bitmap, `bg_itable_unused`, `bg_free_inodes_count`, or `INODE_UNINIT` | a directory entry naming an inode whose bit is clear or whose slot is above the unused mark is followed like any other | inode.c:5334-5343, 4895-4918 | traced |
| write-back peek at the inode bitmap | `__ext4_get_inode_loc(.., inode != NULL)` (write-out path, not `iget`, which uses `__ext4_get_inode_loc_noinmem`): if the inode block is not uptodate, the inode has no in-inode xattr state, and the inode bitmap buffer is already uptodate in cache, bits of the other inodes in the same itable block are read (`ext4_test_bit`); all clear -> the block read is skipped and zero-filled. Uses the bitmap buffer unvalidated. Also reads `bg_itable_unused` (if `ext4_has_group_desc_csum`) for readahead length | none | inode.c:4939-4978, 4986-5005 | traced |

## 9. Inode checksum at `iget` (`ext4_iget`, inode.c:5372-5420)

Order inside one load: (1) `__ext4_get_inode_loc_noinmem` read (EIO -> that error); (2) if `s_inode_size > 128`: `i_extra_isize`: `128 + extra > s_inode_size` or `extra & 3` -> `ext4_error_inode` "bad extra_isize", `-EFSCORRUPTED` -- **this fires before the checksum test**; (3) if `metadata_csum`: `i_csum_seed = crc32c(crc32c(s_csum_seed, le32 ino), le32 i_generation-from-raw)`; (4) `!ext4_inode_csum_verify` (or simulated) and not FC_REPLAY -> `ext4_error_inode_err(EFSBADCRC)` "iget: checksum invalid", `-EFSBADCRC`, inode not instantiated.

`ext4_inode_csum_verify` (inode.c:90-109): returns 1 (no check) if `s_creator_os != EXT4_OS_LINUX` **or** `!metadata_csum`. Else `provided = i_checksum_lo`; `calculated = ext4_inode_csum` over: raw[0, 124), 2 zero bytes, raw[126, 128), and if `s_inode_size > 128`: raw[128, 130) (up to `i_checksum_hi` offset 130), then if `EXT4_FITS_IN_INODE(raw, ei, i_checksum_hi)` (i.e. `130 + 2 <= 128 + i_extra_isize`, `i_extra_isize >= 4`) 2 zero bytes and `offset += 2`, then the rest to `s_inode_size`. `provided |= hi << 16` only when `s_inode_size > 128 && FITS`; else only the low 16 bits are compared (`calculated &= 0xFFFF`). With 128-byte inodes: bytes 128.. do not exist. traced.

The error then goes through `ext4_error_inode_err` -> `ext4_handle_error`: continue/remount-ro/panic as in section 0; the caller gets `-EFSBADCRC`; mount-time callers (`ext4_iget` of root, journal inode, orphan file inode, quota files, orphan inodes) fail or skip as in sections 1-3. traced (`__ext4_error_inode` body not read: unobserved for its exact ratelimit behaviour).

## 10. Checksum helpers: seed, algorithm, backup superblock

| Item | Trace | Mark |
|---|---|---|
| Seed | `s_csum_seed` set once at mount (section 1). Per-inode seed `i_csum_seed` = seed -> inode number -> `i_generation` (both iget and `__ext4_new_inode`, ialloc.c:1297-1304). Group descriptor and bitmap checksums use the volume seed; sb checksum uses `~0`; orphan-file blocks use the orphan inode's `i_csum_seed`; xattr block hash starts from the seed and the block number (xattr.c:138, not otherwise read); extent/dirent checksums use `i_csum_seed` (extents.c:54, namei.c:352,451, only pointers read) | traced / pointers only for xattr, extents, dir |
| `crc32c` | `ext4_chksum(seed, data, len)`: `crc32c` of the shash (helper body not read) | pointer only |
| `crc16` | gdt_csum only (section 2) | traced |
| UUID change | the driver reads `s_uuid` once at mount for the seed when `csum_seed` is off (4733). Without a remount nothing recomputes; the ioctl `FS_IOC_SETFSUUID` path is outside this unit | traced (mount side) |
| Backup superblocks | not read at mount (the mount reads `s_sb_block`, default 1, `ext4_load_super`). Written by `ext4_update_superblocks_fn` (labels, UUID, the tune ioctl, **and `ext4_update_overhead` at a RW mount**, section 1): for each backup group `ext4_update_backup_sb`: `metadata_csum` and `es->s_checksum != crc32c(~0, es, offsetof(s_checksum))` -> `ext4_msg` "Invalid checksum for backup superblock %llu", `goto out_bh` with `err == 0` (the function returns `1`, `ext4_std_error(sb, 0)` is a no-op), the backup is left unchanged and the loop goes to the next backup. No `-EFSBADCRC` is produced at v7.3 (the `ret == -EFSBADCRC` branch in the caller is dead for this case) | traced |

## 11. Bigalloc and cluster addressing used by the readers

- Group number of a block: `STD_GROUP_SIZE` ? `(block - first_data_block) >> (blkbits + cluster_bits + 3)` : `do_div(blocknr - first_data_block, blocks_per_group)`; offset in bitmap = `(rem) >> s_cluster_bits` (balloc.c:36-68). traced.
- `EXT4_NUM_B2C(blks) = (blks + ratio - 1) >> cluster_bits` (rounds up; ext4.h:383). The last group's cluster count rounds up (balloc.c:162-179); padding starts after it. traced.
- `ext4_num_base_meta_blocks` (balloc.c:931-951): `ext4_bg_has_super`; if no `meta_bg` or `group < first_meta_bg * desc_per_block`: `has_super ? 1 + ext4_bg_num_gdb_nometa (= s_gdb_count, or s_first_meta_bg with meta_bg) + s_reserved_gdt_blocks : 0`; else `has_super + ext4_bg_num_gdb_meta` (1 if the group is first, second or last of its meta group). No reserved GDT in the meta_bg branch. traced.
- `ext4_num_overhead_clusters` (balloc.c:88-160) for BLOCK_UNINIT free count: `base_clusters` + clusters of **this group's own** `ext4_inode_table(gdp)` range clipped to the group (`+1` less when the first itable cluster equals the last base cluster) + own block bitmap's cluster if in the group and not inside `[0, base)` nor the itable cluster range + own inode bitmap's cluster if in the group, different from the block bitmap's cluster, not inside base nor the itable range. Another group's bitmaps or table blocks that sit in this group are not counted. traced.
- `bigalloc` without `64bit`: no test ties them (section 1). traced.
- Block allocation space test: `ext4_has_free_clusters` (balloc.c:624-670) compares the percpu free counter with reserved/dirty clusters; no free space -> `-ENOSPC` (`ext4_claim_free_clusters` 672-680). The counter starts from the descriptor sum (section 3). traced.

## 12. Operations that load a block or inode bitmap (reads, mount, write)

| Operation | Loader reached | RO mount? | Mark |
|---|---|---|---|
| `read`, `readdir`, `readlink`, `lookup`, `stat`, `open` | none directly; file.c reaches `ext4_discard_preallocations` on the last writer's close (mballoc.c:5608-5705: `ext4_read_block_bitmap` 5694 and `ext4_mb_load_buddy_gfp` 5686 for groups holding the inode's in-memory preallocations only) | n/a | traced for callers of the loaders (grep of all callers in `fs/ext4`); "no direct call from read-path files": traced by that grep |
| `FS_IOC_GETFSMAP` | `ext4_ioc_getfsmap` (ioctl.c:894, 1547) -> fsmap.c:602 `ext4_mballoc_query_range` (mballoc.c:7130) -> `ext4_mb_load_buddy` | yes: no `sb_rdonly` test in fsmap.c or the ioctl case | traced |
| `/proc/fs/ext4/<dev>/mb_groups` | `ext4_mb_seq_groups_show` (3144): loads the buddy only if `NEED_INIT`; on error prints `#%-5u: <errstr>` and **returns 0** (the read of the proc file succeeds); prints " Block bitmap corrupted!" when the flag is set | yes | traced |
| FITRIM | `ext4_trim_fs` -> `ext4_trim_all_free` (mballoc.c:7002) loads buddy | not examined | traced pointer only |
| allocation, free, truncate, orphan cleanup | section 7, 3 | orphan cleanup yes | traced |
| `ext4_group_add_blocks` (resize), `ext4_mb_mark_bb` (fast commit replay), preallocation discard (5518, 5992), `ext4_free_blocks_simple` | `ext4_read_block_bitmap` / buddy load | not examined | pointer only |
| lazy-init thread | prefetch (section 6) | RW only | traced |
| mount call proper | none (counters only, section 3) | n/a | traced |

Inode bitmap loaders: `__ext4_new_inode`, `ext4_free_inode`, `ext4_orphan_get`, `ext4_mark_inode_used` (fast commit), debug count only (EXT4FS_DEBUG, off). No other caller (grep, ialloc.c lines 289, 775, 1067, 1392, 1470). traced.

## 13. Era differences found while checking the inputs

| Form | @v2.6.28 | @v5.2 | @v5.9 | v7.3 |
|---|---|---|---|---|
| bitmap validation | `ext4_valid_block_bitmap` result ignored ("continue with corrupt bitmap", balloc.c:344-349); no checksums exist; gdp csum on UNINIT init: bad -> `ext4_error`, descriptor counts zeroed, bitmap filled with `0xff`, no error returned (balloc.c:99-109, ialloc.c:74-84) | csum + location test, **no padding test** (`ext4_validate_block_bitmap` @v5.2) ; UNINIT: group 0 error, `-EFSBADCRC` flags both bitmaps corrupt | not read | adds the padding test (balloc.c:441-449) |
| inode bitmap UNINIT init | `ext4_init_inode_bitmap`: `memset 0` of `(ipg+7)/8` bytes, `mark_bitmap_end(ipg, blocks_per_group)`: bits up to **blocks per group** only; bytes past that keep the buffer's old content (buffer not read on that branch) (ialloc.c:66-91, 118-130) | not read | not read | `mark_bitmap_end(ipg, blocksize*8)` (ialloc.c:173-175) |
| resize new group bitmaps | `bclean` zero; `mark_bitmap_end(input->blocks_count, EXT4_BLOCKS_PER_GROUP)` (blocks per group, not block size): tail bits above blocks per group stay 0 (resize.c@v2.6.28:202-300) | not read | not read | `bclean` + `ext4_mark_bitmap_end(B2C(blocks_count), blocksize*8)` for block bitmap and `(ipg, blocksize*8)` for inode bitmap (resize.c:630-681); new groups flagged `BLOCK_UNINIT|INODE_UNINIT` (+`INODE_ZEROED` if `!init_itable`) with csum feature, last group of the volume loses `BLOCK_UNINIT` (resize.c:1665-1676) |
| mount descriptor overlap tests | no `ext4_check_descriptors` overlap tests read | superblock/GDT overlap tests with RW-only refusal present (super.c@v5.2 2445-2555) | not read | same as v5.2; v4.8-v4.16 intermediate behaviour: unobserved (tag trees v3.16, v5.2 are empty here, v4.x not fetched) |
| system zone | not read | `add_system_zone` merges overlaps and never fails on overlap (returns 0); superblock/GDT zone only for groups `i < 5` or `i % flex_size == 0` with `has_super`; journal range checked with `ext4_data_block_valid` before adding | `add_system_zone` returns `-EFSCORRUPTED` on overlap; same partial sb/GDT coverage (`i < 5 || i % flex_size == 0`) | every group's `ext4_num_base_meta_blocks` added; overlap refusal |
| flex_bg itable bounds in `ext4_valid_block_bitmap` | | `B2C(offset + itb) >= max_bit` (one past the end; @v5.2) | not read | `B2C(offset + itb - 1) >= max_bit` |

## 14. Fields the inputs name that the reader uses without a check (pointers)

| Field | Where used | Pointer |
|---|---|---|
| `bg_free_inodes_count`, `bg_used_dirs_count` | counters at mount, Orlov, allocation choice; written on alloc/free | ialloc.c:377-401, 1053; super.c:1215-1246 |
| `bg_free_blocks_count` | mount counter; `bb_free` for non-UNINIT groups; compared against the bitmap only at buddy build | mballoc.c:3477, 1313 |
| `bg_itable_unused` | readahead length, lazy init, allocator update, `recently_deleted` | inode.c:4999; ialloc.c:694, 844, 1208, 1558 |
| `bg_flags`: `INODE_ZEROED` | `ext4_init_inode_table` skip; `first_not_zeroed` | ialloc.c:1543; super.c:3361 |
| `bg_flags`: `INODE_UNINIT` / `BLOCK_UNINIT` without a csum feature | the bitmap loaders, `__ext4_new_inode`, `ext4_mark_inode_used`, `mark_context`, `add_groupinfo`, `recently_deleted` test `ext4_has_group_desc_csum` first: flag ignored; `ext4_init_inode_table` does not (reads `INODE_UNINIT` only after the `INODE_ZEROED` test) | ialloc.c:163, 692, 805, 1150; balloc.c:515-516; mballoc.c:3472, 4132; ialloc.c:1558 |
| `s_free_blocks_count`, `s_free_inodes_count` (stored) | overwritten in memory at mount (`ext4_percpu_param_init`); statfs uses the counters | super.c:1220-1227, 7011-7020 |
| `s_free_blocks_count_hi` | joined only when `INCOMPAT_64BIT` (`ext4_read_incompat_64bit_val`, ext4.h:3488-3506); written by `ext4_free_blocks_count_set` regardless of feature | ext4.h:3503-3520 |
| `s_overhead_clusters` | section 1 | super.c:5596 |
| `s_checksum_seed` with `metadata_csum_seed` off | never read | super.c:4729 |
| `s_checksum_type` with `metadata_csum` off | never read | super.c:293 |
| Backup superblocks | not read at mount | ioctl.c:107-176 |
| `bg_exclude_bitmap_*`, `bg_reserved` | not read in the files examined | grep of `fs/ext4` not run for these two: unobserved |

## 15. Index: record -> section

| Record | Section | Note |
|---|---|---|
| EXT4-ALLOC-001, -002 | 4, 11 | bitmap read + cluster mapping; no error |
| EXT4-ALLOC-001, -005 | 4 (8iii), 11 | padding test; last-group cluster count rounds up |
| EXT4-ALLOC-001, -007 | 4 (step 4-5), 3 (`add_groupinfo`), 6 | allocator count computed; mount counter uses descriptor count |
| EXT4-ALLOC-001, -010 | 4 (step 5), 11 | UNINIT path sets only own metadata; last group handled by padding code |
| EXT4-ALLOC-009, -012 | 5, 8 | tail bits not validated; set by synthesis |
| EXT4-VAL-GROUP-004, -015 | 14, 6 | itable_unused uses |
| EXT4-ALLOC-013, -017, -018 | 3, 14 | counters |
| EXT4-ALLOC-013, -021, -022 | 3, 14 | counters, hi word |
| EXT4-ALLOC-013 | 1 | overhead recompute |
| EXT4-ALLOC-001, -051 | 13 | resize forms; padding test affects -051 |
| EXT4-ALLOC-009 | 13 | v2.6.28 path |
| EXT4-ALLOC-013 | 3 | counters overwritten |
| EXT4-VAL-GROUP-001 | 1, 2, 4, 5 | no csum feature: flags ignored, bitmaps read |
| EXT4-ALLOC-001 | 11 | meta_bg base blocks |
| EXT4-ALLOC-013 | 11 | overhead clusters |
| EXT4-ALLOC-009 | 8 | reserved inode test |
| EXT4-ALLOC-009 | 6 (itable mode), 14 | INODE_ZEROED |
| EXT4-BIGALLOC-001 | 11 | rounding |
| a removed case | 6 (`generate_buddy`), 0 | mismatch handling |
| EXT4-VAL-GROUP-002 | 1 | ipg minimum |
| EXT4-VAL-GROUP-004, -4001 | 4 (step 4), 5 (step 4) | stale UNINIT bytes never read; block UNINIT also tests gdp csum |
| EXT4-VAL-GROUP-003, -4141, -4142 | 1 | bpg bounds |
| EXT4-ALLOC-013 | 3, 6, 7 | full group; ENOSPC from `ext4_has_free_clusters`/group skip |
| EXT4-ALLOC-013 | 1 | overhead ignored |
| EXT4-BIGALLOC-001, -005, -921, -924, -928, -940, -920 | 1 (clustersize, geometry), 11 | |
| EXT4-BIGALLOC-001 | 1 (descriptor size) | |
| EXT4-VAL-CSUM-001 | 1, 2, 4, 5, 9 | no checks |
| EXT4-VAL-CSUM-002, -003, -004 | 2 | group descriptor csum algorithms |
| EXT4-CSUM-005, -006 | 4, 5 | bitmap csum width |
| a removed case, -008 | 1 | type, sb csum |
| EXT4-VAL-CSUM-005, -010, -011 | 1, 10 | seed |
| EXT4-VAL-CSUM-007, -013, -014, -901 | 9 | inode csum |
| EXT4-CSUM-015, -017, -018, -019, -020 | 10 (pointers only) | extent/dir/xattr/MMP csums not traced: extents.c:54, namei.c:352/451, xattr.c:138, mmp.c:17 pointers only: not covered |
| a removed case, -023 | 4 (step 4), 5 (step 4) | UNINIT csum field never looked at |
| EXT4-CSUM-022 | 9 | creator OS test |
| EXT4-VAL-CSUM-014 | 1, 10 | seed without metadata_csum |
| a removed case | 10 | backup csum, also reached from mount overhead write |
| EXT4-CSUM-024, -916 | 1 | stale type/seed |
| EXT4-INV-ALLOC-001 | 4 (8i), 12, 3 (lazy init), 6 | |
| EXT4-INV-ALLOC-002 | 7, 12 | free-path difference journalled vs not |
| EXT4-INV-ALLOC-003, -008 | 6, 7, 8 | no owner/use comparison |
| EXT4-INV-ALLOC-004, -005 | 4 (8ii, 8iii), 12 | |
| EXT4-INV-ALLOC-006 | 5, 8, 3 | |
| EXT4-INV-ALLOC-007 | 8 | |
| EXT4-INV-ALLOC-009 | 5, 8, 12 | |
| EXT4-GRD-GROUP-027 | 2, 3, 13 | system zone, descriptor overlap tests |
| EXT4-GRD-GROUP-028 | 7 | allocation/free validity; read-side block validation (`ext4_check_blockref`, extent checks) not covered: block_validity.c:349-369 pointer only |
| EXT4-INV-ALLOC-012 | 6, 3 | |
| EXT4-INV-ALLOC-013, -017, -018, -019 | 3, 14 | |
| EXT4-INV-ALLOC-017, -021 | 4 (step 4), 5 (step 4) | |
| EXT4-INV-ALLOC-019 | 4, 5, 6 (itable mode), 14 | |
| EXT4-DMG-GROUP-029 | 8 (`iget`), 14 | |
| EXT4-INV-ALLOC-021 | 4 (step 5), 11, 3 | |
| EXT4-INV-ALLOC-022 | 7 | no owner tracking except the journal inode |
| EXT4-CHK-CSUM-015, -002 | 1 | |
| EXT4-VAL-CSUM-016 | 1 | |
| EXT4-INV-CSUM-004 | 1 (seed), 2 (gdp csum RW refuse / RO continue), 3 (orphan file blocks refuse, RO too), 4-5, 9; extent, dir, xattr, MMP csums: not covered (pointers in 10) | |
| EXT4-CHK-CSUM-017 | 9 | |
