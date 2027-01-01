# Reader trace: the ext4 driver on inodes, xattrs and ACLs (linux v7.3)

Reader: linux `fs/ext4` at `v7.3` (reference reader). Scope: `__ext4_iget` and what it calls, xattr read/check/list, EA inodes, ACL decode,
the read side of ioctl and getattr. Not scope: extent-tree and block-map reads (mapping unit), directories, journal, superblock (pointers only
where an inode row depends on them), e2fsck (checker rows of the inputs are not settled here).

## 0. Notation

- Pointer shorthand, all `linux:...@v7.3` unless an `@tag` is shown: **I** `fs/ext4/inode.c`, **H** `fs/ext4/ext4.h`, **X** `fs/ext4/xattr.c`,
  **XH** `fs/ext4/xattr.h`, **A** `fs/ext4/acl.c`, **AH** `fs/ext4/acl.h`, **S** `fs/ext4/super.c`, **BV** `fs/ext4/block_validity.c`,
  **EX** `fs/ext4/extents.c`, **OR** `fs/ext4/orphan.c`, **IA** `fs/ext4/ialloc.c`, **IN** `fs/ext4/inline.c`, **IO** `fs/ext4/ioctl.c`,
  **FI** `fs/ext4/file.c`, **FC** `fs/ext4/fast_commit.c`, **NM** `fs/ext4/namei.c`, **PA** `fs/posix_acl.c`, **VN** `fs/namei.c`,
  **VX** `fs/xattr.c`, **RW** `fs/read_write.c`, **ST** `fs/stat.c`, **UN** `kernel/user_namespace.c`, **KD** `include/linux/kdev_t.h`.
  `X:254` = `linux:fs/ext4/xattr.c:254@v7.3`.
- Tags: **[T]** traced in code, **[D]** stated by a comment or doc in the tree, **[U]** unobserved (the code read does not settle it; the reason follows).
- Outcome words are the vocabulary of conventions section 3: `error-on-access`, `remount-ro`, `refuse-mount`, `warn-continue`, `reads-as-valid`, `not-detected`, `unobserved`.
- "stored extra" = `i_extra_isize` as read from disk (`ei->i_extra_isize` before I:5547). "in-memory extra" = after the substitution of 32 for a stored 0.
- Field offsets used below (struct ext4_inode, H:795-852): `i_extra_isize` 128, `i_checksum_hi` 130, `i_ctime_extra` 132, `i_mtime_extra` 136,
  `i_atime_extra` 140, `i_crtime` 144, `i_crtime_extra` 148, `i_version_hi` 152, `i_projid` 156, end 160. `EXT4_FITS_IN_INODE(f)` (H:869-873) is true when
  `offsetof(f) + sizeof(f) <= 128 + extra`, so a field needs extra >= 2 (extra_isize), 4 (checksum_hi), 8 (ctime_extra), 12 (mtime_extra), 16 (atime_extra),
  20 (crtime), 24 (crtime_extra), 28 (version_hi), 32 (projid) [T].

## 1. Error plumbing shared by every check below

| Step | Pointer | Fact |
|---|---|---|
| ext4_error_inode | S:840-873 `__ext4_error_inode` | If `ext4_emergency_state(sb)` is already set (forced shutdown or EMERGENCY_RO) it returns at once: no log, no policy. Otherwise logs (rate-limited), then `ext4_handle_error(sb, false, ...)`. A second error after the first remount-ro is therefore silent [T]. |
| ext4_handle_error | S:696-749 | Sets `s_mount_state |= EXT4_ERROR_FS` (703). With journal and not continue: `jbd2_journal_abort` (707). Saves error info and commits the superblock unless the bdev is read-only (710-726). `errors=panic` panics (733, unless `system_going_down`). `errors=continue` or already EMERGENCY_RO returns (738). Otherwise sets `EXT4_FLAGS_EMERGENCY_RO` (748) and logs "Remounting filesystem read-only"; `SB_RDONLY` is not set (comment 742-747) [T]. |
| errors= default | S:4444-4449 `ext4_set_def_opts` | `s_errors == 3` (panic) -> panic; `== 1` (continue) -> continue; any other value (including 2, 0, unknown) -> remount-ro. The mount option `errors=` (S:1746-1748) overrides. What mke2fs writes is not read here [U: e2fsprogs not in this unit]. |
| Return value | every site below | The checking function returns `-EFSCORRUPTED` (or `-EFSBADCRC` for checksums) whatever `errors=` says. So `error-on-access` is the return; `remount-ro` is a side effect that exists only under errors=remount-ro (and under any non-continue, non-panic `s_errors`); `errors=panic` replaces both by a panic [T]. |
| warnings | `ext4_warning`, `ext4_warning_inode`, `ext4_msg` | Log only. No `EXT4_ERROR_FS`, no policy. Sites that use them are marked "warning" below. |
| -ESTALE | I:5459, I:5382 | Returned without any log call: no `errors=` dependence [T]. |
| mount-time callers | S:5630-5642, S:5937-5947 | An iget error of the root or journal inode ends the mount whatever `errors=` is; `errors=panic` panics first inside `ext4_handle_error` [T]. |

## 2. `__ext4_iget` (I:5317-5701): order of checks on one inode

Entered with a flag set (H:3166-3173): NORMAL 0, SPECIAL 1, HANDLE 2, BAD 4, EA_INODE 8, NOWAIT 0x10. Callers in section 3. Checks run in this order; the first that fires decides.

| # | Pointer | Condition (operands, comparison) | Outcome | Switch / note |
|---|---|---|---|---|
| 1 | I:5334-5343 | `(!(flags&SPECIAL) && is_special_ino(sb,ino)) \|\| ino < 2 \|\| ino > s_inodes_count`. `is_special_ino` (H:3229-3238) = `(ino < EXT4_FIRST_INO && ino != 2)` or `ino` equals `s_usr/grp/prj_quota_inum` or `s_orphan_file_inum` | With HANDLE: `-ESTALE` (silent). Else `__ext4_error "iget: illegal inode #"` and `-EFSCORRUPTED` (errors= applies) | Reserved inodes below `s_first_ino` and the quota and orphan-file inodes are refused unless the caller passes SPECIAL [T]. `EXT4_FIRST_INO` = `s_first_ino` (rev 1) or 11 (rev 0) (H:355-361). |
| 2 | I:5363-5370 | Inode already in the inode cache (not `I_NEW`) | Only `check_igot_inode` (step 24) runs again; steps 3-23 are not repeated | A cached inode is not re-validated against disk: a corruption made after load is not seen until eviction [T]. |
| 3 | I:5375-5377, I:4884-4918 | `__ext4_get_inode_loc_noinmem`: `ino` outside 1..count again; `ext4_get_group_desc` NULL; inode-table block `<= s_first_data_block` or `>= blocks_count` | `-EFSCORRUPTED` with `ext4_error "Invalid inode table block"` for the table test; `ext4_get_group_desc` failing logs `ext4_error` (`linux:fs/ext4/balloc.c:279-299`) and gives `-EIO`; a failed read gives `-EIO` with `ext4_error_inode_block` | The table-block test is `<=`/`>=` on the start block of the table only [T]. |
| 4 | I:5380-5384 | `(flags&HANDLE) && i_links_count == 0 && i_mode == 0` | `-ESTALE`, before the checksum test | Only for file-handle lookups [T]. |
| 5 | I:5386-5400 | `s_inode_size > 128`: `128 + i_extra_isize > s_inode_size` **or** `(i_extra_isize & 3) != 0` (raw field, 16 bit) | `ext4_error_inode "iget: bad extra_isize"`, `-EFSCORRUPTED` | `==` is accepted: `128 + extra == inode size` is valid; 0 is valid; 2 fails (bit 1). For `s_inode_size == 128` the field is not read and extra = 0 [T]. Runs before the checksum test. |
| 6 | I:5402-5411 | `metadata_csum`: per-inode seed = crc32c(crc32c(`s_csum_seed`, inum LE32), raw `i_generation`) | n/a | Raw generation, read before any other check [T]. |
| 7 | I:5413-5420, I:90-109 | `!ext4_inode_csum_verify` and not `EXT4_FC_REPLAY`. Verify returns 1 (skip) when `s_creator_os != LINUX` or no `metadata_csum` (I:95-98). Else provided = `i_checksum_lo` (16 bit) \| `i_checksum_hi << 16` **only if** `s_inode_size > 128 && FITS(i_checksum_hi)` using the stored extra (stored extra >= 4); otherwise only the low 16 bits are compared (`calculated &= 0xFFFF`) | `ext4_error_inode_err(EFSBADCRC)` "iget: checksum invalid", `-EFSBADCRC` | Checksum covers all `s_inode_size` bytes with both checksum words read as 0 (I:60-88; the hi word is zeroed only if it fits). Not verified for a non-Linux creator or without metadata_csum, so the bytes at 124 and 130 are free then [T]. `ext4_simulate_fail` (I:5414) is a debug fault hook [U: config]. |
| 8 | I:5422-5438 | mode = `le16 i_mode`; uid/gid low 16 bits; unless `test_opt(NO_UID32)` OR high halves `<< 16`; projid = `le32 i_projid` only if `project` feature && `s_inode_size > 128` && `FITS(i_projid)` (stored extra >= 32) else 0 | n/a | `NO_UID32` = mount option `nouid32` (S:1952) or `s_default_mount_opts & EXT4_DEFM_UID16` (S:4424-4425). No Hurd or creator-OS branch: uid/gid high halves are at 120/122 for every creator [T]. `h_i_mode_high`, `h_i_author`, `h_i_translator` have no reader: grep of `fs/ext4/*.c` for the field and macro names finds none [T]. `i_uid_write` = `make_kuid(i_user_ns, uid)` (include/linux/fs.h:1424-1432). The init user namespace map is one extent `first 0, lower_first 0, count 4294967295` (kernel/user.c:39-45), so `map_id_range_down_base` (UN:300-316, `last = first + count - 1 = 4294967294`) leaves id `4294967295` unmapped and `map_id_range_down` returns `(u32)-1` (UN:329-335): the in-memory kuid is INVALID_UID. `i_user_ns` is `sb->s_user_ns`, the init namespace for an ordinary mount [U for others]. The same holds for gid [T]. |
| 9 | I:5439-5443 | `set_nlink(i_links_count)`; `i_dtime` stored raw | n/a | `i_dtime` is never compared with links or inode count in iget [T]. |
| 10 | I:5449-5461 | `i_nlink == 0 && (i_mode == 0 \|\| (flags&SPECIAL) \|\| !(s_mount_state & EXT4_ORPHAN_FS)) && ino != 5` | SPECIAL: `ext4_error_inode "iget: special inode unallocated"`, `-EFSCORRUPTED`. Else `-ESTALE` (silent) | `EXT4_ORPHAN_FS` is set only while `ext4_orphan_cleanup` runs (S:5734-5736). So during mount-time orphan cleanup an unlinked inode with nonzero mode passes; at run time every unlinked inode is ESTALE. Inode 5 (boot loader) is exempt [T]. |
| 11 | I:5469-5470 | `i_flags = le32`, `ext4_set_inode_flags(init=true)` (I:5141-5174) | n/a | Maps SYNC, APPEND, IMMUTABLE, NOATIME, DIRSYNC, ENCRYPT, CASEFOLD, VERITY to `S_*`; DAX only if `ext4_should_enable_dax` (I:5117-5139: not `dax=never`, regular file, not journal-data, not inline, not encrypted, not verity, bdev is DAX, and `dax=always` or `EXT4_DAX_FL`). All 32 bits stay in `ei->i_flags` [T]. |
| 12 | I:5471-5478 | `INLINE_DATA_FL && EXTENTS_FL` | `ext4_error_inode "inode has both inline data and extents flags"`, `-EFSCORRUPTED` | Any inode type [T]. |
| 13 | I:5479-5483, I:5176-5196 | `i_blocks`: `huge_file` feature -> `(i_blocks_high<<32 \| i_blocks_lo)`, shifted left by `blkbits-9` if `HUGE_FILE_FL`; else `i_blocks_lo` only. `i_file_acl = lo`, plus `i_file_acl_high << 32` only if `64bit` | n/a | `HUGE_FILE_FL` and `i_blocks_high` are ignored without the feature. No bigalloc rounding on read; no count against the mapping [T]. |
| 14 | I:5484-5491, H:3529-3538, H:3570-3575 | `i_size = ext4_isize`: `(hi<<32 \| lo)` if `largedir` feature **or** the raw mode (16 bit) is `S_ISREG`, else `lo` only. Refused if `size < 0 \|\| size > ext4_get_maxbytes` (strict `>`). Maxbytes = `sb->s_maxbytes` if `EXTENTS_FL` (flag as just read) else `s_bitmap_maxbytes` | `ext4_error_inode "iget: bad i_size value"`, `-EFSCORRUPTED` | `s_maxbytes` = `ext4_max_size` (S:3467-3495: `(2^32-1) << blkbits`, lowered to `((2^32-1)>>(blkbits-9))<<blkbits` without huge_file); `s_bitmap_maxbytes` = `ext4_max_bitmap_size` (S:3502-3540, 48-bit sector cap with huge_file else 32-bit). Set at S:5309-5312. Flag EXTENTS_FL decides which limit [T]. Past tag: `ext4_isize` combined the high word for every type at v2.6.28 (H@v2.6.28:1185-1189) [T]. |
| 15 | I:5497-5504 | `!dir_index && metadata_csum && INDEX_FL` | `ext4_error_inode "Dir with htree data on filesystem without dir_index feature."`, `-EFSCORRUPTED` | Any inode type, including special files [T]. |
| 16 | I:5505-5517 | `i_disksize = i_size`; `i_generation`; copy 15 `i_block` words to `i_data` | n/a | `i_faddr` (`i_obso_faddr`) and reserved bytes are never read: no use in `*.c` [T]. |
| 17 | I:5546-5557, I:5198-5222 | `s_inode_size > 128`: **stored extra == 0** -> in-memory extra = 32 (`sizeof(struct ext4_inode) - 128`) and **nothing else**: no xattr scan. **Stored extra != 0** -> `ext4_iget_extra_inode`: if `EXT4_INODE_HAS_XATTR_SPACE` (XH:107-111: in-memory extra != 0 and `128 + extra + 4 + 4 <= s_inode_size`) **and** the u32 at `128 + extra` equals `0xEA020000`: `xattr_check_inode` (section 7) then `EXT4_STATE_XATTR`, then `ext4_find_inline_data_nolock` (IN:143-179). Otherwise `i_inline_off = 0`, no error | error from the scan -> iget fails with that error (`bad_inode`) | An inode with stored extra 0 therefore has `EXT4_STATE_XATTR` clear and `i_inline_off 0` even if a valid xattr area sits at 160; `ext4_xattr_ibody_get` returns `-ENODATA` at once (X:657-658) [T]. A magic that does not match, or too little room, is silent: no error, no attributes [T]. |
| 18 | I:5559-5562, H:936-970 | ctime, atime, mtime, crtime decoded with the **in-memory** extra (so stored 0 reads as 32) | n/a | Section 6 [T]. |
| 19 | I:5564-5573 | unless `HURD_COMPAT` (set when `s_creator_os == HURD`, S:4752-4753): `ivers = le32 osd1`; if `s_inode_size > 128 && FITS(i_version_hi)` (in-memory extra >= 28) `\|= i_version_hi << 32`; stored with `inode_set_iversion_queried` (raw for EA inodes, I:5237-5243) | n/a | HURD_COMPAT: osd1 is not read as a version, and not written (I:4853) [T]. How `inode_set_iversion_queried` keeps bit 63 is in `include/linux/iversion.h` [U: not in tree]. |
| 20 | I:5576-5582 | `i_file_acl != 0 && !ext4_inode_block_valid(inode, i_file_acl, 1)`: invalid when `blk <= s_first_data_block`, or `blk + 1 > blocks_count`, or (system zone present) the block lies in the system zone with another owner (BV:295-347) | `ext4_error_inode "iget: bad extended attribute block"`, `-EFSCORRUPTED` | Valid range is `s_first_data_block < blk < blocks_count`: both ends differ from "first data block up to the block count" in the invariant text. `block_validity` is on by default (S:4450-4451); the system zone (group metadata, bitmaps, inode tables, journal inode blocks; BV:211-255) is built **after** the root inode is loaded (S:5630 vs S:5660-5667), so the root iget has only the range test [T]. |
| 21 | I:5583-5596 | Else if not `ext4_has_inline_data` (`INLINE_DATA_FL && i_inline_off != 0`, H:3823-3827), not `EXT4_FC_REPLAY`, and mode is REG, DIR, or LNK that is not a fast symlink: `EXTENTS_FL` -> `ext4_ext_check_inode` (EX:519-522, section 2.1) else `ext4_ind_check_inode` = `ext4_check_blockref` on `i_data[0..11]` (H:3752-3755, BV:349-369: each nonzero word must pass `ext4_inode_block_valid(.,1)`; skipped for the journal inode) | `ext4_error_inode "invalid block"` (block = the word), `-EFSCORRUPTED` | Special files are not checked. Fast-symlink test `ext4_inode_is_fast_symlink` (I:151-164): without `ea_inode`: `S_ISLNK && i_blocks - (i_file_acl ? cluster_size>>9 : 0) == 0` and not inline; with `ea_inode`: `S_ISLNK && i_size != 0 && i_size < 60` [T]. |
| 22 | I:5598-5667 | Type switch on `i_mode` (16 bit): REG, DIR, LNK, CHR/BLK/FIFO/SOCK, else (ino 5 -> `make_bad_inode`; else bogus) | bogus mode: `ext4_error_inode "iget: bogus i_mode (%o)"`, `-EFSCORRUPTED` | See 2.2 for LNK and special files [T]. Mode 0 with nonzero links lands here. |
| 23 | I:5668-5673 | `IS_CASEFOLDED && !casefold feature` | `ext4_error_inode "casefold flag without casefold feature"`, `-EFSCORRUPTED` | [T] |
| 24 | I:5677-5689, I:5245-5282 | `check_igot_inode`: `EA_INODE` flag in `flags`: needs `EXT4_EA_INODE_FL` ("missing EA_INODE flag") and no `EXT4_STATE_XATTR` and `i_file_acl == 0` ("ea_inode with extended attributes"); not `EA_INODE`: `EXT4_EA_INODE_FL` set -> `-ESTALE` if HANDLE else "unexpected EA_INODE flag"; `is_bad_inode && !(flags&BAD)` -> "unexpected bad inode w/o EXT4_IGET_BAD" | `ext4_error_inode`, `-EFSCORRUPTED` (HANDLE + EA flag: `-ESTALE`) | The same function runs for a cached inode (step 2). Only `ioctl.c:387-388` (swap boot) passes BAD [T]. |
| 25 | I:5691-5694 | no `STATE_XATTR` and `i_file_acl == 0` -> `cache_no_acl` | n/a | Later ACL reads of such inodes do not touch disk [T]. |

A failed iget ends in `iget_failed` (make_bad_inode, unlock, iput): `ext4_evict_inode` skips deletion for a bad inode (I:205-206), so no blocks are freed [T].

### 2.1 Extent root and nodes (`ext4_ext_check_inode`, called at step 21)

`__ext4_ext_check` (EX:455-514) on the root: `eh_magic != 0xF30A` "invalid magic"; `eh_depth != ext_depth` (root: equals itself) ; `eh_max == 0`; `eh_max > ext4_ext_max_entries` (root leaf 4, root index 4, block leaf/index per block size); `eh_entries > eh_max`; `eh_entries == 0 && depth > 0`; `ext4_valid_extent_entries` (EX:388-453: leaf extent `lblock + len <= lblock` or block range invalid, or `lblock < cur` overlap; index likewise); `depth > 32`; non-root nodes only: block checksum -> `-EFSBADCRC`. Every failure: `ext4_error_inode_err`, `-EFSCORRUPTED` [T]. (The mapping unit owns the tree reads.)

### 2.2 Type-specific branches (I:5598-5667)

| Type | Fact |
|---|---|
| Symlink | `IS_APPEND \|\| IS_IMMUTABLE` -> `ext4_error_inode "iget: immutable or append flags not allowed on symlinks"`, `-EFSCORRUPTED` (I:5605-5613). Evaluated after step 21. Fast symlink: under `EXT4_ORPHAN_FS` only `i_nlink != 0` is an error ("invalid orphan symlink nlink"); otherwise `i_size == 0 \|\| i_size >= 60 \|\| strnlen(i_data, i_size+1) != i_size` -> "invalid fast symlink length" (I:5616-5647) [T]. |
| Device | `raw i_block[0] != 0` (full 32-bit word) -> `old_decode_dev(i_block[0])` which truncates to **u16**: major `(v>>8)&255`, minor `v&255` (KD:34-37); else `new_decode_dev(i_block[1])`: major `(v&0xFFF00)>>8`, minor `(v&0xFF) \| ((v>>12)&0xFFF00)` (KD:46-51) [T]. A nonzero `i_block[0]` whose low 16 bits are 0 selects the old form and yields device 0:0 [T]. |
| FIFO, socket | Same decode runs, then `init_special_inode` (fs/inode.c:2678-2702) ignores `rdev` for `S_IFIFO` and `S_IFSOCK`; only `i_block[0]` and `[1]` are ever read; `i_block[2..14]`, `i_size_*` content, `INDEX_FL` (unless step 15) and `EXTENTS_FL`/`INLINE_DATA_FL` singly are not examined [T]. |
| Boot loader (ino 5) | Unlinked state allowed (step 10); unknown mode -> `make_bad_inode` then step 24 refuses unless BAD [T]. |

## 3. Who calls iget, and what they do with a failure

| Caller | Pointer | Flags | On failure |
|---|---|---|---|
| Mount, root | S:5630-5642 | SPECIAL | `get root inode failed`, mount returns the error (`refuse-mount`). After a good iget: `!S_ISDIR(i_mode) \|\| !i_blocks \|\| !i_size` -> "corrupt root inode, run e2fsck", `-EFSCORRUPTED`, mount refused [T]. |
| Mount, journal inode | S:5927-5952 | SPECIAL | iget error -> "no journal found"; `!i_nlink` -> "journal inode is deleted"; `!S_ISREG \|\| IS_ENCRYPTED` -> "invalid journal inode"; all `-EFSCORRUPTED`/error, mount refused [T for the return; the caller's mount abort is not traced further: U]. The same inode is read again for the system zone (BV:147-191), after mount's root load. |
| System zone | BV:157-162, S:5660-5667 | SPECIAL | `ext4_setup_system_zone` fails -> mount fails (S:5663-5665) [T]. |
| Orphan file inode | OR:583-587 | SPECIAL | "get orphan inode failed", error returned; caller's effect on mount not traced [U]. |
| Quota inodes | S:7264-7275 | SPECIAL | `ext4_error "Bad quota inode"` and error returned; mount effect not traced [U]. |
| Resize inode | resize.c:1738, 2080 | SPECIAL | only at online resize; the inode is **not** read at mount [T]. |
| Directory lookup | NM:1778-1793 | NORMAL | `!ext4_valid_inum(ino)` (H:1923-1928: ino 2 or `first_ino <= ino <= inodes_count`) -> `EXT4_ERROR_INODE(dir, "bad inode number")`, `-EFSCORRUPTED`; `ESTALE` from iget is turned into `EXT4_ERROR_INODE(dir, "deleted inode referenced")` and `-EFSCORRUPTED` (errors= applies, on the **directory**); other iget errors are returned as they are [T]. |
| File handles | S:1588-1606 | HANDLE | `-ESTALE` for illegal number, links 0 with mode 0, links 0 (step 10), or an EA-flagged inode; generation mismatch -> `-ESTALE` [T]. |
| Orphan cleanup | IA:1378-1445, OR:455-488 | NORMAL | section 3.1. |
| EA inode | X:420-480 | EA_INODE | section 10. |
| Fast-commit replay | FC:1942, 1992-1998 | NORMAL | iget after writing the replayed raw inode: any iget error -> `-EFSCORRUPTED` returned to `ext4_fc_replay` (FC:2636, 2655-2656), which hands it to jbd2 recovery; whether jbd2 then fails the mount is [U: journal unit]. During replay steps 7 and 21 are skipped (`s_mount_state & EXT4_FC_REPLAY`) [T]. |

### 3.1 Orphan cleanup (mount, `ext4_orphan_cleanup`, OR:379-506, `EXT4_ORPHAN_FS` set at S:5734)

- Skipped when no list and no orphan-file entries, bdev read-only, features not rw-ok, or `s_mount_state & EXT4_ERROR_FS` (the list pointer is cleared if the mount is writable) (OR:392-419) [T].
- Chain: `ext4_orphan_get(sb, ino)` (IA:1378-1445): `ino < s_first_ino || ino > s_inodes_count` -> bad orphan; bitmap bit clear -> bad orphan; `ext4_iget(ino, EXT4_IGET_NORMAL)` failing -> `ext4_error_err "couldn't read orphan inode"` and the iget error returned; `(i_nlink && !ext4_can_truncate) || is_bad_inode` -> bad orphan; `NEXT_ORPHAN(inode)` (= `i_dtime`, H:2130) `> s_inodes_count` (strict) -> bad orphan. "Bad orphan": `ext4_error "bad orphan inode"` (errors= applies), and a nonzero-link-less inode has `i_blocks` zeroed in memory so nothing is freed [T].
- List loop: an `IS_ERR` result sets `s_last_orphan = 0` and **abandons the rest of the chain** (OR:466-470); also at the top of every iteration, `EXT4_ERROR_FS` set by any earlier error clears the list and stops (OR:460-464). File loop: an `IS_ERR` slot is skipped with `continue` and stays in the orphan file (OR:481-483) [T].
- Good orphan: `i_nlink != 0` -> truncated; `i_nlink == 0` -> `iput` deletes it (`ext4_evict_inode`, I:169-323: sets `i_size 0`, truncates, `ext4_xattr_delete_inode`, `i_dtime = (u32) ktime_get_real_seconds()` at I:306, frees the inode) [T].
- Mount continues in every case; none of these errors fails the mount [T].

## 4. Inode fields read without a check

| Field | Pointer | Use |
|---|---|---|
| `i_dtime` | I:5443 | stored; used only as the orphan next pointer (`NEXT_ORPHAN`) and rewritten on write; never compared with links, count or `s_inodes_count` in iget. |
| `i_generation` | I:5509, IO:1549-1551 | stored raw; `EXT4_IOC_GETVERSION` returns it; also the checksum seed (step 6) and the Lustre EA test (X:452-454). |
| `i_blocks` | I:5479, ST generic_fillattr (`stat->blocks = inode->i_blocks`, via `git show v7.3:fs/stat.c`) | exposed as stat `st_blocks`; `ext4_file_getattr` (I:6335-6364) adds delalloc blocks and, for inline files, `(size+511)>>9`. No cluster rounding, no comparison with mappings. |
| `i_size_high` of a non-regular file | H:3529-3538 | ignored unless `largedir`. |
| `h_i_mode_high`, `h_i_author`, `h_i_translator`, `i_faddr`, `l_i_reserved`, extra bytes past `i_projid` | grep `*.c` | no reader code. |
| flags `DIRTY`, `COMPRBLK`, `NOCOMPR`, `COMPR`, `SECRM`, `UNRM`, `NOTAIL`, `TOPDIR`, `IMAGIC`, `PROJINHERIT` | I:5469; IA:459; IO:995-1008 | stored; `IMAGIC` has no use outside H (grep); `TOPDIR` only tested on a **parent** during directory placement (IA:459); `PROJINHERIT` consulted on directories (NM:3507 etc.) and statfs (S:7025); GETFLAGS hides it for regular files (IO:1001-1002). |
| flag bits `0x00400000` (former EOFBLOCKS), `0x00800000`, `0x01000000`, `0x04000000`, `0x08000000` | H:506 | no defined name in v7.3 (H:480-513 lists no flag at those values except the comment at 506); outside `EXT4_FL_USER_VISIBLE` (H:535-542) so GETFLAGS drops them; no test in `fs/ext4` [T]. `0x80000000` is `EXT4_RESERVED_FL`, untested. |
| `i_projid` | I:5425-5430 | see step 8; exposed by `ext4_fileattr_get` only with the `project` feature (IO:1005-1006). |

## 5. Flags exposed by the ioctl and statx read side

`ext4_fileattr_get` (IO:995-1009): `flags = i_flags & EXT4_FL_USER_VISIBLE` (H:535-542 = USER_MODIFIABLE | DIRTY | COMPRBLK | NOCOMPR | ENCRYPT | INDEX | VERITY | INLINE_DATA); for a regular file `FS_PROJINHERIT_FL` is cleared; `fsx_projid` only with `project` feature [T]. `ext4_getattr` (I:6266-6333): btime reported when `FITS(i_crtime)` with the **in-memory** extra (I:6274-6279; the macro takes the raw pointer only for `offsetof`); attributes APPEND, COMPRESSED, ENCRYPTED, IMMUTABLE, NODUMP, VERITY from the visible flags [T]. Behaviour of `S_IMMUTABLE`/`S_APPEND`: `ext4_generic_write_checks` returns `-EPERM` for immutable (FI:280-281); xattr set checks `may_write_xattr` (VX:103-112, `-EPERM`) [T]. `ext4_inode_journal_mode` (journal-data selection for `EXT4_JOURNAL_DATA_FL`, used by `ext4_set_aops` I:4003-4020) is not read [U].

## 6. Timestamp decode (I:5559-5562, H:855-970)

| Case | Rule | Pointer |
|---|---|---|
| Field has no `_extra` word inside the inode (128-byte inode, or in-memory extra < 8 / 12 / 16 for ctime / mtime / atime) | `tv_sec = (signed) le32`, `tv_nsec = 0`: range -2^31..2^31-1 | H:936-942 [T] |
| Field has its `_extra` | `tv_sec = (s32)base`, plus `(u64)(extra & 3) << 32` when the epoch bits are nonzero; `tv_nsec = (extra & 0xFFFFFFFC) >> 2` (0..1073741823) | H:902-911 [T] |
| Epoch range | epoch 0: -2^31..2^31-1 +0; epoch 1 adds 2^32; 2 adds 2^33; 3 adds 3\*2^32; max 0x37FFFFFFF (2446-05-10) | H:876-889, H:2172 [D] |
| epoch 3 with negative base (past form up to v4.3 on 64-bit) | decodes to `base + 3*2^32` = 2310..2378; no special case in the reader | H:907-908 [T] |
| ctime | `inode_set_ctime_to_ts` runs `set_normalized_timespec64`, so nsec >= 10^9 carry into seconds | fs/inode.c:2827-2834 [T] |
| atime, mtime | `inode_set_atime_to_ts`, `inode_set_mtime_to_ts` store sec and nsec as given, unnormalised | fs.h:1617-1623, 1651-1657 [T] |
| crtime | `EXT4_EINODE_GET_XTIME(i_crtime)`: needs `FITS(i_crtime)` (in-memory extra >= 20) else `{0,0}`; with `FITS(i_crtime_extra)` (>= 24) decoded with extra, else seconds only, nsec 0; stored in `ei->i_crtime` unnormalised | H:962-970, I:5562 [T] |
| Stored extra 0 | substituted by 32 first (step 17): the extra words at 132..143 and crtime at 144..151 are decoded from whatever bytes are there (zero if nothing wrote them) | I:5546-5551 [T] |
| i_dtime | raw u32, no extra word, never decoded | I:5443 [T] |
| Hurd | no creator-OS branch in the time decode | I:5559-5562 [T] |

## 7. In-inode xattr area (`xattr_check_inode`, X:311-317, at iget step 17)

`check_xattrs(inode, NULL, IFIRST(hdr), end = inode + s_inode_size, value_start = IFIRST(hdr))` (X:186-297). `hdr` = `raw + 128 + stored extra`. Sequence:

| # | Pointer | Condition | Message (all `-EFSCORRUPTED` via `__ext4_error_inode`, errors= applies) |
|---|---|---|---|
| a | X:211-215 | `end - header < 8` | "in-inode xattr block too small" (cannot fire from iget: `HAS_XATTR_SPACE` already needs 8 bytes; a smaller area is silently not scanned) |
| b | X:216-219 | `h_magic != 0xEA020000` | "bad magic number in in-inode xattr" (cannot fire from iget, magic was just tested) |
| c | X:222-234 | per entry until a zero `u32`: `next = e + EXT4_XATTR_LEN(e_name_len)` (16 + len rounded up to 4); `next + 4 > end` | "e_name out of bounds"; `strnlen(e_name, e_name_len) != e_name_len` (a NUL inside the name) -> "bad e_name length" |
| d | X:236-282 | per entry: `e_value_inum != 0` without `ea_inode` feature -> "ea_inode specified without ea_inode feature enabled"; `e_value_inum == 2 \|\| !ext4_valid_inum` -> "invalid ea_ino"; inum and `e_value_size == 0` -> "invalid size in ea xattr"; `e_value_size > 1<<24` (any entry) -> "e_value size too large"; for `e_value_size != 0 && e_value_inum == 0`: `offs > end - value_start` -> "e_value out of bounds"; `value < (void*)e + 4` (`e` = the terminating entry found in c), or `size > end - value`, or `EXT4_XATTR_SIZE(size) > end - value` -> "overlapping e_value " | order of tests as listed |

Not tested here: `e_name_index`, `e_hash`, `e_value_offs` when the value is in an EA inode or has size 0, overlap of two values with each other, duplicate names, order of entries [T]. A failing scan fails the owner's iget; for the root inode that refuses the mount [T]. Test `ea_ino == EXT4_ROOT_INO` is explicit; value of `e_value_inum` below `s_first_ino` (other than 2) or above the count is invalid [T].

After a passing scan: `EXT4_STATE_XATTR` set; `ext4_find_inline_data_nolock` (IN:143-179) looks up `system.data` (index 7, name `data`) in the inode: found with `e_value_inum != 0` -> "inline data xattr refers to an external xattr inode", `-EFSCORRUPTED`; found -> `i_inline_off` = entry offset from the raw inode, `i_inline_size = 60 + e_value_size`; then `STATE_MAY_INLINE_DATA` if the inode has `INLINE_DATA_FL` (I:5214-5217) [T]. `ext4_has_inline_data` = flag **and** `i_inline_off != 0` (H:3823-3827); `INLINE_DATA_FL` without a `system.data` entry is therefore treated as block-mapped (step 21 validates `i_block` as block numbers; `ext4_readpage_inline` returns `-EAGAIN` when `!ext4_has_inline_data`, IN:544-552) [T].

## 8. External xattr block (`i_file_acl`)

Read path for one name: `ext4_xattr_get` (X:707-727): `ext4_forced_shutdown` -> `-EIO`; `strlen(name) > 255` -> `-ERANGE` (the **suffix** after the prefix); in-inode first (`ext4_xattr_ibody_get`, X:645-695: `STATE_XATTR` clear -> `-ENODATA`; `xattr_find_entry` unsorted; `p + size > end` -> `-ERANGE`), and the block only if the result is `-ENODATA` (`ext4_xattr_block_get`, X:585-643) [T].

| # | Pointer | Condition | Outcome |
|---|---|---|---|
| a | X:599-600 | `i_file_acl == 0` | `-ENODATA`; listing returns 0 (X:768-769) |
| b | X:603-605 | `ext4_sb_bread` fails | the bread error (`-EIO`) |
| c | X:196-200 | `h_magic != 0xEA020000 \|\| h_blocks != 1` (checked **every** time, before the verified shortcut) | "invalid header", `-EFSCORRUPTED`, `ext4_error_inode` |
| d | X:201-202 | `buffer_verified(bh)` | returns 0: steps e-f are skipped for a buffer already verified. Whether the buffer is cached and verified is runtime state [U]. |
| e | X:203-207, X:128-170 | `metadata_csum` and `h_checksum != crc32c(crc32c(s_csum_seed, blocknr as LE64), block with h_checksum read as 0)` over the whole block | "invalid checksum", `-EFSBADCRC`. No creator-OS test here (unlike the inode). Without `metadata_csum` returns 1 and `h_checksum` is neither read nor rewritten (X:164-170). |
| f | X:222-282 | entry scan of section 7 with `end = b_data + b_size`, `value_start = b_data` | as in section 7. Entry values are offsets from the **block start**. A 64 KiB block admits `e_value_offs` up to 0xFFFC for a 4-byte value (the u16 limit; `offs <= end - value_start`, X:269). |
| g | X:283-284 | all passed | `set_buffer_verified` |
| h | X:611 | after `check` | `ext4_xattr_block_cache_insert` (X:3042-3061): mbcache key `h_hash`, value block number, `reusable = h_refcount < 1024` (X:3048-3049). No check of `h_hash`, `h_refcount` or `h_reserved`. |
| i | X:614-616 | `xattr_find_entry(.., sorted=1)` (X:319-346) | stops at the first entry with `(index, name_len, name) > wanted` (`cmp < 0 && sorted`): `-ENODATA` for an attribute stored out of order. In-inode lookups use `sorted = 0`. `(void*)next >= end` -> "corrupted xattr entries", `-EFSCORRUPTED` (a different bound from step f: `>=` on `next`, no +4). |
| j | X:617-636 | value: `size > 1<<24` -> `-ERANGE`; `buffer && size > buffer_size` -> `-ERANGE`; EA inode entry -> section 10; else `p + size > end` -> `-ERANGE`, copy `size` bytes | padding bytes are never examined; returned size is `e_value_size` |

- With a journal, every `setxattr`/`removexattr` first reads and checks the block when `i_file_acl != 0`, even for an attribute held in the inode (X:2379-2392 `ext4_xattr_get_block`; `ext4_xattr_set_credits` X:2503-2528 returns before any read when there is no journal) [T].
- `ext4_xattr_list_entries` (X:729-756): per entry `ext4_xattr_prefix(e_name_index)` (X:172-184): handler map (X:88-99) has user(1), posix-acl-access(2), posix-acl-default(3), trusted(4), security(6, only `CONFIG_EXT4_FS_SECURITY`), hurd(10); the ACL entries are the `nop_*` handlers (name, no prefix; `.list` = `IS_POSIXACL`); `name_index > 0 && name_index < 11` else NULL; an entry with no handler or whose `.list` says no is **skipped, not an error**. `user.` and `gnu.` list only with `test_opt(XATTR_USER)` (xattr_user.c:15-19, xattr_hurd.c:15-19; default on, S:4427, off with `nouser_xattr`); `get`/`set` return `-EOPNOTSUPP` without it [T]. Both areas are listed, in-inode first, with no duplicate test (X:823-843) [T]. Kconfig: `EXT4_FS_POSIX_ACL` and `EXT4_FS_SECURITY` have no `default` line (Kconfig:46-66); a bare build has both off [D]; distribution kernels [U].
- `mbcache` off: `nombcache` mount option (`NO_MBCACHE`, S:5572-5590): no block or EA-inode cache; reads unchanged.
- Name-length limits: `import_xattr_name` (VX:615-624) rejects a full name of 256 bytes or more with `-ERANGE`; so via `getxattr(2)` the suffix is at most 250 bytes after `user.`; an on-disk `e_name_len` of 255 (u8 maximum) is accepted by `check_xattrs` and listed (prefix + name) but cannot be named through the VFS for any prefixed index [T].

## 9. Entry-level facts that rows state as outcomes

| Subject | Trace |
|---|---|
| `e_name_len == 0` (X:229-232 accepts; `strnlen` 0 equals 0) | Listed as the prefix alone (`user.`). `xattr_resolve_name` (VX:62-87) returns `-EINVAL` for a name equal to the prefix [T]. ACL entries use `e_name_len 0` on purpose (A:165, 170). |
| Index with no handler (0, 5, 7, 8, 9, >= 11) | Not listed, not addressable by name; `check_xattrs` ignores the index; index 9 (encryption) is read only by internal callers [T]. Index 0 in a block: no test anywhere in the read path [T]. |
| Hash of an entry that is not in an EA inode (`e_hash`) and `h_hash` | Never compared on read (grep: `ext4_xattr_hash_entry*` are called only from X:514, 524, 1836, 1843 (set paths) and verify of EA entries). Block `h_hash` only keys mbcache; a wrong value makes the block unfindable (`ext4_xattr_block_cache_find` compares whole blocks with `ext4_xattr_cmp` X:3070-3100 after a key hit; `h_hash == 0` -> no lookup, X:3121-3122) [T]. Rehash on modification X:3203-3221. |
| `h_refcount` | Read path never reads it. Set path: sharing refused when `ref >= 1024` (X:2083); release: `ref == 1` frees the block (X:1296-1325), else `ref--` unconditionally, so `ref == 0` wraps to 0xFFFFFFFF (X:1326-1329) and a count above the real referrers just leaks [T]. |
| Two copies of one name (inode and block) | `getxattr` returns the in-inode value; list shows both; `ext4_xattr_set_handle` finds the in-inode entry and never searches the block (X:2411-2415, 2439-2452); remove deletes only the in-inode entry [T]. |
| Empty areas | In-inode magic present and no entries: passes `check_xattrs`, `STATE_XATTR` set, lookups `-ENODATA`. Setting magic 0 on removal of the last entry (X:2294-2301) clears `STATE_XATTR`. External block with valid header and no entries: passes, lookups `-ENODATA` [T]. |
| Value of zero size | check skips the offset test (X:259); `getxattr` returns 0 [T]. |
| Block checksum number | `ext4_xattr_block_csum` takes `bh->b_blocknr` as a 64-bit LE seed value (X:134-139); `i_file_acl` includes the high word only with `64bit` (I:5481-5483) [T]. |
| `e_value_offs` of an EA-inode entry | never read on the read path (`size != 0 && e_value_inum == 0` guard, X:259; X:624-628) [T]. |

## 10. EA inodes (`e_value_inum != 0`)

Read: `ext4_xattr_inode_get` (X:539-583) -> `ext4_xattr_inode_iget(parent, ea_ino, e_hash)` (X:420-480):

| # | Pointer | Condition | Outcome |
|---|---|---|---|
| a | X:431-435 | `parent->i_ino == ea_ino` | `ext4_error "Parent and EA inode have the same ino"`, `-EFSCORRUPTED` |
| b | X:437-444 | `ext4_iget(ea_ino, EA_INODE)` fails (steps 1-24; step 24 demands `EXT4_EA_INODE_FL` and no xattr area of its own) | iget's error, plus a second `ext4_error "error while reading EA inode"` (the second is silent once the first set EMERGENCY_RO) |
| c | X:447-461 | Lustre test: `e_hash != i_atime-seconds(u32)` **and** `i_mtime-seconds(u32) == parent ino` **and** `i_generation == parent generation` | state LUSTRE: reference count forced to 1 in memory, hash verification skipped later; else normal (S_NOQUOTA set) |
| d | X:469-476 | `i_nlink != 1 \|\| ref_count == 0`, ref = `(u64) ctime_sec << 32 \| (u32) raw i_version` | `ext4_error "EA inode %lu has unexpected i_nlink"`, `-EFSCORRUPTED` (errors= applies) |
| e | X:554-560 | `i_size != e_value_size` | `ext4_warning_inode`, `-EFSCORRUPTED` (**no** errors= effect) |
| f | X:379-416 | read `ceil(size/blocksize)` blocks with `ext4_bread_batch`; a hole (NULL buffer) | `-EFSCORRUPTED` (no log); other errors as returned |
| g | X:497-534, 566-573 | not Lustre: `crc32c(s_csum_seed, value) != i_atime-seconds` -> `-EFSCORRUPTED`; then the entry hash must equal `hash_entry(name, [crc])` with unsigned name bytes, else the same with signed bytes (warns once "filesystem with signed xattr name hash"), else `-EFSCORRUPTED` | `ext4_warning_inode "EA inode hash validation failed"`; no errors= effect |

`s_csum_seed` is `s_checksum_seed` with `csum_seed`, else `crc32c(~0, s_uuid)` when `metadata_csum` **or** `ea_inode` is set (S:4729-4734), so `ea_inode` without `metadata_csum` has a seeded hash [T]. `i_atime` on a 128-byte inode cannot hold a hash >= 2^31: the write clamps to 0x7FFFFFFF (H:913-920), and the read gives 0x7FFFFFFF, unequal to the crc unless it is that value [T]. The mount refuses `ea_inode` on a Hurd-creator volume (S:4764-4768) [T]. EA inodes are plain regular inodes: extents or block map (`ext4_ind_check_inode`) both read through `ext4_map_blocks`, so `extents` is not required [T].

The size probe (`buffer == NULL`) returns `e_value_size` without opening the EA inode (X:621, 637-638) [T]. `getxattr(2)`: `do_getxattr` caps the buffer at `XATTR_SIZE_MAX` 65536 (VX:797-800) and turns `-ERANGE` with a full-size buffer into `-E2BIG` (VX:812-815); the driver itself accepts values up to `1<<24` (X:254, 619) [T].

Orphans: an EA inode whose last reference was dropped has `i_nlink 0`; it is put on the orphan list or file (X:1067-1074) and normally deleted by `iput`. At mount `ext4_orphan_get` loads it with **NORMAL**, so step 24 refuses it: `ext4_error_inode "unexpected EA_INODE flag"`, `-EFSCORRUPTED`, then `ext4_error_err "couldn't read orphan inode"` (IA:1403-1411). Orphan list: `s_last_orphan = 0`, rest of the chain abandoned. Orphan file: slot skipped and kept. The failed inode is a bad inode: `ext4_evict_inode` does not delete it (I:205-206): blocks stay allocated, `i_links_count` stays 0 [T].

### 10.1 Writes that touch the read-side checks

| Operation | Pointer | Fact |
|---|---|---|
| `ext4_xattr_set_handle` | X:2350-2501 | `strlen(name) > 255` -> `-ERANGE`. In-inode area first (`ext4_xattr_ibody_find` X:2230-2254: `!HAS_XATTR_SPACE` -> nothing, not an error; `STATE_XATTR` clear -> not found); block lookup only if not found in the inode (`ext4_xattr_block_find` X:1865-1900 runs `ext4_xattr_check_block`; error returned). Value size and flag gates: `ea_inode` feature and padded size above `block - 20 - 32 - 4` -> `in_inode` (X:2444-2447). |
| `ext4_xattr_set_entry` | X:1633-1857 | `(void*)next >= s->end` -> `EXT4_ERROR_INODE "corrupted xattr entries"`, `-EFSCORRUPTED` (X:1675-1679); old EA inode loaded via `ext4_xattr_inode_iget` (errors abort the set, X:1719-1727); entry hash for in-inode non-EA entries is stored as 0 (`here->e_hash = hash` with `hash = 0` unless `in_inode` or `is_block`, X:1822-1847); block value hash covers the padded value words. |
| `ext4_xattr_block_set` | X:1903-2228 | block with `h_refcount == 1` modified in place (after mbcache entry removal); otherwise cloned with `h_refcount = 1`; EA-inode refs of the clone incremented (`ext4_xattr_inode_inc_ref_all`). `EFSCORRUPTED` from set_entry -> "bad block" error (X:2222-2225). Shared block found in the cache: `ref >= 1024` -> look again (X:2082-2098). |
| `ext4_xattr_inode_update_ref` | X:1033-1084 | `ref_count == 0 && change < 0` or `U64_MAX && change > 0` -> `ext4_error_inode "ref wraparound"`, `-EFSCORRUPTED`; transition to 1 sets `i_nlink 1` and removes from the orphan list; to 0 clears links and adds to the orphan list. Too-high counts are never detected. |
| `ext4_xattr_release_block` | X:1277-1367 | as in section 9 (`h_refcount`). |
| `ext4_xattr_delete_inode` | X:2878-2975 | on eviction of a deleted inode: in-inode EA refs dropped with `ext4_xattr_inode_dec_ref_all`; block checked (`ext4_xattr_check_block`; error -> stop, block stays, `ext4_warning "xattr delete"`), EA-inode refs of the block's entries are only quota-freed here and dropped when the block is released; `i_file_acl = 0`. |
| `ext4_expand_extra_isize_ea` / `__ext4_expand_extra_isize` | X:2765-2867, I:6526-6583 | `__ext4_mark_inode_dirty` (I:6690-6713) grows `i_extra_isize` toward `s_want_extra_isize` (S:4624-4649: at least 32 on large inodes, more with `extra_isize` feature) on every inode dirtying, unless `NO_EXPAND`: re-checks `128 + extra > size \|\| extra & 3` -> `EXT4_ERROR_INODE "bad extra_isize"` (unreachable for a disk value: step 5 already refused it); with no xattr area the new bytes are zeroed (I:6554-6561); with attributes entries are shifted or moved to the block. This rewrites i_projid/version_hi/crtime bytes of an inode whose stored extra was 4..28. |
| inode write | I:4783-4876 | HURD_COMPAT: `i_file_acl_high`, osd1 and `i_extra_isize` are not written (I:4830-4832, 4853-4864) while `i_projid` is written when it fits the in-memory extra (I:4870-4872); `i_uid` high halves cleared for an inode with `i_dtime` set and not orphan-tracked (I:4806-4809). `i_dtime` of a deleted inode is `(u32)` seconds (I:306). `i_projid != 0` without the project feature makes `ext4_fill_raw_inode` return `-EFSCORRUPTED` -> "corrupted inode contents" (I:4866-4868, 5800-5803). A write that needs `i_disksize > 0x7FFFFFFF` sets `large_file` (and the `rev` upgrade test) in the superblock (I:5792-5828). |

## 11. ACLs

| Step | Pointer | Fact |
|---|---|---|
| Entry point | VX:805-806 `do_getxattr`, PA:1171-1203 `vfs_get_acl`, PA:1289-1303 `do_get_acl` | `system.posix_acl_*` never reach the ext4 xattr handlers (`__vfs_getxattr` returns `-EOPNOTSUPP` for them, VX:438-439). `vfs_get_acl`: `!IS_POSIXACL` -> `-EOPNOTSUPP`; `S_ISLNK` -> `-EOPNOTSUPP`; no directory test for either type; no data -> `-ENODATA` [T]. |
| Switches | S:1947-1948, 4428-4430, 5443; `ext4_set_def_opts` | `IS_POSIXACL` = `SB_POSIXACL` = mount option `acl` (default set only if `CONFIG_EXT4_FS_POSIX_ACL`); `noacl` clears it; without the config `ext4_get_acl` is NULL (AH:63-67). Config default: none [D]; distribution builds [U]. |
| Fetch | A:144-181 | `ext4_xattr_get(inode, 2 or 3, "", NULL, 0)` for the size, then again with a buffer. `retval > 0` -> `ext4_acl_from_disk`; `-ENODATA` or `-ENOSYS` -> NULL (no ACL); a **zero-length value** gives `retval 0`, so `acl = ERR_PTR(0)` = NULL; any other error is returned as the ACL result. Reads that fail inside the xattr layer (section 8: invalid block header, checksum, EA inode errors) reach the caller as `-EFSCORRUPTED`/`-EFSBADCRC` [T]. |
| Decode | A:17-85, AH:27-53 | `size < 4` or `a_version != 1` (LE32) -> `-EINVAL`; `ext4_acl_count(size)`: `n = size - 4`; if `n < 16` (fewer than 4 short entries' worth): `n % 4 != 0` -> -1 (`-EINVAL`) else `n/4`; else `(n-16) % 8 != 0` -> -1 else `(n-16)/8 + 4`; count 0 -> NULL (header-only value = no ACL). Loop per entry: needs `value + 4 <= end` else fail; tag `USER_OBJ(1) GROUP_OBJ(4) MASK(0x10) OTHER(0x20)` take 4 bytes; `USER(2)`, `GROUP(8)` take 8 bytes and need `value <= end`; any other tag fails; after the loop `value != end` fails. All failures `-EINVAL`, **no `ext4_error`**: no errors= effect [T]. Permission bits `e_perm` are copied unmasked (16 bit); ids go through `make_kuid(init_user_ns, id)` (id 0xFFFFFFFF becomes INVALID_UID: UN:300-336) [T]. `posix_acl_valid` is called on the set path only (`set_posix_acl`, PA:955-958), never on read [T]. The count formula assumes four short entries, which holds for a sorted valid ACL; an unsorted ACL with the same tag multiset decodes, a shifted mix fails [T]. |
| Cache | I:5691-5694, PA:121-187 | iget caches "no ACL" when the inode has no in-inode xattrs and no `i_file_acl`; otherwise the first `get_inode_acl` decodes and caches the result; errors are not cached (sentinel removed, PA:171-178) [T]. |
| Use in permission checks | VN:438-497 `acl_permission_check`, VN:374-401 `check_acl`, PA:381-449 | If the requested bits are present in all three class triples of `i_mode` and the inode has no cached ACL (or no POSIXACL) -> allowed without looking further. Owner (current fsuid == i_uid): judged by the mode owner bits only, ACL not consulted. Others: ACL consulted only when `IS_POSIXACL && (i_mode & S_IRWXG)`; `check_acl` returns the ACL fetch error (`-EINVAL` etc.) directly (VN:390-392), which becomes the permission error; `-EAGAIN` (no ACL) falls back to mode bits. `posix_acl_permission`: `USER_OBJ` match -> its perm; `USER` match -> perm masked by the first `MASK` entry after it; `GROUP_OBJ`/`GROUP` match with all wanted bits -> masked; `OTHER` reached after a group match without full bits -> `-EACCES`; unknown tag `-EIO`. With no `MASK` entry nothing masks (falls to `check_perm`) [T]. The ACL is **not** compared with, and does not change, `i_mode` on read [T]. `ext4_setattr` calls `posix_acl_chmod` after a mode change (I:6242-6243; behaviour of that function not read [U]). |
| Default ACL on a non-directory | A:204-205 (set), A:144-181 (get) | set: `-EACCES` for a non-empty ACL (`set_posix_acl` PA:950-951 first); get: decoded like any other. Only directories are parents, so it is never inherited (`ext4_init_acl` uses the parent's default ACL, A:278-304) [T]. |
| `listxattr` | PA:964-987, X:172-184 | `posix_acl_xattr_list` = `IS_POSIXACL`; the entries in index 2 and 3 are listed with the handler's name when present [T]. |

## 12. File size limits, read and write side

| Item | Pointer | Fact |
|---|---|---|
| Read side | I:5484-5491 | step 14: the stored size must be `<= ext4_get_maxbytes`. Nothing in iget tests `large_file`, `huge_file` against the size, or the high word of a non-regular file. No `large_file` test on any read path in `fs/ext4` (grep: only I:5792-5828 and the ioctl mask IO:1268) [T]. |
| Write side, any inode | `generic_write_check_limits` RW:1710-1733 (via `git show v7.3:fs/read_write.c`) | `pos >= sb->s_maxbytes` -> `-EFBIG`; `count` truncated to `max - pos`; without `O_LARGEFILE` the limit is `MAX_NON_LFS` [T]. |
| Write side, block-mapped | FI:274-300; I:6086-6091 | `pos >= s_bitmap_maxbytes` -> `-EFBIG`, write truncated to the limit; `setattr` size `> s_bitmap_maxbytes` -> `-EFBIG` (not via `ext4_error`) [T]. |
| `s_maxbytes` | S:3467-3495 | huge_file on: `(2^32 - 1) << blkbits` (capped by `MAX_LFS_FILESIZE`); off: `((2^32-1) >> (blkbits-9)) << blkbits`. Extents hold 32-bit logical blocks, so the last usable logical block is 2^32-2 [T]. |
| `large_file` | I:5792-5796, 5814-5828 | a write that stores `i_disksize > 0x7FFFFFFF` while the feature is off (or `rev` 0) sets `large_file` in the superblock; `0x7FFFFFFF` itself does not [T]. |
| `i_blocks` 32-bit limit | I:4739-4781 | `i_blocks > 0xFFFFFFFF` (512-byte units) without `huge_file` -> `-EFSCORRUPTED` from `ext4_inode_blocks_set` -> "corrupted inode contents"; with `huge_file`: up to 48 bits, above that `HUGE_FILE_FL` and block units [T]. |

## 13. Reserved inodes and special-inode loads

Loaded by the driver: root (mount, SPECIAL), journal inode (mount), orphan-file inode (mount with the feature), quota inodes (quota enable), resize inode (online resize), boot loader inode (only `EXT4_IOC_SWAP_BOOT`, IO:387-388). Inode 1 (bad blocks) is never loaded: the only mention outside H is `s_buddy_cache->i_ino = EXT4_BAD_INO` (mballoc.c:3525-3528); inodes 3, 4 (quota, only through the superblock fields), 6 (undelete directory), 7 (only at resize) and 8-10 have no other loader [T]. The driver does not read the bad-block list: `__ext4_get_inode_loc` (I:4884-4919) does not consult it, so inodes in a block the list names read normally [T]. Any other access to an inode number below `s_first_ino` except 2 hits step 1 (illegal inode #). For a reserved inode that is loaded, the only content tests are the generic ones of section 2: a resize inode of mode 0 with nonzero links reaches step 22 "bogus i_mode" (EFSCORRUPTED) when the online resize loads it; the root and journal inodes are tested in section 3.

Superblock-side arithmetic the inode rows rely on (not this unit): inode size `< 128`, not a power of two, or `> blocksize` -> mount refused (S:4598-4606); `s_first_ino < 11` on rev 1 -> refused (S:4593-4597); `groups * inodes_per_group != s_inodes_count` -> refused (S:4910-4916); `inodes_per_group < inodes_per_block`, `> blocksize*8`, not a multiple of 8, or not a multiple of `inodes_per_block` -> refused (S:5336-5343) [T]. `ino` and `s_inodes_count` are 32-bit values in `unsigned long` (64-bit build) [T]. No test found that relates `s_inodes_count` to `s_first_ino + 1` [U: grep of `EXT4_FIRST_INO` and `s_first_ino` only].

## 14. Hurd and old-tag differences

- v7.3: `HURD_COMPAT` skips the osd1 version read and write and the `i_file_acl_high` write (I:4830, 4853, 5564); `i_file_acl_high` is read only with `64bit`, which a Hurd volume cannot have (S:4754-4758); the inode checksum is never verified for a non-Linux creator (I:95-98) while the xattr block checksum still is (X:155) [T].
- `@v2.6.28` (I@v2.6.28:4085-4157): `i_disk_version` read into `i_version` for every creator OS (4152-4157); `i_file_acl_high` read unless creator is Hurd (4108-4112); `i_size` combines the high word for every type (H@v2.6.28:1185-1189); `-ESTALE` for `i_nlink == 0` with mode 0 or not under orphan recovery (4092-4099); `128 + extra > size` -> `-EIO` (4127-4132), no `& 3` test; no checksum, no size bound, no extent or block-ref validation in iget; the in-inode xattr area is only flagged by its magic, not validated (4138-4142). `i_version` written for all creators (4333-4338) [T].
- `@v3.1` (grep): `i_version` read and written without a creator-OS branch (I@v3.1:3512-3516, 3723-3727) [T].

## 15. Index: record ID -> section (and what the trace shows)

"iget ok" = no check of section 2 fires for the form. "DIFF" marks a place where the trace states something other than the record's text.

| ID | Section | Trace |
|---|---|---|
| EXT4-VAL-ACL-001, -004, -005, -006 | 11 | decode ok (sizes: 5 entries = 28 bytes, 3 entries = 16 bytes); default ACL needs no directory test on read |
| EXT4-VAL-ACL-001 | 8, 11 | in-block lookup after in-inode `-ENODATA` |
| EXT4-VAL-XATTR-011 | 10, 11 | EA-inode value; size probe does not open the EA inode |
| EXT4-VAL-ACL-003 | 11 | header-only value: count 0 -> NULL (no ACL) |
| EXT4-VAL-ACL-004 | 11 | `-EINVAL` from `ext4_acl_from_disk` (A:28-30), no `ext4_error`; getxattr fails `-EINVAL`; permission checks of non-owners with group mode bits fail `-EINVAL` (VN:390-392); owner unaffected |
| a removed case | 11 | ACL not compared with mode; owner judged by mode bits |
| EXT4-VAL-ACL-005 | 11 | no `posix_acl_valid` on read; unsorted tags / perm > 7 decoded as stored; id 0xFFFFFFFF -> INVALID_UID in memory, userspace form of that id not traced [U: `from_kuid` of an invalid uid] |
| EXT4-VAL-ACL-006 | 11 | default ACL on a non-directory decodes; set refused `-EACCES` (set path) |
| EXT4-VAL-ACL-002 | 11 | base three-entry ACL decodes (`posix_acl_permission` with no MASK) |
| EXT4-VAL-INODE-001..004, -010 | 12, 2 (14), 2.1 | read: size bound only; write limits as listed; hole reads: not covered (mapping unit) |
| EXT4-VAL-INODE-004, -006 | 12 | feature set on write only when `i_disksize > 0x7FFFFFFF`; read needs no feature |
| EXT4-VAL-INODE-005 | 2 (14) | regular file: `hi<<32 \| lo` |
| EXT4-VAL-INODE-006, -009 | 2 (14) | size read raw; tail-of-block hiding: VFS read limit by i_size, not traced [U] |
| EXT4-VAL-INODE-008 | 12 | no `large_file` test on read |
| EXT4-BIGALLOC-001 | 2 (13) | raw `i_blocks`; stat copies it (ST) |
| EXT4-VAL-INODE-009 | 2 (8) | same offsets for every creator |
| a removed case | 14, 2 (19) | past form @v2.6.28 reads osd1 as version; v7.3 skips it under HURD_COMPAT |
| EXT4-VAL-SUPER-007 | 14, 10.1 | v7.3 write leaves osd1 and `i_file_acl_high` alone |
| a removed case, -006, -007 | 2 (8), 4 | no reader code; checksum bytes at 124 not verified for non-Linux creator |
| EXT4-VAL-INODE-011 | 8 | index 10 handler map entry, `gnu.` prefix; needs `XATTR_USER` option |
| EXT4-VAL-DIR-011 | 14 | Hurd branch of `ext4_check_feature_compatibility` tests only 64bit and ea_inode (S:4752-4769); rest of mount's feature checks not traced here [U]; e2fsck not covered |
| EXT4-HURD-011 | 14, 2 (7), 8 | same Hurd branch; inode csum skipped (creator not Linux), block csum still checked; whole-mount outcome [U] |
| EXT4-VAL-INODE-012 | 2 (8, 17), 10.1 | stored extra 0 -> projid default 0; write stores projid at 156 |
| EXT4-VAL-INODE-012 | 2 (17, 18) | extra 0 -> 32 for time fields and version; **DIFF**: no in-inode xattr scan for stored extra 0 (`STATE_XATTR` stays clear), so attributes at 160 are not found |
| EXT4-VAL-INODE-009 | 2 (13) | `i_blocks_high` added with huge_file for every creator; e2fsck not covered |
| EXT4-VAL-INODE-013 | 2 (5, 17), 6 | 128-byte inode: extra 0, 32-bit seconds, crtime {0,0}, checksum low 16 bits |
| EXT4-INODE-002 | 2, 6 | all fields readable at extra 32 |
| EXT4-VAL-INODE-014 | 2 (8, 17, 19), 10.1 | extra 28: projid default; xattr area at 156; version_hi read; a write grows extra (zeroing or shifting) |
| EXT4-VAL-INODE-014 | 2 (17), 6 | substitution of 32 happens after step 8: times, crtime and version_hi are read from 128..155 with the in-memory 32; **DIFF**: i_projid is read in step 8 from the stored extra (0), so it stays the default and bytes 156..159 are not read; in-inode xattr scan not run |
| EXT4-VAL-INODE-015, -006 | 2 (5, 17), 13 | `s_inode_size` up to blocksize accepted at mount (S:4598-4606); xattr area from `128 + extra` to `s_inode_size` |
| EXT4-VAL-GROUP-002, -009 | 13 | superblock arithmetic; iget bound is `ino <= s_inodes_count` (step 1); not covered beyond pointers |
| a removed case, -011, -012 | 2 (13) | `ext4_inode_blocks` |
| EXT4-INODE-012, -016 | 4 | raw generation, GETVERSION |
| EXT4-VAL-INODE-019 | 2 (8), 5 | projid needs project feature + large inode + stored extra >= 32 |
| a removed case, -019 | 2 (19) | version 32/64 bits by in-memory extra; skipped under HURD_COMPAT |
| EXT4-VAL-INODE-020 | 2 (8), 5 | 16-bit mode kept whole |
| EXT4-INODE-018 | 2 (11, 22), 5 | `S_IMMUTABLE`/`S_APPEND`; regular file fine; symlink refused (INV-INODES-019) |
| EXT4-INODE-018 | 5 | flag kept; journal-mode selection not read [U] |
| EXT4-INODE-020 | 4, 5 | stored; GETFLAGS returns only visible bits (DIRTY, COMPRBLK, NOCOMPR yes; the 0x00800000, 0x01000000, 0x04000000, 0x08000000, 0x80000000 bits no) |
| EXT4-INODE-020 | 4 | IMAGIC untested in `fs/ext4`; e2fsck not covered |
| EXT4-INODE-018 | 4 | TOPDIR on a regular file read as stored; only parents are tested (IA:459) |
| EXT4-INODE-018, -042 | 4, 5 | PROJINHERIT stored; GETFLAGS hides it for regular files |
| EXT4-VAL-INODE-022 | 2.2 | type switch; device decode rules |
| a removed case | 2 (7) | checksum words ignored without metadata_csum; not rewritten |
| a removed case | 2 (4, 7, 10) | zero slot: with HANDLE `-ESTALE` before checksum; otherwise on metadata_csum a bad checksum (`-EFSBADCRC`) fires before the links test; without it `-ESTALE` |
| a removed case | 2 (10), 3.1, 10.1 | freed by the driver: by number `-ESTALE`; dtime written as `(u32)` seconds (I:306) |
| EXT4-INODE-018 | 2 (11), 4 | flags kept; SYNC, DIRSYNC, NOATIME mapped to `S_*`; DAX conditional |
| a removed case | 2 (10) | links 0: `-ESTALE` silently (errors= not involved) unless read during orphan cleanup with nonzero mode, where flags 0 means block-mapped and `i_block` is validated as block numbers (step 21) |
| EXT4-SPECIAL-002, -7100, -7101 | 13 | inode 1 never loaded; the bad block list is not consulted; e2fsck not covered |
| EXT4-VAL-INODE-013 | 2 (17), 7 | `HAS_XATTR_SPACE` false at 128 bytes; `ext4_get_max_inline_size` 0 when `i_extra_isize == 0` (IN:115-116); mount-time rejection of the combination not found (grep of `inline_data` in S: only DAX, S:4821) |
| a removed case | 2 (10) | by number `-ESTALE`; unreachable by name |
| a removed case | 2 (10) | `-ESTALE` at run time (inode.c:5449-5459), dtime not examined; during orphan cleanup passes step 10 |
| EXT4-INODE-020 | 4 | bit 0x00400000: no test; extents past EOF read by the mapping unit |
| EXT4-VAL-INODE-014 | 2 (5, 7, 18), 6 | extra 4: checksum_hi covered, no time extras, crtime {0,0}, version 32-bit, projid default |
| EXT4-VAL-INODE-014 | 6 | per-field `FITS` of `_extra`: extra 8 -> ctime only; 12 -> ctime, mtime; 16 -> all three |
| EXT4-VAL-INODE-014 | 6 | extra 20: crtime seconds only |
| EXT4-VAL-INODE-014 | 6, 2 (19) | extra 24: crtime with extra; version_hi needs >= 28 |
| EXT4-VAL-INODE-014 | 7 | magic looked for at `128 + extra` |
| EXT4-VAL-INODE-014 | 7 | `HAS_XATTR_SPACE` false: silent, `i_inline_off 0` |
| EXT4-VAL-INODE-021 | 2 (8), 10.1 | projid ignored without the feature; a later write stores 0 |
| EXT4-INODE-033 | 2 (13) | `ext4_inode_blocks` tests the feature first; e2fsck not covered |
| EXT4-VAL-INODE-014 | 2 (8) | 128-byte inode: projid default; `FS_IOC_FSSETXATTR` refusal not read [U] |
| EXT4-INODE-035 | 4 | reserved and extra-area bytes never read; kept on write (`ext4_fill_raw_inode` does not clear, only `STATE_NEW` does, I:5787-5788) |
| EXT4-VAL-INODE-023, -002, -003 | 2 (8) | halves combined unless `nouid32` / `DEFM_UID16`; 65535 stays 65535 |
| EXT4-VAL-INODE-025 | 2 (8) | **DIFF**: 4294967295 combined correctly but `make_kuid(init_user_ns, 0xFFFFFFFF)` is INVALID_UID (init map covers 0..4294967294) |
| a removed case, -013 | 2 (8), 10.1 | read as stored; the driver zeroes high halves of a deleted inode at write (I:4806-4809) |
| EXT4-VAL-SPECIAL-001, -002, -912 | 2.2 | decode formulas; `0xFFFF` old form = 255:255; `i_block[1] = 0xFFFFFFFF` -> 4095:1048575 |
| EXT4-VAL-INODE-022 | 2.2 | FIFO, `i_block` not read beyond [0], [1] |
| EXT4-VAL-SPECIAL-003 | 2.2 | `init_special_inode` ignores rdev for FIFO and socket |
| EXT4-VAL-TIME-001 | 6 | 32-bit signed |
| EXT4-VAL-TIME-002, -003, -004, -006, -008 | 6 | `base + (epoch << 32)` |
| EXT4-VAL-TIME-004 | 6 | `(extra & ~3) >> 2` |
| a removed case | 6 | 256-byte inode with zero extras decodes to epoch 0 |
| EXT4-VAL-TIME-005, -014 | 6, 5 | crtime needs in-memory extra >= 20; btime reported under the same test |
| a removed case, -016 | 4 | raw dtime, no check |
| EXT4-VAL-TIME-006, -018, -019 | 6 | decode gives the stored value; clamping is on write (H:913-920) |
| EXT4-VAL-TIME-007, -600 | 6 | decode adds epoch; for -600 nanoseconds may exceed 10^9 (ctime normalised into seconds, atime and mtime not); e2fsck not covered |
| EXT4-VAL-TIME-001 | 6 | signed read |
| a removed case | 6 | crtime zero read as 0 |
| EXT4-VAL-TIME-007 | 6 | ctime normalised (fs/inode.c:2827-2834) |
| EXT4-VAL-TIME-007 | 6 | atime, mtime, crtime unnormalised |
| EXT4-VAL-XATTR-001, -002, -003, -004 | 7, 8 | in-inode first, block on `-ENODATA` |
| EXT4-VAL-XATTR-003 | 8 (i) | sorted lookup in blocks stops early |
| EXT4-VAL-XATTR-005 | 8 (i), 7 | in-inode lookup scans everything |
| EXT4-VAL-XATTR-003, -008, -009, -010 | 7, 8 | bounds tests with padding; zero size skips offsets; fills allowed (`>` tests) |
| EXT4-VAL-XATTR-009, -012, -014, -015, -4201, -4202, -6066 | 8, 9 | `h_refcount`, `h_hash` never read for lookups; cache key and reusable flag |
| EXT4-XATTR-015, -017, -990 | 9, 10 | `e_hash` verified only for EA-inode entries (unsigned then signed) |
| EXT4-VAL-XATTR-011, -019, -020, -021, -950 | 10 | EA inode reads, ref count in ctime and version, hash in atime |
| EXT4-VAL-XATTR-012, -3850 | 10, 8 (j) | driver limit 1<<24; getxattr(2) caps at 65536 then `-E2BIG` |
| EXT4-VAL-XATTR-013 | 10 | EA inode block-mapped: read through the same mapping |
| EXT4-VAL-XATTR-014 | 10 (c) | Lustre branch traced: ref forced to 1, hash check skipped; `i_nlink` must still be 1 |
| EXT4-VAL-XATTR-015 | 8 | index 1 handler |
| EXT4-VAL-XATTR-016 | 8 | suffix <= 255 checked in `ext4_xattr_get`; VFS full-name limit 255; see note in section 8 |
| EXT4-VAL-XATTR-023 | 10.1, 7 | magic 0 -> no scan |
| EXT4-VAL-SYMLINK-013 | 2 (13, 21) | raw `i_blocks`; fast-symlink test uses cluster size for the xattr block |
| EXT4-VAL-XATTR-020 | 8 (f) | offset 0xFFFC accepted |
| EXT4-VAL-XATTR-025, -6057 | 7 | exactly 8 bytes: scan passes with no entry; 4 bytes: not scanned |
| EXT4-VAL-SUPER-004 | 10 (orphans), 3.1 | **DIFF**: `ext4_orphan_get` loads with NORMAL; EA flag refused; not deleted |
| EXT4-ALLOC-001 | 8 (a) | `i_file_acl` 0: no block read |
| a removed case | 8 (c), 1 | invalid header `-EFSCORRUPTED` on a block read; an attribute found in the inode never reads the block; with a journal a set/remove reads it anyway; ACL permission checks of non-owners fail the same way |
| EXT4-ORPHAN-014 | 10 (orphans), 3.1 | orphan file slot skipped; mount continues; `EXT4_ERROR_FS` set |
| EXT4-VAL-CSUM-001, -4001 | 8 (e) | no checksum read without `metadata_csum` |
| EXT4-VAL-XATTR-022 | 8 (list), 9 | index without handler: skipped |
| EXT4-VAL-XATTR-023 | 7, 2 (17) | magic mismatch: silent, `i_inline_off 0`; **DIFF**: the tail of the record (file read through `ext4_read_inline_folio`) is not reached through `ext4_readpage_inline` (IN:549-552 returns `-EAGAIN` first) and iget step 21 validates the `i_block` words as block numbers first |
| a removed case | 8 (i) | stops at first larger entry in a block |
| EXT4-VAL-XATTR-024 | 10 | seed with `ea_inode` and no `metadata_csum` |
| EXT4-VAL-ACL-001 | 9 | empty name accepted; VFS `-EINVAL` |
| EXT4-DMG-XATTR-026 | 9, 8 | in-inode value wins; list twice |
| EXT4-XATTR-053 | 7, 9 | EA entry offset ignored |
| a removed case, -701, -702 | 7, 8, 9 | order, empty areas |
| EXT4-VAL-XATTR-019, -970 | 8, 2 (13) | block number with high word; `blocknr` LE64 seed |
| EXT4-XATTR-056 | 8 (c, e) | `h_reserved` not read; checksum covers it |
| EXT4-VAL-XATTR-018 | 10 | 128-byte inode: hash clamped, read fails `-EFSCORRUPTED` (warning, no errors=) |
| EXT4-GRD-INODE-029 | 2 (5), 10.1, 3 (FC) | read: step 5 `error-on-access`, remount-ro under policy; write path unreachable from disk (re-check I:6538-6544); FC replay iget failure returns `-EFSCORRUPTED` to jbd2 (mount outcome U); root inode: refuse-mount |
| EXT4-INV-INODES-002 | 13 | S:4593-4597, rev 1 only |
| EXT4-INV-INODES-003 | 3 | S:5637-5642: also requires `S_ISDIR` |
| EXT4-INV-INODES-004 | 2 (10), 3 | SPECIAL callers: `ext4_error_inode` + `-EFSCORRUPTED`; root and journal: refuse-mount; others: U (caller effect) |
| EXT4-INV-INODES-005 | 13, 2 (22) | reserved inodes not loaded except those listed; resize inode mode 0: bogus mode at online resize |
| EXT4-INV-INODES-006, -010, -011 | 13 | inode 1 never read |
| EXT4-INV-INODES-009 | 4 | dtime not compared |
| EXT4-INV-INODES-010 | 4 | IMAGIC untested |
| EXT4-INV-INODES-011 | 2 (21), 2.1 | no flag: block-map validation of words 0..11; each nonzero word needs `first_data_block < w < blocks_count` and not in the system zone (system zone absent for the root load); with the extent header the first word is `0xF30A \| entries << 16`, second `eh_max \| depth << 16` (conditional on volume size) |
| EXT4-VAL-INODE-030 | 2 (12, 21), 2.2 | no test on special files; both flags -> refused (step 12); `INLINE_DATA_FL` alone with no `system.data`: no inline |
| EXT4-INV-INODES-013 | 2.2 | symlink refused; others not tested |
| EXT4-INV-INODES-014 | 2 (14) | `lo` only unless largedir; the bound test still applies |
| EXT4-CHK-INODE-031 | 2 (22, 24), 2.2 | bogus mode; inode 5 -> bad inode refused unless BAD |
| EXT4-INV-INODES-016 | 2 (15), 2.2 | `INDEX_FL` on a special file: refused only if `!dir_index && metadata_csum`; `i_block[4..14]` unread |
| EXT4-GRD-INODE-032 | 2 (14), 12 | `>` bound; write rows 12 |
| EXT4-GRD-INODE-033 | 2 (14), NM:55-102 | iget: bound only; `ext4_append`: `block = i_size >> blkbits`, mapped -> "Logical block already allocated", `-EFSCORRUPTED` (after the `s_max_dir_size_kb` test) |
| EXT4-INV-INODES-019 | 2 (13) | not counted |
| EXT4-GRD-INODE-033 | 2 (14), 14 | v7.3 ignores the high word for directories without largedir; v2.6.28 combined it |
| EXT4-GRD-XATTR-041 | 2 (13) | high word only with 64bit |
| EXT4-INV-INODES-022 | 2 (16) | never read |
| EXT4-DMG-INODE-034 | 2 | per-inode tests only |
| EXT4-INV-INODES-024 | 3.1 | read as orphan link only in `ext4_orphan_get`: `> s_inodes_count` strict |
| EXT4-INV-OWNER-001 | 4 | no reader or writer code |
| EXT4-INV-XATTR-001, -002, -003 | 8 (c, e) | magic and `h_blocks` tested on every read; checksum once per verified buffer; read, set and mount (root, in-inode excluded: block only) |
| EXT4-GRD-XATTR-031, -005 | 7, 8 (f) | tests of section 7; in-inode: iget failure (root: refuse-mount); a too-small area (< 8) is not scanned |
| EXT4-VAL-XATTR-034 | 7 | no overlap test between values |
| EXT4-INV-XATTR-007, -008 | 7 | tests (d) |
| EXT4-GRD-XATTR-036 | 10 (a) | at value read time |
| EXT4-GRD-XATTR-037 | 7, 10 (e) | zero size at scan (errors= applies); size mismatch at read (warning only) |
| EXT4-INV-XATTR-011, -012, -014 | 10, 2 (24) | flag tests of `check_igot_inode`; HANDLE lookups `-ESTALE` |
| EXT4-INV-XATTR-014 | 10 (d) | `ext4_error`, errors= applies |
| EXT4-INV-XATTR-015 | 10, 10.1 | read: not tested; write: ref wraparound only |
| EXT4-CHK-XATTR-038, -018 | 10 (g) | warning, no errors= |
| EXT4-CHK-XATTR-040 | 9 | not verified on read; recomputed for the modified entry on write |
| EXT4-INV-XATTR-019 | 9, 10.1 | not read; release frees at `ref == 1` |
| EXT4-GRD-XATTR-041 | 2 (20) | range and system zone |
| EXT4-DMG-XATTR-042 | 2 (13) | feature not tested (`ext4_has_feature_xattr` appears only in X:852, 859 on the set path) |
| EXT4-CHK-XATTR-043 | 11 | `-EINVAL`, no errors= |
| EXT4-INV-XATTR-023 | 7 | NUL in a name; in-inode failure belongs to iget |
| EXT4-GRD-XATTR-044 | 7 | tested for every entry, not only EA entries |
| EXT4-INV-XATTR-025 | 2 (24), 10 | two errors logged (first sets the policy) |
| EXT4-INV-XATTR-026 | 10, 7 | `INLINE_DATA_FL` with a `system.data` entry sets `STATE_XATTR` and is refused by "ea_inode with extended attributes"; without the entry it is block-mapped (step 21); no test of the flag itself |
| EXT4-CHK-XATTR-045 | 8 (list), 9 | index 0 in a block: not tested |
