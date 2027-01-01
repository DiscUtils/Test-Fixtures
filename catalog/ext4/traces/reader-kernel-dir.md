# Reader trace: ext4 driver, directories and names (reader-kernel-dir)

Reader: linux `v7.3` ext4 driver (reference reader). Paths are linux `v7.3` (`fs/...`, `include/...`) unless marked. A line number is the
line in the v7.3 file. Marks: `traced` = followed in the code read, `unobserved` = the code read does not settle it (reason given).
Outcome words are those of conventions section 3: `reads-as-valid`, `error-on-access`, `warn-continue`, `not-detected`, `remount-ro`,
`refuse-mount`. Writers are not traced here; a write-path line appears only where an input record states a write outcome.

## 0. Common machinery

### 0.1 Error reporting (applies to every "ext4_error*" below)

| Item | Fact | Mark |
|---|---|---|
| `ext4_error_inode`, `ext4_error_file`, `EXT4_ERROR_INODE`, `EXT4_ERROR_FILE`, `ext4_error_inode_err`, `__ext4_error` | all end in `ext4_handle_error` (fs/ext4/super.c:696-749). Sets `EXT4_ERROR_FS` in `s_mount_state` (703), saves error info (711), commits the super block (725 or deferred 721-723). `errors=continue` (`test_opt ERRORS_CONT`, 701): returns (738). `errors=panic`: `panic()` (733-736). Otherwise (`remount-ro`, and `s_errors` equal 2): jbd2 journal abort if a journal exists (707-708), `ext4_msg "Remounting filesystem read-only"` and `EXT4_FLAGS_EMERGENCY_RO` set (741-748): the volume refuses writes, reads go on. | traced |
| `ext4_warning`, `ext4_warning_inode`, `ext4_msg` | log only; no `errors=` policy, no state change | traced (e.g. fs/ext4/namei.c:800, 1096 call sites; definition super.c:1014-1031 not read) |
| Which of `continue`, `remount-ro`, `panic` a volume has | mount option `errors=`, else superblock `s_errors`; the option parser and the `s_errors` default are not read here | unobserved (super.c option parsing not read) |
| The read call's own result | independent of the policy: the function returns an error code (`-EFSCORRUPTED`, `-EFSBADCRC`) or carries on, as stated per check below | traced |

The numeric values behind `-EFSCORRUPTED` and `-EFSBADCRC` (their macro definitions) were not read: unobserved, names only.

### 0.2 Switches that change reader results

| Switch | Effect | Default-build state |
|---|---|---|
| `CONFIG_UNICODE` (fs/unicode/Kconfig: tristate, no `default`) | off: a volume with the casefold feature is refused at mount (super.c:3658-3663); `ext4_fname_setup_ci_filename`, `ext4_match` casefold branch, `generic_ci_*` compiled out (namei.c:1361, 1420; libfs.c:1789; fs.h:3380 else-branch returns true); `sb_no_casefold_compat_fallback` is the constant 1 (super_types.h:331-332) | unobserved (Kconfig has no default; kernel config) |
| `CONFIG_FS_ENCRYPTION` (fscrypt stubs, include/linux/fscrypt.h:479-790) | off: `fscrypt_setup_filename` and `__fscrypt_prepare_readdir` return `-EOPNOTSUPP` for an encrypted directory (fscrypt.h:678-690, 775-778), so lookup and readdir of it fail; `fscrypt_match_name` is a plain compare (716-723) | unobserved (kernel config) |
| `PARANOID` in `get_dirent_tail` (namei.c:319-333) | not defined anywhere in fs/ext4 (searched): off, the tail is taken at the fixed block end | traced |
| `DX_DEBUG` (namei.c:215, 601, 760) | not defined: `dxtrace` empty and `htree_rep_invariant_check` empty | traced |
| `metadata_csum` feature | adds the leaf tail and dx tail checks (4); changes limits (`dx_root_limit` 583-584, `dx_node_limit` 593-594), the `readdir` fallback and the add fallback (5.2, 15) | volume setting |
| `dir_index` feature | `is_dx()` (ext4.h:2640) and `is_dx_dir()` (dir.c:46-57) are false without it | volume setting |
| `filetype` feature | `get_dtype` (ext4.h:3030-3036) reports `DT_UNKNOWN` without it | volume setting |
| `large_dir` feature | htree depth limit 3 instead of 2 (ext4.h:2752-2758); 64-bit directory size (ext4.h:3529-3538) | volume setting |
| `s_encoding_flags` bit 0 / bit 1 | strict (`sb_has_strict_encoding`), no-compat-fallback (`sb_no_casefold_compat_fallback`) (super_types.h:322-333); other bits are copied and never tested (super.c:4691) | volume setting |
| `ea_inode` feature | changes the fast-symlink test (inode.c:153, 162-163), see 13 | volume setting |

## 1. Mount: inputs that a directory record depends on

| Check | Where | Condition | Outcome | Mark |
|---|---|---|---|---|
| `s_def_hash_version` | `ext4_hash_info_init`, super.c:5268-5278 | `> DX_HASH_LAST` (6), or `== DX_HASH_SIPHASH` (6) | `-EINVAL`, mount refused (`refuse-mount`). 0..5 are accepted, **including 3, 4, 5** | traced |
| hash seed | super.c:5280-5281 | copied, four words | no check | traced |
| hash signedness | super.c:5283-5298 | only when `dir_index`: `s_flags & UNSIGNED_HASH` set: `s_hash_unsigned = 3`; else if `SIGNED_HASH` clear: neither flag set: build `char` signedness picks (`__CHAR_UNSIGNED__` -> unsigned, else signed) and on a read-write mount sets the flag in the in-memory super block (5289-5296) | unsigned flag wins when both are set; neither set: no message, mount goes on (`not-detected`) | traced; `__CHAR_UNSIGNED__` is a compiler/arch setting: unobserved |
| `s_encoding` | `ext4_encoding_init`, super.c:4655-4694; called super.c:5434 | only when the casefold feature is set: `s_encoding` not 1 (`ext4_sb_encoding_map`, super.c:1984, 1993-1996) | `-EINVAL` "Encoding requested by superblock is unknown", mount refused | traced |
| `utf8_load(12.1.0)` | utf8-core.c:154-184 | tables lack the version | `-EINVAL`, mount refused | traced (tables in utf8data.c_shipped not read: unobserved whether v7.3 ships 12.1.0; the encoding map names it) |
| `s_encoding_flags` | super.c:4659, 4691 | `le16` copied whole into `sb->s_encoding_flags`, no mask | bits other than 0 and 1 accepted and never read | traced (`SB_ENC_SUPP_MASK` only in ioctl.c:1278, 1521: the tune ioctl) |
| casefold without `CONFIG_UNICODE` | super.c:3658-3663 | feature set, config off | mount refused | traced |
| checksum seed | super.c:4728-4735 | csum_seed feature: `s_checksum_seed`; else metadata_csum or ea_inode: `crc32c(~0, s_uuid)` | per-inode seed is derived at iget (2) | traced |

## 2. Inode load (`__ext4_iget`, fs/ext4/inode.c:5317-5701), the checks a directory, link or symlink record meets

Order on the bytes of one inode (the first test that fires wins; failure is `iget_failed`, the caller gets the error):

| # | Line | Condition | Result | Notes |
|---|---|---|---|---|
| 1 | 5334-5343 | `(!(flags & SPECIAL) && is_special_ino)` or `ino < 2` or `ino > s_inodes_count` | `EXT4_IGET_HANDLE`: `-ESTALE`, no report. Else `__ext4_error` "illegal inode #", `-EFSCORRUPTED` | `is_special_ino` (ext4.h:3229-3238): `ino < s_first_ino && ino != 2`, or equal to a quota or orphan-file inode number |
| 2 | 5386-5398 | `i_extra_isize` + 128 > inode size, or not a multiple of 4 | `ext4_error_inode`, `-EFSCORRUPTED` | |
| 3 | 5413-5420 | inode checksum | `-EFSBADCRC` with report | not in this unit |
| 4 | 5439-5468 | `i_links_count == 0` and (`i_mode == 0` or `EXT4_IGET_SPECIAL` or the mount is not in orphan cleanup, `EXT4_ORPHAN_FS` clear) and not the boot-loader inode | `-ESTALE` ("deleted or unallocated"), no report here | with a stored 16-bit count 0 on a live file the caller decides (8). The inode is let through only during orphan cleanup with a valid mode |
| 5 | 5472-5478 | INLINE_DATA and EXTENTS flags both set | report, `-EFSCORRUPTED` | |
| 6 | 5484-5491 | `i_size < 0` or `> ext4_get_maxbytes` | report, `-EFSCORRUPTED` | the size for a directory is `i_size_lo` only unless `large_dir` is set (ext4.h:3532-3537) |
| 7 | 5497-5504 | `!dir_index` and `metadata_csum` and INDEX_FL on **any inode** | report, `-EFSCORRUPTED` "Dir with htree data on filesystem without dir_index feature" | tested before the mode dispatch: a regular file with INDEX_FL on such a volume fails the same way |
| 8 | 5576-5582 | `i_file_acl` set and block not valid | report, `-EFSCORRUPTED` | before the mapping check, applies to symlinks with an xattr block |
| 9 | 5583-5594 | not (INLINE_DATA flag with `i_inline_off`) and `S_ISREG` or `S_ISDIR` or (`S_ISLNK` and not fast): EXTENTS flag set: `ext4_ext_check_inode`; else `ext4_ind_check_inode` | mapping check, error returned | not read here (file mapping trace); fast symlinks and inline-data inodes skip it |
| 10 | 5602-5604 | `S_ISDIR` | `ext4_dir_inode_operations`, `ext4_dir_operations` | no read of directory data at iget (see INV-DIR-026) |
| 11 | 5605-5650 | `S_ISLNK`: append or immutable flag: report, `-EFSCORRUPTED`. Encrypted: `ext4_encrypted_symlink_inode_operations` **with no length test**. Fast (`ext4_inode_is_fast_symlink`): `EXT4_ORPHAN_FS`: `i_nlink != 0` is "invalid orphan symlink nlink" `-EFSCORRUPTED`, `i_nlink == 0` is not examined. Otherwise: `i_size == 0` or `i_size >= 60` or `strnlen(i_data, i_size + 1) != i_size`: "invalid fast symlink length", `-EFSCORRUPTED`; else `inode_set_cached_link(i_data, i_size)`. Not fast: `ext4_symlink_inode_operations` | | see 13 |
| 12 | 5668-5673 | `IS_CASEFOLDED` (INODE flag 0x40000000 -> `S_CASEFOLD`, inode.c:5167-5168) and no casefold feature | report, `-EFSCORRUPTED` | the flag is not tested for the file type: on a regular file it is set and unused (no directory code runs on it) |
| 13 | 5677-5689 | `check_igot_inode` (inode.c:5245-5282): EA_INODE flag set on a non-EA lookup: `-ESTALE` for a handle, else report `-EFSCORRUPTED`; bad inode without `IGET_BAD` | | |

Block-pointer resolution (`ext4_map_blocks`, `ext4_bread`) is called by the code below and not traced here (mapping trace).

## 3. Directory entry check: `__ext4_check_dir_entry` (fs/ext4/dir.c:79-128)

Called through `ext4_check_dir_entry` (ext4.h:3001) from readdir, htree readdir, `ext4_search_dir` (on a name match only), `ext4_find_dest_de`,
`ext4_generic_delete_entry`, `ext4_empty_dir`, `ext4_get_first_dir_block`, `ext4_check_all_de`, `make_indexed_dir`, inline readdir.

Decode of rec_len: `ext4_rec_len_from_disk` (ext4.h:2612-2619): stored `0` **or** `65535` returns the block size, **at every block size**
(v7.3); else `(len & 65532) | ((len & 3) << 16)`. So a rec_len of 0 is never 0 and `de_len <= 0` in `ext4_search_dir` (namei.c:1484) cannot fire.
`name_len` is a `u8` and the byte after it is `file_type` (ext4.h:2528-2534): a volume without `filetype` stores a 16-bit name_len; the
driver reads its low byte as the length and its high byte as the type (ignored by `get_dtype`).

`fake` (dir.c:59-69, 89): `name_len` 1 or 2, `name[0] == '.'` and `name[1]` is `'.'` or `'\0'`; or `file_type == 0xDE`. Note `name[1]` is read even for
`name_len 1`: it is the byte after the name. A fake entry uses `NULL` instead of the directory in `ext4_dir_rec_len`, so it does not
carry the 8 bytes of hash.

`ext4_dir_rec_len(n, dir)` (ext4.h:2601-2609) = `(n + 8 + 3) & ~3`, plus 8 first when `dir` is encrypted and casefolded (`ext4_hash_in_dirent`, 2547-2550).

Tests in order (the first one that is true; `size` is the buffer size, `next_offset = (de - buf) + rlen`; `has_csum` = metadata_csum):

| # | Line | Condition | `error_msg` |
|---|---|---|---|
| 1 | 92 | `rlen < ext4_dir_rec_len(1, fake ? NULL : dir)` | "rec_len is smaller than minimal" (12; 20 in an enc+casefold dir for a non-fake entry) |
| 2 | 94 | `rlen % 4 != 0` | "rec_len % 4 != 0" |
| 3 | 96 | `rlen < ext4_dir_rec_len(name_len, fake ? NULL : dir)` | "rec_len is too small for name_len" |
| 4 | 99 | `next_offset > size` | "directory entry overrun" |
| 5 | 101 | `next_offset > size - ext4_dir_rec_len(1, has_csum ? NULL : dir)` and `next_offset != size` | "directory entry too close to block end" |
| 6 | 105 | `de->inode > s_inodes_count` (comparison `>`, only the upper bound) | "inode out of bounds" |
| 7 | 108 | `next_offset == size` and `name_len == 1` and `name[0] == '.'` | "'.' directory cannot be the last in data block" |

Outcome of a failing test: `ext4_error_file` (with a `file`, readdir) or `ext4_error_inode` (without), policy per 0.1; the function returns 1.
What the caller does with 1:

| Caller | Action | Mark |
|---|---|---|
| linear `ext4_readdir` (dir.c:278-287) | `ctx->pos` moved to the next block, inner loop left; **readdir itself returns 0** with the entries before the bad one already emitted; later blocks are still read | traced |
| htree readdir `htree_dirblock_to_tree` (namei.c:1076-1083) | "silently ignore the rest of the block" (the error was already logged by the check); count so far returned, no error to the caller | traced |
| inline readdir (inline.c:1511-1513) | `goto out`, returns `ret` (0) | traced |
| `ext4_search_dir` (namei.c:1469-1480) | only on an entry whose name matched: `-EFSCORRUPTED`. Entries that do not match are walked by `rec_len` with no check except `de->name + name_len <= dlimit` and, in a hash-in-dirent dir, `de + ext4_dir_rec_len <= dlimit` | traced |
| `ext4_find_dest_de` (namei.c:2051-2053) | every entry up to the slot found: `-EFSCORRUPTED`, the create fails | traced |
| `ext4_generic_delete_entry` (namei.c:2674-2676) | `-EFSCORRUPTED` | traced |
| `ext4_empty_dir`, `ext4_get_first_dir_block` | see 14 | traced |

Not checked here: the inode number of a live entry below `s_first_ino` (1 and 3..10 pass test 6; see 8); `name_len == 0` of a live entry (readdir
emits it, the syscall layer refuses it, 5.4); the type byte against the inode (reported as stored, `get_dtype`).

## 4. Directory block read and checksums

### 4.1 `__ext4_read_dirblock` (fs/ext4/namei.c:124-213), used by htree lookup and htree readdir, add, `ext4_empty_dir`, rename

| # | Line | Condition | Outcome |
|---|---|---|---|
| 1 | 134-139 | `block >= i_size >> blkbits` | `ext4_error_inode` "Attempting to read directory block that is past i_size", `-EFSCORRUPTED` |
| 2 | 144-153 | `ext4_bread` error | `ext4_warning`, the error returned |
| 3 | 155-160 | block unmapped (`bh == NULL`) and (type `INDEX` or `DIRENT_HTREE` or block 0) | `ext4_error_inode` "Directory hole found", `-EFSCORRUPTED` |
| 4 | 161-162 | unmapped, other type | returns NULL (a hole, the caller decides) |
| 5 | 165-172 | `is_dx(inode)` and (block 0, or first entry `rec_len` decodes to the block size) | the block counts as an index block (`is_dx_block`). A leaf whose only entry spans the block is an index block by this test (an empty leaf without tail) |
| 6 | 173-178 | type `INDEX` and not `is_dx_block` | `ext4_error_inode` "directory leaf block found instead of index block", `-EFSCORRUPTED` |
| 7 | 179-181 | no metadata_csum, or buffer already `verified` | returned unchecked |
| 8 | 188-199 | `is_dx_block` and type `INDEX`: `ext4_dx_csum_verify` fails | `ext4_error_inode_err(EFSBADCRC)` "Directory index failed checksum", `-EFSBADCRC` |
| 9 | 200-211 | not `is_dx_block`: `ext4_dirblock_csum_verify` fails | `ext4_error_inode_err(EFSBADCRC)` "Directory block failed checksum", `-EFSBADCRC` |

Consequence: with type `DIRENT`, `DIRENT_HTREE` or `EITHER` and `is_dx_block` true, **no checksum test runs** (the index check needs type `INDEX`).
`buffer_verified` is page-cache state: whether a block is re-verified depends on cache history (unobserved).

### 4.2 Leaf (dirent tail) checksum: `ext4_dirblock_csum_verify` (namei.c:366-384), `get_dirent_tail` (313-345)

| Step | Condition | Result |
|---|---|---|
| metadata_csum clear | | returns 1, no tail read |
| tail at `block_size - 12` | `det_reserved_zero1 != 0`, or `det_rec_len` (decoded) `!= 12`, or `det_reserved_zero2 != 0`, or `det_reserved_ft != 0xDE` | tail NULL: `ext4_warning_inode` "No space for directory leaf checksum. Please run e2fsck -D." (359-364) and returns 0 (verify fails) |
| tail found | `det_checksum != crc32c(i_csum_seed, block, bytes before tail)` | returns 0 (fails) |

The seed (`ei->i_csum_seed`, inode.c:5403-5411) is `crc32c(crc32c(s_csum_seed, le32 ino), le32 i_generation)` (1, super.c:4728-4735). The entries before the tail are
not walked; a last entry whose `rec_len` runs over the tail destroys the tail bytes and the verify fails.

What a failed verify does depends on the caller:

| Caller | Outcome |
|---|---|
| linear `ext4_readdir` (dir.c:222-231) | `EXT4_ERROR_FILE "directory fails checksum at offset"` (policy 0.1), block skipped, **readdir returns 0** and goes on with the next block. Runs for every block that is not `buffer_verified`, **index blocks included** (no `is_dx_internal_node` test here) |
| htree readdir (`htree_dirblock_to_tree` -> `__ext4_read_dirblock`, 4.1 #9) | `-EFSBADCRC` is the "count", `ext4_htree_fill_tree` returns it, `getdents` fails |
| htree lookup (`ext4_dx_find_entry`, 4.1 #9) | `-EFSBADCRC` returned to the caller (see the casefold exception in 7.2) |
| linear lookup (`__ext4_find_entry`, namei.c:1622-1632) | `buffer_verified` false and not `is_dx_internal_node(dir, block, de)` (namei.c:1492-1506: `is_dx(dir)` and (block 0, or `de->inode == 0` and rec_len == block size)) and verify fails: `EXT4_ERROR_INODE_ERR(EFSBADCRC)` "checksumming directory block", `-EFSBADCRC` |
| write: `ext4_dirblock_csum_set` (namei.c:386-402) | no tail: warning, checksum left unset |

### 4.3 Index (dx tail) checksum: `ext4_dx_csum_verify` (namei.c:458-486), `get_dx_countlimit` (412-439)

| Step | Condition | Result |
|---|---|---|
| metadata_csum clear | | returns 1 |
| `get_dx_countlimit` | first entry `rec_len` (decoded) equals the block size: count at offset 8 (a dx_node). Equals 12: the second entry's decoded `rec_len` must be `blocksize - 12`, and `root->reserved_zero == 0` and `root->info_length == 8`, count at offset 32 (a dx_root). Anything else: NULL | NULL: `EXT4_ERROR_INODE "dir seems corrupt?  Run e2fsck -D."` (an `ext4_error`), returns 0 |
| overrun | `count_offset + limit * 8 > block_size - 8` | `warn_no_space_for_csum`, returns 0 |
| checksum | `dt_checksum != crc32c(seed, block up to count_offset + count*8, dt_reserved (4 bytes), 0 word)` | returns 0. The tail is at `entries + limit` (480), so `dt_reserved` is covered but its value is never tested |

The checksum length uses `count`, not `limit`: `count > limit` is not rejected before the checksum is computed (473-486), so the sum is taken over `count * 8` bytes that
may run past the buffer. Whether that read is harmless and what the sum is: unobserved (memory content past the buffer).
On failure the caller (4.1 #8) returns `-EFSBADCRC`.

## 5. readdir (`ext4_readdir`, fs/ext4/dir.c:130-342; `ext4_dx_readdir` 573-653)

### 5.1 Path selection

| Step | Line | Fact |
|---|---|---|
| encrypted directory | 143-145 | `fscrypt_prepare_readdir` -> `fscrypt_get_encryption_info(dir, true)` (fscrypt.h:1004-1009; fname.c hooks.c:161-165): key missing is not an error; an error from it ends readdir |
| `is_dx_dir` | 46-57 | true when `dir_index` and (INDEX_FL, **or the size is exactly one block, or the directory has inline data**) |
| dx path | 147-160 | `ext4_dx_readdir`; if it returns `ERR_BAD_DX_DIR` (-4094, ext4.h:2749) readdir falls through to the linear path, and without metadata_csum clears INDEX_FL **in memory only** ("not critical that it gets flushed", 152-159); with metadata_csum the flag stays |
| inline | 162-168 | `ext4_read_inline_dir` (12) |
| linear | 176-335 | block by block (5.2) |

So a one-block directory, and a directory with INDEX_FL, are listed in **hash order** through `ext4_htree_fill_tree`; a multi-block directory without INDEX_FL on a `dir_index`
volume is listed in block order. `ext4_htree_fill_tree` (namei.c:1151-1260): INDEX_FL clear: hash version is `s_def_hash_version` (`+ s_hash_unsigned` when `<= TEA`) or SIPHASH for hash-in-dirent
(1167-1176), then inline (`ext4_inlinedir_to_tree`) or block 0 through `htree_dirblock_to_tree`; INDEX_FL set: `dx_probe` (6), then `.` and `..` are taken from the first two entries of block 0
**as stored** (1199-1220: first entry by name and name_len, the second by `ext4_next_entry` with no check), stored with hash 0 and 2; then the leaves in index order.

### 5.2 Linear loop (dir.c:176-335)

| Step | Line | Condition | Outcome |
|---|---|---|---|
| position < `i_size` | 176 | loop test | |
| mapping | 187 | `ext4_map_blocks(NULL, inode, &map, 0)` | `0` = hole: `ctx->pos += m_len * blocksize`, continue (188-195); no check, no error |
| | 196-211 | `> 0`: `ext4_bread`; error returned (209-210) | |
| | 213-219 | `bh == NULL` (reached when `ext4_map_blocks` returned a **negative** value, whose error is not returned): if `ctx->pos > i_blocks << 9` stop, else skip the block | unobserved which mapping errors reach this (not read) |
| checksum | 222-231 | 4.2 | skip block, continue |
| iversion resync | 238-262 | if `i_version != info->cookie` rescan the block from its start to `offset` by `rec_len` (`< ext4_dir_rec_len(1, inode)` stops the scan) | |
| tail guard | 264-273 | `offset < blocksize` and `offset > blocksize - ext4_dir_rec_len(1, has_csum ? NULL : inode)` | `EXT4_ERROR_FILE` "directory entry too close to block end", rest of block skipped |
| entry loop | 275-329 | `ext4_check_dir_entry` (3): failure: skip block. `de->inode != 0`: emit (below). `rec_len` advances both `offset` and `ctx->pos` | |
| emit, plain | 291-296 | `dir_emit(name, name_len, inode, get_dtype(sb, file_type))` | `dir_emit` false: `goto done`, returns 0 |
| emit, encrypted | 297-325 | name goes through `fscrypt_fname_disk_to_usr(inode, hash, minor_hash, ...)`; hash and minor hash are the stored `ext4_dir_entry_hash` **only if `IS_CASEFOLDED`**, else 0 | error from the conversion: `goto errout`, **readdir returns it** (e.g. `-EUCLEAN` for a name under 16 bytes, fname.c:283-284) |

Entries with `inode == 0` are not emitted: this covers deleted entries (merged or kept), unused whole-block entries, the 12-byte tail (inode 0) and an empty leaf.
An entry hidden in the slack of a previous entry (a deleted entry whose bytes remain) is never reached: the walk is by `rec_len` only.

### 5.3 Syscall layer: what `getdents` does with an emitted name (fs/readdir.c)

| Fact | Line | Mark |
|---|---|---|
| `verify_dirent_name`: `len <= 0` or `len >= PATH_MAX` or a `'/'` in the name returns `-EIO`; a NUL byte is not tested | 155-162 | traced |
| `filldir64` stores the error in `buf->error` and returns false (359-361); `ext4_readdir` then stops without moving `ctx->pos` past the entry | readdir.c:346-387; dir.c:292-296 | traced |
| `getdents64`: if the iterate call returned >= 0 the error is `buf.error`; if some entries were already placed, the byte count is returned instead (404-416). So the entries before the bad one are returned once; the next call starts at the same position and returns `-EIO` with nothing placed. The entries after it are never listed | readdir.c:389-418 | traced |
| htree readdir does the same through `call_filldir` (dir.c:546-571: `ctx->pos = hash2pos(...)` set first, `info->extra_fname` keeps the entry, 561-566); the stuck entry is re-offered at the next call (598-602) | | traced |
| `get_dtype` (ext4.h:3030-3036): no `filetype` feature, or type byte `>= 8` (`EXT4_FT_MAX`) -> `DT_UNKNOWN`; else the table (0 unknown, 1 REG, 2 DIR, 3 CHR, 4 BLK, 5 FIFO, 6 SOCK, 7 LNK) | | traced |

### 5.4 Htree readdir leaf walk: `htree_dirblock_to_tree` (namei.c:1038-1140)

| Step | Line | Fact |
|---|---|---|
| block read | 1051 | `ext4_read_dirblock(dir, block, DIRENT_HTREE)` (4.1): an error is returned as a negative count, `ext4_htree_fill_tree` returns it, `getdents` fails |
| loop bound | 1057-1060 | `top = block + blocksize - ext4_dir_rec_len(0, csum ? NULL : dir)` (8): the loop is `de < top`; the 12-byte tail (offset `blocksize - 12`) is walked (inode 0, skipped at 1104) |
| entry check | 1076-1083 | `ext4_check_dir_entry`: failure logs and **breaks** (rest of block not listed, no error) |
| hash | 1084-1099 | hash-in-dirent: stored hash and minor hash for an entry with `name_len != 0` and `inode != 0`, else 0; otherwise `ext4fs_dirhash` (9) over the stored name; error from the hash is returned |
| filter | 1100-1105 | skipped when `(hash, minor) < (start_hash, start_minor)` or `inode == 0` |
| encrypted | 1106-1128 | `fscrypt_fname_disk_to_usr(dir, hash, minor_hash, ...)`: error returned |
| store | `ext4_htree_store_dirent` dir.c:486-537 | red-black tree keyed by `(hash, minor_hash)`; equal keys chained (517-522): a block named twice, or two names with equal hashes, are both returned |

## 6. `dx_probe` (fs/ext4/namei.c:777-936): index validation, in this order

Called by htree lookup (`ext4_dx_find_entry`), htree readdir (`ext4_htree_fill_tree`) and add (`ext4_dx_add_entry`). `ERR_BAD_DX_DIR` ("format error in the
index; fall back to linear") comes from every `goto fail` that leaves `ret_err` at its initial value (785); a negative errno comes from a block read or the hash.
All the warnings below are `ext4_warning*` (no `errors=` policy). On failure the final `ext4_warning_inode "Corrupt directory, running e2fsck is recommended"` (932-934) is logged for the BAD_DX_DIR case.

| # | Line | Condition (operands) | Result | Fallback by caller |
|---|---|---|---|---|
| 1 | 791-793 | `ext4_read_dirblock(dir, 0, INDEX)`; 4.1 #1, #2, #3, #8: past i_size, hole, checksum | error returned as is (`-EFSCORRUPTED`, `-EFSBADCRC`), **not** `ERR_BAD_DX_DIR` | none (see casefold exception, 7.2) |
| 2 | 796-803 | `hash_version` not in {0, 1, 2, 6} | warning "Unrecognised inode hash code", BAD_DX_DIR. **3, 4, 5 (the unsigned variants) are refused**, as is anything above 6 | linear |
| 3 | 804-816 | hash-in-dirent (casefold and encrypted) and version != 6; or version == 6 and not hash-in-dirent | warning, BAD_DX_DIR | linear |
| 4 | 817-832 | name hash: version `+= s_hash_unsigned` when `<= 2`; seed from the sb; the hash of the name is computed unless the dir is encrypted and casefolded (it is already in `fname`); hash error returned (`-EINVAL` for SIPHASH without key, `-ENOMEM`) | | |
| 5 | 835-839 | `unused_flags & 1` | warning "Unimplemented hash flags", BAD_DX_DIR | linear |
| 6 | 841-852 | `indirect_levels >= ext4_dir_htree_level(sb)` (2 without `large_dir`, 3 with) | warning, BAD_DX_DIR. So 0..1 (two index levels) without `large_dir`, 0..2 with it | linear |
| 7 | 854-863 | `dx_get_limit(entries) != dx_root_limit(dir, info_length)`; entries at `&info + info_length`; limit = `(blocksize - 12 - 12 - info_length [- 8 with csum]) / 8` (577-586) | warning "limit != root limit", BAD_DX_DIR | linear |
| 8 | 869-875 | per level: `count == 0` or `count > limit` | warning "count beyond limit", BAD_DX_DIR | linear |
| 9 | 877-890 | binary search of entries 1..count-1 for the last entry whose hash `<=` the name hash (`>` moves left); entry 0 has no hash. Sort order is assumed, never tested | | |
| 10 | 897-905 | the child block `dx_get_block(at)` (masked to 28 bits, 537-540) equals any block already on the path **including the root block 0** and including the leaf block just chosen | warning "tree cycle", BAD_DX_DIR | linear |
| 11 | 906-915 | next level: `ext4_read_dirblock(dir, block, INDEX)`; error returned, not BAD_DX_DIR (4.1 #1, #3, #6 "leaf found instead of index", #8) | | none |
| 12 | 919-924 | node `limit != dx_node_limit(dir)`; limit = `(blocksize - ext4_dir_rec_len(0, dir) [- 8 with csum]) / 8`, `ext4_dir_rec_len(0, dir)` is 8, or 16 in an encrypted casefolded dir (588-596) | warning "limit != node limit", BAD_DX_DIR | linear |

The leaf is never read by `dx_probe`. Not checked in `dx_probe`: root `.` and `..` entries (rec_len, names), `reserved_zero`, `info_length` other than what is compared in 7, order of entry hashes, that a
leaf's names fall in its hash range, that two entries name one block, that the block named is a leaf or a node at the right depth (the leaf level is read later as `DIRENT_HTREE`, 4.1: no test of its shape),
that dx_entry blocks are mapped (the leaf read tests it, 4.1 #3).

Callers' handling of the result:

| Caller | `ERR_BAD_DX_DIR` | other error |
|---|---|---|
| `ext4_dx_find_entry` (namei.c:1711-1759) | returned; `__ext4_find_entry` falls back to a linear scan (7.1) | returned as the lookup error |
| `ext4_htree_fill_tree` (namei.c:1195-1197) | returned; `ext4_dx_readdir` stops (`ret < 0`, dir.c:620-621) and **returns it** to `ext4_readdir`, which scans linearly (dir.c:147-160, 5.1) | readdir fails with it |
| `ext4_dx_add_entry` -> `__ext4_add_entry` (namei.c:2395-2411) | metadata_csum: `EXT4_ERROR_INODE "Directory has corrupted htree index."`, `-EFSCORRUPTED` (policy 0.1). No metadata_csum: INDEX_FL cleared, `ext4_mark_inode_dirty` (flag cleared **on disk**), entry added by linear scan | other error returned |

## 7. Lookup

### 7.1 `__ext4_find_entry` (namei.c:1519-1668)

| Step | Line | Fact |
|---|---|---|
| name length | 1539-1540 | `namelen > 255`: not found (the VFS has already refused it, `ext4_lookup` 1768 `-ENAMETOOLONG`) |
| inline | 1542-1550 | `ext4_has_inline_data(dir)`: `ext4_find_inline_entry` (12); if inline or error, done (this comes **before** the `.`/`..` branch) |
| `.` / `..` | 1552-1561 | `namelen <= 2`, `name[0] == '.'`, `name[1]` is `'.'` or `'\0'`: a linear scan of block 0 only |
| indexed | 1562-1579 | `is_dx(dir)`: `ext4_dx_find_entry`. Falls through to the linear scan when the result is `ERR_BAD_DX_DIR`, **or** when `!sb_no_casefold_compat_fallback` and `*res_dir == NULL` and `IS_CASEFOLDED(dir)`. Any other result returns |
| linear | 1580-1668 | blocks from `i_dir_start_lookup`, wrapping; read ahead in groups of up to 8 (`NAMEI_RA_SIZE`); a hole (`bh_use` NULL) is skipped with no error (1611-1612); a non-uptodate buffer: `EXT4_ERROR_INODE_ERR(EIO)`, `-EIO`; checksum 4.2; `search_dirblock` -> `ext4_search_dir`; `i < 0` returned. If the directory grew while scanning the tail is scanned (1656-1661) |
| not found | | NULL; `ext4_lookup` then gives a negative dentry (or none for casefolded, 1805-1812) |

`ext4_dx_find_entry` (1711-1759): `dx_probe` (6); then per candidate leaf: `ext4_read_dirblock(dir, block, DIRENT_HTREE)` (4.1; an error is returned), `search_dirblock`;
`retval < 0` (a matching entry failed `ext4_check_dir_entry`) is turned into `ERR_BAD_DX_DIR` (1737-1740), so a corrupt matching entry in a leaf sends the lookup into the linear scan,
which meets the same entry and returns `-EFSCORRUPTED` (3); not found: `ext4_htree_next_block(dir, fname->hinfo.hash, ...)` (975-1030) continues to the following leaf only if the next entry's hash with bit 0 masked
equals the name hash (`(bhash & ~1) == hash`, 1012-1015; the hash passed is always even, 9); a read error there is `ext4_warning_inode` and the error returned.

Casefold exception (traced, namei.c:1562-1578): in a casefolded directory on a volume **without** the no-compat-fallback flag, *every* failure of `ext4_dx_find_entry`
(`*res_dir` is NULL after an error) leads to the linear scan, including `-EFSBADCRC`, `-EFSCORRUPTED`, `-EIO` from the index; the error is dropped (`ret = NULL`, 1578).
With the flag set (`s_encoding_flags` bit 1) only `ERR_BAD_DX_DIR` falls back.

### 7.2 `ext4_search_dir` and `ext4_match` (namei.c:1456-1490, 1405-1451)

| Step | Fact |
|---|---|
| loop | `de < dlimit - EXT4_BASE_DIR_LEN` (8); `de->name + name_len <= dlimit` and, in a hash-in-dirent dir, `de + ext4_dir_rec_len(name_len, dir) <= dlimit`; then `ext4_match`. On a match `ext4_check_dir_entry` decides (3). The next entry is at `de + rec_len` (decoded) |
| `ext4_match`: unused entry | `de->inode == 0`: false |
| casefolded dir (`IS_CASEFOLDED`) and (not encrypted, or key present) | encrypted and `sb_no_casefold_compat_fallback` and a folded name exists and `fname->hinfo.hash != EXT4_DIRENT_HASH(de)` or minor hash differs: false (1433-1437). Else `generic_ci_match(parent, usr_fname, &cf_name, de->name, name_len) > 0` (1444-1446) |
| otherwise (plain, or encrypted casefolded without key) | `fscrypt_match_name` (fname.c:434-454): `de_name_len != disk_name.len` false, else `memcmp`; for a very long no-key name (no `disk_name`): the first 149 bytes and the SHA-256 of the rest must match |

No tie-break between equal names: the first match in scan order wins; the readdir shows both (INV-DIR-8040).
In an encrypted casefolded directory **without** the no-compat flag the stored hash is never compared (EXT4-VAL-DIR-014); only readdir order uses it (5.4, `htree_dirblock_to_tree` 1084-1091; linear readdir dir.c:305-307).

### 7.3 Filename setup: `ext4_fname_setup_filename`/`prepare_lookup` (fs/ext4/crypto.c:22-57)

`fscrypt_setup_filename` (fname.c:342-417), then `ext4_fname_setup_ci_filename` (namei.c:1362-1397). Table in 11 and 10.

## 8. After the lookup: `ext4_lookup` (namei.c:1762-1815) and `ext4_get_parent` (1818-1839)

| # | Line | Condition | Outcome |
|---|---|---|---|
| 1 | 1768 | `name length > 255` | `-ENAMETOOLONG` |
| 2 | 1771-1773 | `ext4_lookup_entry` error | returned |
| 3 | 1778-1781 | `!ext4_valid_inum(sb, ino)`: not (`ino == 2` or `s_first_ino <= ino <= s_inodes_count`) (ext4.h:1923-1928) | `EXT4_ERROR_INODE "bad inode number"`, `-EFSCORRUPTED`. Applies to inode numbers 1 and 3..`s_first_ino - 1` and above `s_inodes_count` |
| 4 | 1782-1786 | `ino == dir->i_ino` | `EXT4_ERROR_INODE "linked to parent dir"`, `-EFSCORRUPTED` (line present in v7.3; its introduction release not traced) |
| 5 | 1787 | `ext4_iget(sb, ino, EXT4_IGET_NORMAL)` | 2 above: a quota or orphan-file inode number >= `s_first_ino` is refused by `is_special_ino` (inode.c:5334-5343), `-EFSCORRUPTED` with report |
| 6 | 1788-1793 | iget returned `-ESTALE` (stored link count 0 on a non-orphan-cleanup path, 2 #4) | `EXT4_ERROR_INODE "deleted inode referenced"`, `-EFSCORRUPTED` |
| 7 | 1794-1802 | encrypted parent, child is dir or symlink, `!fscrypt_has_permitted_context` | `ext4_warning`, `-EPERM` |
| 8 | 1814 | `d_splice_alias(inode, dentry)` | a directory with an existing non-root alias that is an ancestor of the new dentry: `-ELOOP` and a ratelimited `pr_warn` "would have caused loop" (dcache.c:3257-3272), no `errors=` policy; a directory with an existing alias that is not an ancestor: the alias is moved (`__d_unalias`, 3273-3281), lookup succeeds, no ext4 error; a root alias (IS_ROOT) is `__d_move`d in (3282-3291) |
| `ext4_get_parent` | 1824-1838 | `ext4_find_entry(".." )` error returned; not found `-ENOENT`; `!ext4_valid_inum(ino)` `EXT4_ERROR_INODE "bad parent inode number"`, `-EFSCORRUPTED`; else `d_obtain_alias(ext4_iget(..., NORMAL))` | |

`ext4_lookup` never tests the entry's `file_type` against the inode or the `..` entry against the parent. The VFS resolves `.` and `..` of a path from dentries (`follow_dotdot_rcu`,
fs/namei.c:2155 and the path_equal root test at 2159), so ext4 is asked for `..` only by `ext4_get_parent` (NFS export). The `..` inode number of a directory read by readdir is emitted as stored.

## 9. Directory hash (`fs/ext4/hash.c`)

| Item | Fact | Mark |
|---|---|---|
| entry | `ext4fs_dirhash` (314-343): if `len != 0` and the directory is casefolded and (not encrypted or key present): `utf8_casefold` into a `PATH_MAX` (4096) buffer; on failure (`dlen < 0`) the **raw name** is hashed (`opaque_seq`, 330-332, 340); else the folded bytes are hashed | traced |
| seed | 231-239: default words `0x67452301 0xefcdab89 0x98badcfe 0x10325476`; replaced by the 4 seed words only if **any** word is nonzero. An all-zero `s_hash_seed` therefore equals the default seed. Legacy hash ignores the seed | traced |
| versions | `LEGACY` (0, signed chars), `HALF_MD4` (1), `TEA` (2), 3/4/5 the unsigned versions, `SIPHASH` (6) (ext4.h:2648-2655). From a root only 0, 1, 2 reach `__ext4fs_dirhash` (6.2); `s_hash_unsigned` (0 or 3) is added when the version is `<= 2` (namei.c:820-821) | traced |
| input blocks | half_md4: `while (len > 0)`: `str2hashbuf(p, len, in, 8)`, transform, `len -= 32` (253-261); tea: 4 words, `len -= 16` (270-278). A name of exactly 16 (tea) or 32 bytes (half_md4) takes one round; one byte more takes a second round whose pad word is built from the remaining length (`pad = len | len<<8 | ...`, 142-143, 175-176) | traced |
| signedness | signed variants add sign-extended `char`s (149-159); unsigned add `unsigned char`s (182-195). They differ for bytes `>= 0x80` | traced |
| SIPHASH | needs the fscrypt dirhash key: `fscrypt_has_encryption_key(dir)` else `ext4_warning_inode "Siphash requires key"`, `-EINVAL` (282-292); hash = high 32 bits, minor hash = low 32 bits of `fscrypt_fname_siphash` (fname.c:467-475) | traced |
| result | `hash &= ~1` (306: bit 0 cleared, so the stored dx hash can carry the "continued" bit and a lookup hash never has it); `hash == 0xFFFFFFFE` (`EXT4_HTREE_EOF_32BIT << 1`, ext4.h:2675) becomes `0xFFFFFFFC` (307-308). Unknown version: hash and minor 0, `-EINVAL` (298-305) | traced |
| minor hash | half_md4 `buf[2]`, tea `buf[1]`, legacy 0 | traced |

## 10. Casefolding (fs/unicode, fs/libfs.c, namei.c)

| Step | Where | Fact | Mark |
|---|---|---|---|
| names validated | `__ext4_add_entry` namei.c:2378 -> `generic_ci_validate_strict_name` (fs.h:3380-3394) | casefolded dir and strict flag: `utf8_validate` (utf8-core.c:13-18, `utf8nlen(NFDI) < 0`) not 0: the add returns `-EINVAL` | traced |
| VFS hash | `generic_ci_d_hash` (libfs.c:1853-1867) | `utf8_casefold_hash` fails and strict: `-EINVAL` (the lookup of such a name fails before ext4); non-strict: 0, default hash | traced |
| VFS compare | `generic_ci_d_compare` (libfs.c:1799-1843) | byte-equal first, else `utf8_strncasecmp` | traced |
| folded name for lookup | `ext4_fname_setup_ci_filename` (namei.c:1362-1397) | not casefolded, or encrypted without key: no folded name (`cf_name.name = NULL`). Else `utf8_casefold(.., 255)`: `len <= 0` (invalid UTF-8, **or folded length 255 or more**, `utf8_casefold` utf8-core.c:109-118 returns -EINVAL when the 255-byte buffer is full before the NUL) -> `cf_name.name = NULL`, the setup still succeeds. Encrypted: SIPHASH hash computed over the folded name, or over the original name when none | traced |
| entry compare | `generic_ci_match` (libfs.c:1896-1949) | encrypted: decrypt the entry name first. Exact byte equality first (1933-1935); else folded-name compare `utf8_strncasecmp_folded` if a folded name exists, else the streaming `utf8_strncasecmp(name, dirent)` (1937-1940). `res < 0` (an invalid-UTF-8 name on either side) and strict: logs "Directory contains filename that is invalid UTF-8" and returns 0 (no match); non-strict: `!res` is 0, no match. Returns `!res` otherwise | traced |
| normalisation | `utf8ncursor` / `utf8byte` (utf8-norm.c:420-587), `UTF8_NFDICF` tables of version 12.1.0 | canonical decomposition + case fold. A code point with an empty decomposition (the Default_Ignorable ones) is **dropped** from the folded stream (519-525); NFC and NFD spellings produce the same stream; Hangul syllables U+AC00..U+D7A3 are decomposed by `utf8hangul` (257-292) called from `utf8nlookup` (365-366); a code point newer than the table age has CCC 0 and is emitted as it is (512-514); a code point with no leaf is invalid (`utf8byte` returns -1, 507-508): surrogates, overlong forms, > U+10FFFF. A NUL byte ends the string (`*s == '\0'`, 484; `utf8nlen` 393) | traced; the trie content (which code points are unassigned, which are Default_Ignorable in v7.3's `utf8data.c_shipped`) not read: unobserved |
| hash for the dx index | `ext4fs_dirhash` (9) | folded bytes, so case and canonical variants hash alike; raw bytes for names the fold refuses | traced |
| lookup fallback | namei.c:1572-1578 (7.1) | a casefolded directory without the no-compat flag scans linearly after an indexed miss: this finds a name whose stored dx hash was made with a different fold than the current one | traced |
| flag bits | `s_encoding_flags` | bit 0 strict, bit 1 no-compat-fallback; others never read (1) | traced |
| `ext4_readdir`/store | | names are emitted as stored; no folding at listing | traced |

## 11. Encrypted names (fs/crypto/fname.c, hooks, ext4 callers)

| Step | Where | Fact | Mark |
|---|---|---|---|
| key | `fscrypt_prepare_readdir`, `fscrypt_setup_filename` (fname.c:342-417) | unsupported policy is treated as no key | key setup not read: unobserved |
| name < 16 bytes | `fscrypt_fname_disk_to_usr` fname.c:283-284 | not `.`/`..` and `iname->len < 16`: `-EUCLEAN`; readdir and htree readdir return it | traced |
| with key | fname.c:286-287 | `fname_decrypt`: `oname->len = strnlen(oname->name, iname->len)` (162): the plaintext ends at the first NUL | traced |
| no key | fname.c:299-315 | `struct fscrypt_nokey_name`: `dirhash[2]` (hash, minor hash), then up to 149 ciphertext bytes; longer ciphertext: the first 149 bytes plus the SHA-256 of the rest (60-64, 302-312). base64url, no padding. 149 bytes -> 8 + 149 = 157 decoded bytes, 210 characters; more than 149 -> 189 decoded bytes, 252 characters. The hash words: stored dirent hash when the dir is casefolded, 0 (linear readdir) or the computed dx hash over the ciphertext (htree readdir) otherwise | traced |
| lookup without key | fname.c:377-412 | `!lookup`: `-ENOKEY`; the name longer than 252 characters: `-ENOENT`; decoded length below 9 or between 149+9 and 189 exclusive: `-ENOENT`; the dirhash words become the lookup hash; for a short name `disk_name` is the ciphertext, which `fscrypt_match_name` compares byte-wise | traced |
| names with `/` and NUL | | ciphertext bytes are compared as they are; no ext4 test rejects `/` or NUL inside an entry; the `'/'` test is in `filldir64` and sees the *presented* (decoded) name | traced |
| hash for an enc+cf entry | | `EXT4_DIRENT_HASHES(de)` at `(8 + name_len + 3) & ~3` (ext4.h:2539-2545); with `name_len` 255 offset 264, with 16 offset 24; `rec_len` of the entry is `ext4_dir_rec_len(name_len, dir)` = 272 and 32 | traced |
| context | `ext4_lookup` namei.c:1794-1802 | 8 #7 | traced |

## 12. Inline directories (fs/ext4/inline.c)

| Item | Fact | Mark |
|---|---|---|
| definition | `ext4_has_inline_data` (ext4.h:3823-3827) = INLINE_DATA flag **and** `i_inline_off != 0`; `i_inline_off` is set only when a `system.data` entry is found in the inode body (inline.c:143-180); size = 60 + the value size (inline.c:27-33, 172-175). The flag without the xattr is **not** inline data | traced |
| readdir | `ext4_read_inline_dir` (1388-1526): the 60 bytes of `i_block` and the xattr value are copied into **one buffer** (`ext4_read_inline_data`, 182-219); `.` is synthesised (inode of the dir), `..` takes `i_block[0]` (1429, 1496), entries start at buffer byte 4 (`EXT4_INLINE_DOTDOT_SIZE`). `ctx->pos` counts as in a block dir (extra offset 20). Each entry: `ext4_check_dir_entry(buf = dir_buf, size = inline_size)` -> failure: stop, return 0. The first `ctx->pos + 12 > extra_size` stops silently (1507-1508). An entry may run across the 60-byte boundary here | traced |
| lookup | `ext4_find_inline_entry` (1610-1671): **two separate** searches: `i_block + 4` for 56 bytes, then the xattr value; an entry that crosses byte 60 is cut by `dlimit` and never matched | traced |
| dx readdir | `is_dx_dir` is true for inline data (dir.c:53): `ext4_htree_fill_tree` -> `ext4_inlinedir_to_tree` (1267-1378): hash order, same check | traced |
| `i_size` | not used by inline readdir or lookup (the size is `i_inline_size`); `i_size` is only range-checked at iget (2 #6) | traced |
| `empty_inline_dir` (1756-1817) | `i_block[0]` (parent) zero: warning "no `..'", not empty; entries checked with `ext4_check_dir_entry` (failure: warning, not empty); a live entry: not empty | traced |
| `..` lookup | `__ext4_find_entry` takes the inline branch first (namei.c:1542-1550) and `ext4_find_inline_entry` does not synthesise `..` | traced code; the runtime effect on `ext4_get_parent` is a lead |

## 13. Symlinks (fs/ext4/symlink.c, inode.c)

| Item | Fact | Mark |
|---|---|---|
| fast or slow | `ext4_inode_is_fast_symlink` (inode.c:151-164). Without `ea_inode`: `ea_blocks = i_file_acl ? cluster_size >> 9 : 0`; an inode with inline data (flag + xattr) is **not** fast (157-158); else fast when `S_ISLNK` and `i_blocks - ea_blocks == 0`. With `ea_inode`: fast when `S_ISLNK`, `i_size != 0` and `i_size < 60`, **whatever the inline flag or i_blocks** | traced |
| fast read | iget (2 #11): `i_size` in 1..59 and `strnlen(i_data, i_size + 1) == i_size` else `-EFSCORRUPTED` at iget; `simple_get_link` returns `i_link` = `i_data` (symlink.c:131-136). A fast symlink that owns an xattr block (`i_file_acl`, `i_blocks` = the block) is fast by the arithmetic above; an `i_blocks` that does not match makes it slow | traced |
| slow read | `ext4_get_link` (symlink.c:73-115): `ext4_bread(inode, 0)` (101-109; walk mode without a dentry: `ext4_getblk` CACHED_NOWAIT, NULL/err -> `-ECHILD`, 93-100); `bh == NULL` (hole at block 0): `EXT4_ERROR_INODE "bad symlink."`, `-EFSCORRUPTED`; then `nd_terminate_link(b_data, i_size, blocksize - 1)` (112): writes a NUL at `min(i_size, blocksize - 1)` into the **buffer** (include/linux/namei.h, `git show v7.3:include/linux/namei.h`). So the target is the bytes up to the first NUL, cut at `i_size` or at `blocksize - 1`. A target of exactly `blocksize` bytes (`i_size == blocksize`) loses its last byte (replaced by NUL). Only block 0 is read; `i_blocks` and any later block are not consulted. No check that `i_size` matches the string | traced |
| slow, mapping | extent or block map: through `ext4_bread` -> `ext4_map_blocks`; iget runs `ext4_ext_check_inode` or `ext4_ind_check_inode` for a non-fast, non-inline symlink (inode.c:5583-5594); whether block 0 lies inside the volume: not read | unobserved (mapping trace) |
| inline | symlink.c:83-91: `ext4_read_inline_link` (inline.c:1528-1555): reads `ext4_get_inline_size` bytes (60 + value size), `nd_terminate_link(link, i_size, ret)`. So the target is cut at `i_size` or at the bytes read. With the INLINE_DATA flag but **no** `system.data` entry the inode is not inline (12); a 60-byte target in `i_block` then takes the fast path and fails the length test (`i_size >= 60`, 2 #11) on a volume without `ea_inode`; on an `ea_inode` volume `i_size 60` is slow and block 0 is read (a hole: "bad symlink") | traced |
| inline plus xattr block | `ext4_inode_is_fast_symlink` returns 0 before it looks at `i_blocks` (inode.c:157-158); the read is `ext4_read_inline_link` whatever `i_file_acl` holds; iget still validates `i_file_acl` first (2 #8). On an `ea_inode` volume the inline test is absent (162-163) and `i_size < 60` makes it fast | traced |
| encrypted symlink | iget does not test the length (2 #11); `ext4_encrypted_get_link` (symlink.c:26-56): fast: `i_data`, max 60; slow: `ext4_bread(0)` (hole: "bad symlink" `-EFSCORRUPTED`), then `fscrypt_get_symlink` (not read) | traced; fscrypt part unobserved |
| bytes | the string is not decoded or normalised; a fast target cannot hold NUL (`strnlen`); a slow one stops at the first NUL | traced |
| link count | a symlink with `i_links_count 0` is refused at iget with `-ESTALE` (2 #4) except in orphan cleanup | traced |

## 14. Link counts, `rmdir`, `unlink`, `rename`, `link` (reader-side facts the inputs state)

| Item | Where | Fact | Mark |
|---|---|---|---|
| count read | iget `set_nlink(le16 i_links_count)` (inode.c:5439) | no comparison with the number of entries or subdirectories on any read path (searched fs/ext4 namei.c, dir.c, inode.c for `i_nlink` users in lookup/readdir: none) | traced for the files read |
| `EXT4_LINK_MAX` 65000 | ext4.h:328; `ext4_link` namei.c:3500-3501 | `inode->i_nlink >= 65000`: `-EMLINK` when **adding** a link; no read test | traced |
| directory counts | `EXT4_DIR_LINK_MAX` (ext4.h:2642-2643): `i_nlink >= 65000 && !(dir_nlink && is_dx)` -> `-EMLINK` in `ext4_mkdir` (namei.c:3004-3005), rename (3907, 4142-4143); `ext4_inc_count` (2761-2767): `is_dx` and (`> 65000` or `== 2` after the increment) sets 1; `ext4_dec_count` (2773-2777): drops only if not a directory or `> 2`. `dir_nlink` is tested only on those add paths | traced |
| `rmdir` | `ext4_rmdir` (3138-3226) | `de->inode != inode->i_ino`: `-EFSCORRUPTED` (3168-3170); `!ext4_empty_dir`: `-ENOTEMPTY`; after the delete, `!EXT4_DIR_LINK_EMPTY` (count not 1 or 2): `ext4_warning_inode` "empty directory has too many links" (no policy), then `clear_nlink` | traced |
| `ext4_empty_dir` | namei.c:3065-3136 | inline: `empty_inline_dir`. `i_size < 24`: `EXT4_ERROR_INODE "invalid size"`, false. Block 0 through `ext4_read_dirblock(.., EITHER)` (error: false). First entry: `ext4_check_dir_entry` (an error report) or inode != own or `name_len != 1` or name != `.`: `ext4_warning_inode "directory missing '.'"`, false. Second: check, `inode == 0`, `name_len != 2`, name != `..`: warning "directory missing '..'", false. Then every later entry in every block (a hole is skipped, 3117-3120): check failure or `inode != 0`: false | traced |
| `unlink` | `__ext4_unlink` (3228-3299) | entry found by name must carry the same inode number or the unlink is a silent no-op (`goto out_bh`, 3249-3258); `i_nlink == 0`: `ext4_warning_inode "Deleting file ... with no links"` and the count is **not** dropped; then orphan add. The inode must already be in memory, which a stored count of 0 prevents (8 #6) | traced |
| rename of a directory to another parent | `ext4_rename_dir_prepare` (3594-3612) with `is_cross`: `ext4_get_first_dir_block` (3527-3574): block 0 read as `EITHER`; entry check or `inode != own` or name != `.`: `EXT4_ERROR_INODE "directory missing '.'"`, `-EFSCORRUPTED`; second entry check/`inode == 0`/name != `..`: `"directory missing '..'"` `-EFSCORRUPTED`; both are `ext4_error`s. Then **`parent_de->inode != ent->dir->i_ino`: `-EFSCORRUPTED` with no message** (3607-3608). A rename inside the same parent does not read `..` (3599-3600) | traced |
| rename: moving a dir over an existing entry | namei.c:3900-3909 | `!ext4_empty_dir(new.inode)`: `-ENOTEMPTY` | traced |
| `ext4_setent` | 3643-3668 | copies the old entry's type byte into the target entry only when `filetype` is set (3654-3655) | traced |

## 15. Add-entry paths the inputs name (write side)

| Item | Where | Fact |
|---|---|---|
| `ext4_append` | namei.c:53-102 | `s_max_dir_size_kb` and `i_size >> 10 >= s_max_dir_size_kb`: `-ENOSPC`; `ext4_map_blocks(NULL, inode, &map, 0)` at `i_size / blocksize`: mapped (return > 0): `EXT4_ERROR_INODE "Logical block already allocated"`, `-EFSCORRUPTED` (75-81) |
| `ext4_find_dest_de` | 2037-2068 | per entry up to the slot: `ext4_check_dir_entry` (failure `-EFSCORRUPTED`), `ext4_match` true: `-EEXIST`, room test `(de->inode ? rlen - nlen : rlen) >= reclen` with `reclen = ext4_dir_rec_len(name_len, dir)`; else `-ENOSPC`. Only entries up to the first slot are examined, so a duplicate in a later position or another block is not seen |
| linear add | 2412-2438 | each block through `ext4_read_dirblock(.., DIRENT)`: a hole (NULL) is **filled** with a new block (2415-2419); block 0 unmapped is `-EFSCORRUPTED` (4.1 #3); `-ENOSPC` from a full block moves on; a one-block dir on a `dir_index` volume is converted by `make_indexed_dir` (2430-2436), which first runs `ext4_check_dx_root` (2161-2205) |
| indexed add | 2475+ | `dx_probe` (6); the leaf read as `DIRENT_HTREE`; split logic 2514-2545 (`levels == ext4_dir_htree_level(sb)` and no free slot above: `ext4_warning` and `-ENOSPC`) |
| strict names | 2378 | 10 |

## 16. Fields and states read without a check ("Not checked")

| Field or state | Where it is used | Pointer |
|---|---|---|
| dirent `file_type` | reported as `d_type` (`>= 8` or no `filetype`: unknown); never compared with the inode; copied by rename | dir.c:295, ext4.h:3030; namei.c:3654 |
| dirent `inode` below `s_first_ino` (1, 3..10) and not the root | readdir emits it; `ext4_lookup` refuses it (8 #3) | dir.c:105-107 (upper bound only) |
| `.` and `..` names, `name_len`, `rec_len` 12, inode of `.` | linear readdir emits what is stored (only the generic entry check); htree readdir takes entry 1 and entry 2 of block 0 as `.` and `..` without a check; the VFS does not ask ext4 for them | dir.c:275-329; namei.c:1199-1220 |
| byte after the name of `.` and `..` | read only by `is_fake_dir_entry` (`name[1]`); no test rejects a value. In an encrypted casefolded directory a `.` whose next byte is not `0` or `.` is **not fake**, so test 1 needs `rec_len >= 20` and a 12-byte `.` fails | dir.c:59-69, 92 |
| names `.` or `..` after the first two, `'/'`-free names, NUL in names | emitted as stored; `/` and zero length fail in `filldir64` only | readdir.c:155-162 |
| `rec_len` 0 and 65535 | decode to the block size at every block size. On a first entry past block 0 this passes tests 1-6; a later entry with it fails test 4 ("overrun"); a `.` that fills the block fails test 7 | ext4.h:2616 |
| dx_root `.`/`..` `rec_len` shape | not read by lookup, readdir (`dx_probe` reads `info` at the fixed offset 24 and entries at `info + info_length`); read by `get_dx_countlimit` (csum) and `ext4_check_dx_root` (conversion only); rename and NFS parent run the entry check on them | namei.c:854-855, 412-439, 2161; 3558 |
| dx_root `reserved_zero` | read only by `get_dx_countlimit` (csum on) | namei.c:429 |
| dx_root `info_length` | defines where the entries start and the expected limit | namei.c:854-863 |
| dx_root `unused_flags` bits 1-7 | ignored (only bit 0 tested) | namei.c:835 |
| dx `dt_reserved` | covered by the checksum, value never tested | namei.c:451-453, 480 |
| hash ordering of dx_entries, leaf names against their range, blocks named twice, unreferenced blocks | not read | 6 |
| directory link counts, subdirectory counts | not read | 14 |
| stored `ext4_dir_entry_hash` of an enc+cf entry on a volume without no-compat flag | used for readdir order and the cookie, never compared with the name | namei.c:1084-1091, 1433-1437 |
| `s_encoding_flags` bits other than 0, 1 | copied, never read | super.c:4691 |
| `s_flags` signedness bits when `dir_index` is off | never read | super.c:5283 |
| slow-symlink and inline-symlink `i_size` against the stored string | the string is cut at `i_size`, no comparison | symlink.c:112; inline.c:1549 |
| directory `i_blocks`, number of mapped blocks | not compared with `i_size` (readdir walks to `i_size`; lookup walks `i_size >> bits` blocks) | dir.c:176; namei.c:1580 |
| `i_size` of a directory above 4 GiB without `large_dir` | the high word is ignored (`ext4_isize`) | ext4.h:3529-3538 |

## 17. Index: record ID -> section

Sections named as above. "not covered" lines give the reason.

| Record | Section |
|---|---|
| EXT4-VAL-CASEFOLD-001 | 1 (encoding init), 10 |
| EXT4-VAL-CASEFOLD-001 | 10 (strict: add 2378, d_hash 1864, match 1944), 0.2 |
| EXT4-VAL-CASEFOLD-001 | 7.1 (1572), 7.2 (1433-1437), 10 |
| EXT4-VAL-CASEFOLD-003 | 10, 7.2, 8 |
| EXT4-VAL-CASEFOLD-002 | 9 (entry 323-339), 6 #4, 10 |
| EXT4-VAL-CASEFOLD-011 | 9, 10 (invalid names), 7.2 |
| EXT4-VAL-CASEFOLD-003 | 10 (normalisation, Default_Ignorable, canonical forms), 7.2, 15 (EEXIST) |
| EXT4-VAL-CASEFOLD-012 | 10 (normalisation); which code points are unassigned in the shipped table: not covered (table not read) |
| EXT4-VAL-CASEFOLD-004 | 3 (`ext4_dir_rec_len`), 5.2, 5.4, 11 |
| EXT4-VAL-CASEFOLD-005 | 6 #3, 9 (SIPHASH), 11 |
| EXT4-VAL-CASEFOLD-009 | 10 (fold buffer 255, `generic_ci_match` streaming), 9 |
| EXT4-VAL-CASEFOLD-006 | 10 (`utf8hangul`), 9 |
| EXT4-VAL-CASEFOLD-007 | 7.1, 10 (lookup fallback), 9 |
| EXT4-VAL-CASEFOLD-008 | 3, 11 (hash position), 5.2 |
| EXT4-VAL-CASEFOLD-009 | 10 (fold buffer), 9 |
| EXT4-VAL-CASEFOLD-010 | 10 |
| EXT4-VAL-CASEFOLD-004 | 3, 11 |
| EXT4-SB-053 | 1 (`s_encoding_flags`) |
| EXT4-VAL-DIR-003 | 3 (`name_len` u8, type byte), 5.3 (`get_dtype`) |
| EXT4-VAL-DIR-004 | 5.3 |
| EXT4-VAL-DIR-004 | 5.3 |
| a removed case | 5.1 (one block: hash order), 5.4, 14 (`ext4_empty_dir`) |
| EXT4-VAL-DIR-005 | 4.2, 5.2, 5.4 |
| EXT4-VAL-DIR-007 | 5.2, 5.4, 7.2 |
| EXT4-VAL-DIR-006 | 5.2 (walk by `rec_len`), 7.2 |
| EXT4-VAL-DIR-006 | 5.2, 7.2 |
| EXT4-VAL-DIR-007 | 5.2, 5.4 (inode 0 skipped) |
| EXT4-VAL-DIR-008 | 5.2, 5.4 |
| EXT4-VAL-DIR-006 | 5.2, 7.2 |
| a removed case | 5.2; the next create (15) |
| EXT4-VAL-DIR-009 | 3 (decode), 4.1 #5 |
| EXT4-VAL-DIR-010 | 3 (decode), 4.1 #5, 16 |
| EXT4-VAL-HTREE-003 | 5.1 (linear when more than one block and no INDEX_FL), 7.1 |
| EXT4-VAL-EXTENT-001 | 8 (the driver never reads `lost+found`: searched `fs/ext4`, only a comment in crypto.c:140-142 and `s_lpf_ino` in ext4.h:1482); inode type checks: 2 |
| a removed case | 8 (VFS resolves `..` at the root, fs/namei.c:2155-2159); the stored `..` number: 16 |
| EXT4-VAL-DIR-012 | 12 |
| EXT4-VAL-DIR-007 | 5.2, 5.4, 6, 7.1, 7.2 |
| a removed case | 8 (no `lost+found` lookup in the driver) |
| EXT4-VAL-DIR-013 | 5.2 (readdir/lookup side, holes, mapping calls). Block-pointer resolution (`ext4_map_blocks`, `ext4_ind_map_blocks`) and `ext4_ind_check_inode` content: not covered (mapping trace; 2 #9) |
| EXT4-DMG-DIR-015 | 5.2 (stops at `i_size`), 15 (`ext4_append` 75-81) |
| EXT4-GRD-DIR-016 | 3 (tests 1, 3 with the hash bytes), 5.2, 7.2, 15 (`ext4_find_dest_de`) |
| EXT4-VAL-DIR-014 | 7.2, 5.4, 5.2 |
| a removed case | 8 (the driver never reads `lost+found`) |
| EXT4-NAME-003 | 3 (`name_len` u8), 5.2 |
| EXT4-VAL-DIR-009 | 3 (decode), 4.1 #5, 4.3 |
| EXT4-VAL-DIR-009 | 3 (decode), 4.1 #5, 4.3 |
| EXT4-VAL-DIR-011 | 5.3 |
| EXT4-VAL-HTREE-018 | 5.1, 5.2, 7.1, 4.2 (index blocks read as leaves fail their checksum when metadata_csum is on) |
| EXT4-VAL-HTREE-003 | 5.1, 7.1 |
| EXT4-VAL-HTREE-004 | 6, 7.1, 5.4 |
| EXT4-VAL-HTREE-005 | 6 #7, #8; 15 (the split, not a read check) |
| EXT4-VAL-HTREE-006 | 6 #6, #11, #12 |
| EXT4-VAL-HTREE-007 | 6 #6 (`large_dir` limit, 2 without: refused, linear) |
| EXT4-VAL-HTREE-008 | 2 #6, 16 (`ext4_isize`) |
| EXT4-VAL-HTREE-019 | 9, 6 #2, #4 |
| EXT4-VAL-HTREE-009 | 7.1 (`ext4_htree_next_block` 1012-1015) |
| EXT4-VAL-HTREE-010 | 9 (input blocks) |
| EXT4-VAL-HTREE-011 | 9 (seed) |
| EXT4-VAL-HTREE-004 | 9 (seed) |
| EXT4-VAL-HTREE-012 | 6 (`dx_get_block` mask) |
| EXT4-VAL-HTREE-013 | 6 #7, 4.3, 16 |
| EXT4-VAL-HTREE-006 | 6 #8 (count 1 accepted, count 0 refused) |
| EXT4-VAL-HTREE-005 | 6 #8 (read side: count equal to limit passes); the split logic is write side: 15 (2514-2545) |
| EXT4-VAL-HTREE-005 | 6 #7 (`dx_root_limit` with csum), 4.3 |
| EXT4-DMG-HTREE-017 | 6, 5.4 (index walk), 7.1 |
| EXT4-VAL-CSUM-010 | 4.3, 16 |
| EXT4-VAL-HTREE-018 | 5.1, 5.2, 7.1, 4.2 |
| EXT4-VAL-HTREE-018 | 4.2 (readdir: error and skip; lookup: `__ext4_find_entry` 1622-1632, not `ext4_read_dirblock`), 7.1 |
| EXT4-VAL-HTREE-014 | 6 #12 |
| EXT4-VAL-HTREE-015 | 6 #12, 6 caller table |
| EXT4-VAL-HTREE-016 | 9 (result clamp), 7.1 |
| EXT4-HTREE-017 | 6 #5, 16 |
| EXT4-LINK-001 | 14 (count read), 7.2 |
| EXT4-VAL-LINK-001 | 14 (`EXT4_LINK_MAX` only on add) |
| a removed case | 14 (count read) |
| EXT4-VAL-LINK-002 | 14 |
| EXT4-VAL-LINK-002 | 14 (rmdir `EXT4_DIR_LINK_EMPTY` accepts 1 and 2) |
| EXT4-VAL-LINK-002 | 14 (`dir_nlink` only on add paths) |
| EXT4-VAL-LINK-003 | 2 #4, 8 #6, 14 |
| a removed case | 8 (`ext4_get_parent`), 14 (rename dir prepare, 3607-3608) |
| EXT4-VAL-NAME-001 | 7.2, 5.2 |
| EXT4-VAL-NAME-001 | 7.2, 3 (`name_len` u8); `statfs` `f_namelen`: not covered (statfs not read) |
| EXT4-NAME-003 | 3, 5.2 |
| EXT4-VAL-NAME-002 | 7.2 (byte compare, no casefold) |
| EXT4-VAL-NAME-003 | 7.2, 5.3 |
| EXT4-VAL-NAME-004 | 7.2 |
| EXT4-VAL-NAME-005 | 5.3, 7.2 |
| EXT4-VAL-NAME-006 | 7.2, 7.1 (`.`/`..` test needs `name[1]` of `'.'` or NUL: `...` and `. ` and `.a` are not it) |
| a removed case | 8 (VFS resolves `.`), 5.2, 16 |
| a removed case | 8, 5.2, 16 |
| EXT4-VAL-NAME-007 | 11, 5.3 |
| EXT4-NAME-012 | 11 |
| EXT4-VAL-NAME-008 | 11 |
| EXT4-VAL-SYMLINK-001 | 13 (fast), 2 #11 |
| EXT4-VAL-SYMLINK-002 | 13 (fast, 59), 2 #11 |
| EXT4-VAL-SYMLINK-003 | 13 (slow) |
| EXT4-VAL-SYMLINK-003 | 13 (slow read); extent mapping: not covered |
| EXT4-VAL-SYMLINK-004 | 13 (slow read); block map: not covered |
| EXT4-VAL-SYMLINK-005 | 13 (`nd_terminate_link`, blocksize - 1) |
| EXT4-VAL-SYMLINK-006 | 13 (fast with xattr block) |
| EXT4-VAL-SYMLINK-007 | 13 (`ea_inode` test) |
| EXT4-VAL-SYMLINK-008 | 13 (inline), 12 |
| EXT4-VAL-SYMLINK-003 | 13 (slow) |
| EXT4-VAL-SYMLINK-009 | 13 (bytes) |
| EXT4-VAL-SYMLINK-010 | 13 (`i_size == blocksize`) |
| EXT4-VAL-SYMLINK-011 | 13 (inline flag without `system.data`), 12 |
| EXT4-VAL-SYMLINK-012 | 13 (inline plus xattr block) |
| EXT4-GRD-DIR-016 | 3 tests 1-3, 5.2, 7.2, 15 |
| EXT4-GRD-DIR-017 | 3 test 4, 5.2, 5.4, 7.2 |
| EXT4-GRD-DIR-017 | 3 test 5, 5.2 (264-273), 5.4 |
| EXT4-GRD-DIR-018 | 3 test 6, 8 #3, #5, 2 #1 |
| EXT4-INV-DIR-005 | 3 test 7 (readdir, rmdir), 14 |
| EXT4-GRD-LINK-006 | 5.2, 5.1 (htree takes the first entry as `.`), 14 (`ext4_empty_dir`, `ext4_get_first_dir_block`) |
| EXT4-VAL-DIR-019 | 16 (`name[1]` of `.`, enc+cf case), 3 (`fake`) |
| EXT4-GRD-LINK-006 | 5.2, 14 |
| EXT4-INV-DIR-009 | 8 (`ext4_get_parent`), 14 (rename 3607), 3 test 6 |
| EXT4-INV-DIR-010 | 5.2, 16 |
| EXT4-INV-DIR-011 | 5.3 |
| EXT4-GRD-DIR-020 | 5.3 |
| EXT4-VAL-DIR-021 | 5.3, 14 (`ext4_setent`) |
| EXT4-INV-DIR-014 | 4.1, 4.2, 15 |
| EXT4-CHK-DIR-022 | 4.2 |
| EXT4-VAL-DIR-023 | 3 (decode), 16 |
| EXT4-INV-DIR-017 | 2 #10 |
| EXT4-GRD-DIR-016 | 3 tests 1 and 3, 5.2, 7.2, 15 |
| EXT4-INV-DIR-019 | 7.2 (1433-1437), 7.1 (1572), 15 |
| EXT4-INV-DIR-020 | 7.2, 5.2, 15 (`ext4_find_dest_de`) |
| EXT4-DMG-DIR-024 | 5.2 (holes and negative mapping returns), 7.1 (hole skipped), 4.1 #3, 15 |
| EXT4-VAL-HTREE-023 | 2 #7 |
| EXT4-INV-HTREE-002 | 2 #7, 16 |
| EXT4-INV-HTREE-003 | 4.3, 6 #7, 16, 6 caller table |
| EXT4-CHK-HTREE-024 | 6 #2, caller table |
| EXT4-CHK-HTREE-024 | 6 #3, caller table |
| EXT4-CHK-HTREE-024 | 6 #5, caller table |
| EXT4-GRD-HTREE-025 | 6 #6, caller table |
| EXT4-GRD-INODE-033 | 16 (`ext4_isize`), 2 #6 |
| EXT4-GRD-HTREE-026 | 6 #7, #12, 4.3 |
| EXT4-GRD-HTREE-026 | 6 #8, 4.3 (count past the limit and the checksum) |
| EXT4-CHK-HTREE-027 | 4.3, 4.1 #8, caller table |
| EXT4-GRD-HTREE-028 | 4.1 #1, 6 #11, 7.1 |
| EXT4-INV-HTREE-013 | 6 #9, 16 |
| EXT4-INV-HTREE-014 | 6, 16 |
| EXT4-INV-HTREE-015 | 5.4, 6, 16 |
| EXT4-GRD-HTREE-029 | 6 #10, caller table |
| EXT4-INV-HTREE-017 | 4.1 #6, 6 #11, 7.2 |
| EXT4-VAL-HTREE-020 | 1 (hash signedness) |
| EXT4-INV-HTREE-019 | 1 (`s_def_hash_version`) |
| EXT4-INV-HTREE-020 | 2 #12, 16 |
| EXT4-INV-HTREE-021 | 2 #12 |
| EXT4-CHK-SUPER-022 | 1 (`s_encoding`) |
| EXT4-GRD-HTREE-030, EXT4-DMG-HTREE-031 | 6, 4.3, 14 (rename dir prepare), 16 |
| EXT4-GRD-HTREE-032 | 4.1 #3, 6 #11, 7.1 (linear skips holes), 15 |
| EXT4-GRD-SYMLINK-018 | 13, 2 #11 |
| EXT4-INV-LINKS-002 | 13 (slow read, hole); block inside the volume: not covered (mapping trace) |
| EXT4-VAL-SYMLINK-019 | 2 #9, #11 |
| EXT4-INV-LINKS-004 | 2 #11 |
| EXT4-DMG-LINK-004 | 8 #6, 14 (`unlink`, rename) |
| EXT4-INV-LINKS-006 | 14 |
| EXT4-INV-LINKS-007 | 8 (inodes are reached by number from an entry, a handle, the orphan list, fixed numbers); orphan list and fast-commit replay readers: not covered |
| EXT4-DMG-LINK-005 | 8 #4, #8 |
| EXT4-GRD-LINK-006 | 8 #8 |
| EXT4-INV-LINKS-010 | 2 #4, 14 |
| EXT4-INV-LINKS-011 | 13 (slow read) |
