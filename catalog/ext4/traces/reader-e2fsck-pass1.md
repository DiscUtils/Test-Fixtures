# Reader trace: e2fsck pass 1 (inodes, xattrs, ACL, encryption, verity)

Reader: e2fsck, e2fsprogs v1.47.4 (default build, no `CONFIG_DEVELOPER_FEATURES`, little-endian host). Scope: inode scan and pass 1, with the
pass 2 / 3 / 4 steps that act on what pass 1 marks. Rules version 4.

Pointers: `X.c:N sym` = `e2fsprogs:e2fsck/X.c:N` (pass1.c, pass1b.c, pass2.c, pass3.c, pass4.c, problem.c, util.c, region.c, ea_refcount.c,
encrypted_files.c, super.c, unix.c). `lib/X.c:N` = `e2fsprogs:lib/ext2fs/X.c:N` (inode.c, csum.c, ext_attr.c, blknum.c, valid_blk.c,
symlink.c, read_bb.c, badblocks.c; `lib/ext2fs.h`, `lib/ext2_fs.h` likewise). Tags: **[t]** traced (followed in the code), **[d]** documented
(a comment or message text states it), **[u]** unobserved (the code does not settle it; reason given). "Absent" claims are [t] only where
the search is named (grep over `e2fsck/*.c` at v1.47.4).

## 1. How a problem becomes an outcome (all passes)

`fix_problem` (problem.c:2514) decides every outcome below. [t]

| Run mode | Answer to a prompting problem | Side effect |
|---|---|---|
| `-y` | yes | `E2F_FLAG_PROBLEMS_FIXED` set when answered yes (2669-2673) |
| `-n` (`E2F_OPT_NO`, also sets read-only) | no (`def_yn` 0, 2560-2563) | `ext2fs_unmark_valid` unless the code has `PR_NO_OK` (2648-2649): exit status 4 |
| `-p` (preen) | `def_yn` (yes, or no for `PR_PREEN_NO`) only if the code has `PR_PREEN_OK`; any other prompting code calls `preenhalt` (2620-2621) and the run stops | prints the answer |
| interactive | `ask` | as above |

`PROMPT_NONE` codes print and return `def_yn` (2626-2630); `PR_FATAL` calls `fatal_error` (abort, 2623-2624). `PROMPT_CONTINUE` codes
that pass 1 tests with `!fix_problem` abort on "no" (pass1.c:1764). Defaults can be changed by `e2fsck.conf` `[problems]` keys
(`preen_ok`, `no_ok`, `force_no`, `not_a_fix`, `no_default`, `max_count`; problem.c:2530-2556) [t]; a default build reads that profile.

Vocabulary used below: *clear inode* = `e2fsck_clear_inode` (pass1.c:2860: i_flags 0, links 0, dtime set, bit cleared from the used/dir/reg/bad
maps, inode written; reserved inodes also get i_block zeroed; the blocks are freed later by pass 5 because they were not marked found);
*clear xattr* = `clear_extattr` (pass1.c:2763-2768: `i_file_acl` set 0, inode written; the block itself is not freed or edited here;
in-inode: only the 4-byte magic is zeroed, pass1.c:597-602).

Codes used (problem.c line; prompt; flags):

| Code | Line | Prompt | Flags |
|---|---|---|---|
| PR_1_EXTRA_ISIZE | 967 | FIX | PREEN_OK |
| PR_1_EA_TIME_OUT_OF_RANGE | 1245 | FIX | PREEN_OK, NO_OK |
| PR_1_LOW_DTIME | 833 | FIX | latch PR_LATCH_LOW_DTIME (asks PR_1_ORPHAN_LIST_REFUGEES first, 840; 2381) |
| PR_1_ZERO_DTIME / PR_1_SET_DTIME / PR_1_ROOT_DTIME | 571 / 577 / 561 | FIX | PREEN_OK |
| PR_1_ROOT_NO_DIR | 557 | CLEAR | none |
| PR_1_RESERVED_BAD_MODE | 566 | CLEAR | PREEN_OK |
| PR_1_INVALID_BAD_INODE | 1078 | CLEAR | none |
| PR_1_INODE_IS_GARBAGE | 1088 | CLEAR | none |
| PR_1_INODE_ONLY_CSUM_INVALID | 1094 | FIX | PREEN_OK |
| PR_1_SET_IMAGIC | 799 | CLEAR | none |
| PR_1_SET_IMMUTABLE | 805 | CLEAR | PREEN_OK, **PREEN_NO**, NO_OK |
| PR_1_SPECIAL_EXTENTS_IDATA | 1177 | CLEAR | PREEN_OK, **PREEN_NO**, NO_OK |
| PR_1_SET_NONZSIZE | 812 | FIX | PREEN_OK |
| PR_1_UNSET_EXTENT_FL | 1036 | FIX | PREEN_OK |
| PR_1_EXTENTS_SET / PR_1_EXTENT_FEATURE | 1024 / 1030 | CLEAR / FIX | none |
| PR_1_INLINE_DATA_FEATURE / PR_1_INLINE_DATA_SET / PR_1_INLINE_DATA_NO_ATTR | 1134 / 1140 / 1170 | FIX / CLEAR / TRUNCATE | PREEN_OK / none / none |
| PR_1_EA_INODE_NONREG | 1313 | CLEAR_FLAG | none |
| PR_1_EA_INODE_FEATURE | 1318 | FIX | PREEN_OK |
| PR_1_BAD_I_SIZE / PR_1_BAD_I_BLOCKS | 614 / 619 | FIX | PREEN_OK |
| PR_1_ZERO_LENGTH_DIR | 583 | CLEAR | PREEN_OK |
| PR_1_READ_EA_BLOCK / PR_1_BAD_EA_BLOCK / PR_1_EA_MULTI_BLOCK / PR_1_EA_ALLOC_COLLISION / PR_1_EA_BAD_NAME / PR_1_EA_BAD_VALUE | 850 / 855 / 875 / 885 / 890 / 895 | CLEAR | none |
| PR_1_INODE_EA_ALLOC_COLLISION | 1100 | CLEAR | none |
| PR_1_ATTR_NAME_LEN / PR_1_ATTR_VALUE_SIZE / PR_1_ATTR_HASH / PR_1_ATTR_VALUE_EA_INODE / PR_1_ATTR_NO_EA_INODE_FL | 972 / 987 / 992 / 1251 / 1257 | CLEAR | PREEN_OK |
| PR_1_ATTR_SET_EA_INODE_FL | 1262 | FIX | PREEN_OK |
| PR_1_EA_BLOCK_ONLY_CSUM_INVALID | 1118 | FIX | none |
| PR_1_EXTATTR_REFCOUNT | 865 | FIX | none |
| PR_1_MISSING_ENCRYPTION_XATTR | 1283 | CLEAR_FLAG | none |
| PR_1_CORRUPT_ENCRYPTION_XATTR | 1288 | CLEAR_INODE | none |
| PR_2_* (process_bad_inode): BAD_MODE 1563, BAD_CHAR_DEV 1595, BAD_BLOCK_DEV 1600, BAD_FIFO 1666, BAD_SOCKET 1671, INVALID_SYMLINK 1696, FILE_ACL_BAD 1701, FILE_ACL_ZERO 1543, I_FILE_ACL_HI_ZERO 1811 (PREEN_OK), FADDR_ZERO 1538, DIR_SIZE_HIGH_ZERO 1548, FRAG_ZERO 1553, FSIZE_ZERO 1558, BLOCKS_HI_ZERO 1791 | | CLEAR | none (except as marked) |
| PR_2_FEATURE_LARGE_FILES | 1706 | FIX | PREEN_OK |
| PR_2_BAD_ENCRYPTED_NAME / PR_2_UNENCRYPTED_FILE / PR_2_INCONSISTENT_ENCRYPTION_POLICY | 1849 / 1854 / 1859 | CLEAR | none |
| PR_2_ADJ_EA_REFCOUNT / PR_1B_ADJ_EA_REFCOUNT | 1745 / 1365 | NONE | PR_FATAL / none |
| PR_3_LPF_ENCRYPTED | 2031 | CLEAR | none |
| PR_4_EA_INODE_REF_COUNT / PR_4_BAD_REF_COUNT / PR_4_EA_INODE_SPURIOUS_FLAG | 2105 / 2094 / 2119 | FIX / FIX / CLEAR | PREEN_OK |

## 2. Inode scan (libext2fs) before pass 1 sees an inode

Scan opened at pass1.c:1393 with flags `EXT2_SF_SKIP_MISSING_ITABLE | EXT2_SF_WARN_GARBAGE_INODES` (1401-1402). [t]

**2.1 Which inodes are read.** `ext2fs_open_inode_scan` sets `inodes_left = s_inodes_per_group - bg_itable_unused` when
`ext2fs_has_group_desc_csum` (metadata_csum or gdt_csum; lib/inode.c:196-208; ext2fs.h:815-818), and `EXT2_SF_DO_LAZY` (inode.c:228-229), which
skips a whole group whose `EXT2_BG_INODE_UNINIT` flag is set (inode.c:639-642). Without group checksums every inode of every group is read.
So the last `bg_itable_unused` inodes of a group are never given to pass 1 on a group-checksum volume (their content is never examined,
whatever it holds). A group with a zero inode-table location is skipped (`SKIP_MISSING_ITABLE`, 645-650). [t]

**2.2 Inode checksum.** `ext2fs_get_next_inode_full` (inode.c:601-744) verifies each inode with `ext2fs_inode_csum_verify` (csum.c:651-692) unless the
block was judged all-good, and returns `EXT2_ET_INODE_CSUM_INVALID` (692-716). Pass 1 does not stop on it (pass1.c:1471-1473): `failed_csum` is
set (1491). [t]
- Without metadata_csum the verify returns 1 at once (csum.c:659); the set function does nothing either (701-702): stale `i_checksum_lo` (offset 124) and `i_checksum_hi` (130) are never read nor cleared. [t]
- With metadata_csum: `has_hi` = inode size > 128 and `i_extra_isize >= 4` (EXT4_INODE_CSUM_HI_EXTRA_END, csum.c:662-663); otherwise only the low 16 bits are compared (673). The crc covers inum, `i_generation` and the whole `s_inode_size` record with both checksum words zeroed (621-649). [t]
- A mismatch is forgiven when the first 128 bytes are all zero (csum.c:678-691); the bytes beyond 128 are not looked at. [t]
- A failed checksum is repaired at the end of the inode only if nothing else fixed the inode: `FINISH_INODE_LOOP` -> `recheck_bad_inode_checksum` (pass1.c:901-931, 995-1016): re-read; if still failing, `PR_1_INODE_ONLY_CSUM_INVALID` (FIX, PREEN_OK) and rewrite (the write recomputes the checksum). Any other fix that rewrites the inode sets `failed_csum = 0` (many sites, e.g. 1517, 1538, 1643, 1721). `continue` paths that skip `FINISH_INODE_LOOP` (after clear-inode, 1571-1574, 1591-1592, 1684-1685) leave a bad checksum unreported for that inode. [t]

**2.3 Garbage detection.** `check_inode_block_sanity` (inode.c:433-517), active because of `EXT2_SF_WARN_GARBAGE_INODES`: for each inode buffer it counts "insane" inodes
per inode-table block: bad checksum (also counted in `checksum_failures`), or (checksum ok and) `extent_head_looks_insane` (EXTENTS_FL set and
`ext2fs_extent_header_verify` fails, 419-426, regardless of links) or `block_map_looks_insane` (regular file, directory or symlink larger than 60
bytes, neither extents nor inline, `i_links_count != 0`, and more than `EXT2_N_BLOCKS/2` = 7 of the 15 `i_block` words nonzero and outside
`[s_first_data_block, blocks_count)`, 389-417). When the running count for a block exceeds `inodes_per_block / 2` (489) the block is marked
`IBLOCK_STATUS_INSANE`; every inode read from it then returns `EXT2_ET_INODE_IS_GARBAGE` instead of 0 / CSUM_INVALID (732-734). The test is skipped when
`inodes_per_block < 2` (458-459: inode size equal to block size). [t]
Pass 1 reaction (pass1.c:1485-1490): only if `i_links_count > 0`, `PR_1_INODE_IS_GARBAGE` (CLEAR, not PREEN_OK): yes -> clear inode (data lost: the inode is
freed); then the loop continues with `errcode` 0 and `failed_csum` 0. With links 0 the garbage inode is not prompted; `failed_csum` is 1. [t]

**2.4 Bad-block list.** If the bad blocks inode lists a block of an inode table the scan returns `EXT2_ET_BAD_BLOCK_IN_INODE_TABLE` for each inode in it
(inode.c:707-709, 729-730). Pass 1 (1441-1470): for inode 1 itself: `PR_1_BADBLOCKS_IN_BADBLOCKS` (CLEAR_INODE; yes -> clear inode 1, drop the list, reread it, restart pass 1, 1447-1463); for any other inode: mark it in
`inode_bb_map` and `inode_used_map` and `continue` (1465-1469): **its content is not read by pass 1**; pass 2 `PR_2_BB_INODE` clears directory entries naming it (pass2.c:1463-1470), pass 4 skips it (pass4.c:216-221). [t]

## 3. Order of tests per inode (`e2fsck_pass1`, pass1.c:1428-2080)

Same-bytes precedence for a live inode; a later row does not run if an earlier row `continue`s. [t]

| # | Line | Test | Applies to |
|---|---|---|---|
| 1 | 1485 | garbage (2.3) | all |
| 2 | 1510 | `PR_1_LOW_DTIME` | any inode with `i_dtime != 0` (also links 0) |
| 3 | 1521-1543 | links 0: `PR_1_ZERO_DTIME` then `continue` | `ino >= first_ino` and not a reserved quota inode |
| 4 | 1545 | casefold flag, EA_INODE_FL non-regular (1554-1563), then `track_ea_inode` | links > 0 or ino < first_ino |
| 5 | 1566-1575 | both INLINE_DATA_FL and EXTENTS_FL: `fix_inline_data_extents_file` | |
| 6 | 1578-1652 | INLINE_DATA_FL checks (feature, system.data present) | `ino >= first_ino` |
| 7 | 1669-1723 | extents flag vs feature, unset EXTENTS_FL | links > 0 or inode 1, 2, 8 |
| 8 | 1725-1905 | per-number branches (bad blocks 1, root 2, journal 8, quota, orphan file, other reserved < first_ino) | |
| 9 | 1907 | `i_links_count == 0` -> `continue` | all remaining |
| 10 | 1921 | `PR_1_SET_DTIME` | links > 0 |
| 11 | 1929-1965 | `mark_inode_bad` conditions (faddr, Hurd frag/fsize, dir i_size_high w/o largedir, file_acl_high, blocks_hi), imagic | |
| 12 | 1967 | `check_inode_extra_space` (extra_isize, in-inode xattrs, time) | |
| 13 | 1968 | `check_is_really_dir` | |
| 14 | 1974 | fast symlink with EXTENTS_FL | |
| 15 | 1983 | encrypted: `add_encrypted_file` | ENCRYPT_FL |
| 16 | 1987-2040 | type dispatch and special-file checks; anything else `mark_inode_bad` | |
| 17 | 2041-2067 | `check_blocks` (external xattr block, size, blocks) now, or queued for block-mapped inodes (`inodes_to_process`) | |

Test 15 runs before the external xattr block is validated (test 17), so the encryption context is read from a block pass 1 has not yet checked (12.2).

## 4. Liveness: links, dtime, orphan list

| Where / when | Condition | Outcome |
|---|---|---|
| pass 1 start, pass1.c:1372-1377 | not read-only and `s_last_orphan != 0` | `s_last_orphan = 0`, super marked dirty (the list is not followed; pass 1 treats orphan inodes by the tests below) [t] |
| pass1.c:1411-1417 | `s_wtime`, `s_mtime` or `s_mkfs_time` is nonzero **and** `< s_inodes_count` | `low_dtime_check = 0` (a volume whose clock reads like an inode number) [t] |
| pass1.c:1510-1519 | `i_dtime != 0 && low_dtime_check && i_dtime < s_inodes_count` | `PR_1_LOW_DTIME` (FIX, latch): yes -> `i_dtime = links ? 0 : ctx->now`, write inode, `failed_csum = 0`. Fires before the links tests: also on inodes with links 0 [t] |
| pass1.c:1530-1542 | links 0, `ino >= first_ino`, not quota-reserved: `!i_dtime && i_mode` | `PR_1_ZERO_DTIME`: yes -> `ext2fs_set_dtime` (`now`, raised to `s_inodes_count` when smaller, ext2fs.h:2400-2411), write. Then `continue`: inode not marked in use, nothing else checked [t]. `i_flags` and the block map are not looked at. |
| pass1.c:1907-1910 | links 0 and `ino < first_ino` (or quota reserved) after the branches of 5 | `continue`: not marked in use except where the branch marked it (5) [t] |
| pass1.c:1921-1927 | links > 0 and `i_dtime != 0` | `PR_1_SET_DTIME`: yes -> `i_dtime = 0`. Root has its own test first, `PR_1_ROOT_DTIME` (1792-1799) [t] |
| pass 5 / pass 4 | an inode left with links 0 is simply not in `inode_used_map`: pass 5 frees its bitmap bit and blocks; pass 4 does not visit it | [d] (not read here) |

Consequences: an inode freed by the driver (links 0, dtime = deletion time, bitmap bit clear) or by e2fsck (`e2fsck_clear_inode`: flags 0, links 0,
dtime >= s_inodes_count) is skipped after row 3 without any content check; the extent or block map left in it is never read [t]. A stale
`i_flags`/`i_block` of a freed inode therefore never reaches `check_blocks`. An inode with links 0, `i_mode != 0`, `i_dtime == 0`, `ino >= first_ino`
gets `PR_1_ZERO_DTIME` (fix-no-loss, data not freed by this step). A deletion time `< s_inodes_count` on an otherwise-fine live or dead inode gets
`PR_1_LOW_DTIME` unless the superblock times disable the test. [t]

## 5. Inode numbers with their own rules (pass1.c:1725-1905)

| Inode | Test and outcome |
|---|---|
| 1 (bad blocks) | After the extents-flag tests: `failed_csum || i_mode || i_uid || i_gid || i_links_count || INLINE_DATA_FL || i_file_acl` -> `PR_1_INVALID_BAD_INODE` (CLEAR): yes -> first 128 bytes zeroed, written (bad-block list lost). `i_size`, `i_blocks`, `i_block` are not part of the test (1728-1737). Then the block list is walked, see 15. Never reaches `check_blocks`. [t] |
| 2 (root) | not a directory -> `PR_1_ROOT_NO_DIR` (CLEAR): yes -> clear inode (`goto clear_inode`). If left (no), pass 3 aborts `PR_3_ROOT_NOT_DIR_ABORT` (pass3.c:173-177). Root `dtime && links` -> `PR_1_ROOT_DTIME`. Falls through to the general path (links 0 -> `continue`, so pass 3 `PR_3_NO_ROOT_INODE` recreates it, fix-no-loss; "no" -> `PR_3_NO_ROOT_INODE_ABORT`, pass3.c:181-185). The root is not checked against encryption policy of a parent; an encrypted root is recorded by `add_encrypted_file` like any inode (12). [t] |
| 8 (journal) | marked used; if `s_journal_inum == 8`: mode not regular -> `PR_1_JOURNAL_BAD_MODE` (FIX: mode set to S_IFREG), `check_blocks`, `continue`; no links test. Else if links/blocks/i_block[0] set -> `PR_1_JOURNAL_INODE_NOT_CLEAR` (zero the inode). `EXT2_ET_NO_JOURNAL` is a journal.c path, not traced here. [t] |
| quota inodes (reserved 3, 4, project; `quota_inum_is_reserved`, 1196-1205) | marked used; if the `quota` feature is set and the number is in the superblock quota fields: mode not regular -> `PR_1_QUOTA_BAD_MODE`; `check_blocks`; **no links test**. Otherwise a non-clear inode -> `PR_1_QUOTA_INODE_NOT_CLEAR` (zeroed). [t] |
| `s_orphan_file_inum` | same shape with `PR_1_ORPHAN_FILE_BAD_MODE` / `_NOT_CLEAR` (1853-1878). [t] |
| other `< EXT2_FIRST_INODE` (5 boot loader, 6, 7 resize, 9, 10, ...) | marked used; boot loader: directory mode -> `PR_1_RESERVED_BAD_MODE`; resize: mode nonzero and not regular -> same; every other: `i_mode != 0` -> same (CLEAR, PREEN_OK): yes -> `i_mode = 0`, written; then `check_blocks` regardless. [t] |

`EXT2_FIRST_INODE(sb)` is `s_first_ino` for revision 1, 11 for revision 0 (ext2_fs.h:117-118). Whether `s_first_ino >= 11` is enforced is superblock work (super.c), not traced here.

## 6. Inode flags tested by pass 1

Flags the code tests (grep `_FL` in pass1.c): EXTENTS, INLINE_DATA, INDEX, ENCRYPT, CASEFOLD, EA_INODE, IMAGIC, IMMUTABLE, APPEND, HUGE_FILE, VERITY. [t]
Every other `i_flags` bit (SECRM, UNRM, COMPR, SYNC, NODUMP, NOATIME, DIRTY, COMPRBLK, NOCOMPR, JOURNAL_DATA, NOTAIL, DIRSYNC, TOPDIR, NOCOW,
EOFBLOCKS, SNAPFILE*, DAX, PROJINHERIT, RESERVED) is not read anywhere in `e2fsck/*.c` (grep: `TOPDIR_FL|EOFBLOCKS|PROJINHERIT|SNAPFILE|JOURNAL_DATA_FL|COMPRBLK|NOCOMPR|NOCOW|DAX|SECRM|UNRM|NODUMP|NOATIME|NOTAIL|DIRSYNC`: no match) [t].

| Flag | Test | Outcome |
|---|---|---|
| IMAGIC 0x2000 | pass1.c:1951-1965, inodes that reach row 11 (links > 0) | feature `imagic_inodes` set: inode marked in `inode_imagic_map` (pass 4 then skips it, pass4.c:217-218), nothing repaired. Feature clear: `PR_1_SET_IMAGIC` (CLEAR): yes -> flag cleared. An unlinked inode at or above `s_first_ino` never gets here (row 3). Reserved inodes < first_ino never get here (row 8). [t] |
| IMMUTABLE 0x10 / APPEND 0x20 | `check_immutable` (283-293), only for device, FIFO, socket (after the device test passes) and for a symlink that passed the symlink test | `PR_1_SET_IMMUTABLE`: yes -> both bits cleared. Flags `PREEN_NO` and `NO_OK`: with `-p` the default answer is no and with `-n` the volume is **not** marked invalid, so these runs leave the flag and report success [t]. On a regular file or directory: not tested. A symlink that fails the symlink test goes to `mark_inode_bad` (7.4), not here. |
| EXTENTS 0x80000 | row 7 | flag set, feature `extents` clear, links > 0 or inode 1/2/8: header verifies -> `PR_1_EXTENT_FEATURE` (FIX: **sets the feature**); else `PR_1_EXTENTS_SET` (CLEAR) -> clear inode. Flag clear, feature set, links > 0 or 1/2/8, regular file or directory, `i_block` passes `ext2fs_extent_header_verify` -> `PR_1_UNSET_EXTENT_FL` (FIX: flag set, written) (1697-1723) [t] |
| INLINE_DATA 0x10000000 | rows 5-6 | both flags: `fix_inline_data_extents_file` (1039-1116: special file -> `check_extents_inlinedata`; extent header verifies -> `PR_1_CLEAR_INLINE_DATA_FOR_EXTENT`; size small -> `PR_1_CLEAR_EXTENT_FOR_INLINE_DATA`; block-map-looking -> `PR_1_CLEAR_EXTENT_INLINE_DATA_FLAGS`; else clear inode). Flag without feature (ino >= first_ino): if `system.data` reads, `PR_1_INLINE_DATA_FEATURE` sets the feature, else `PR_1_INLINE_DATA_SET` (CLEAR) -> clear inode. Flag with feature: `get_inline_data_ea_size` must find `system.data`; any of 14 libext2fs xattr errors (1614-1628) or not found -> `PR_1_INLINE_DATA_NO_ATTR` (TRUNCATE): yes -> `i_size = 0`, flag cleared, **`i_block` zeroed** (1630-1644): data lost. [t] |
| CASEFOLD | 1545-1552 | non-directory or feature clear -> flag cleared (not in the inputs; lead) |
| EA_INODE 0x200000 | 1554-1563 | non-regular -> `PR_1_EA_INODE_NONREG` (CLEAR_FLAG): yes -> flag cleared; if still set: `track_ea_inode` (438-459) marks the inode as an EA inode with refcount `EA_INODE_NO_REFS` in `ctx->ea_inode_refs` (11) [t]. Only reached when the inode has links > 0 (row 3) or is < first_ino. |
| ENCRYPT 0x800 | row 15 | 12 |
| HUGE_FILE 0x40000 | `check_blocks` 3611-3614, 3689-3691 | 13.3 |
| VERITY 0x100000 | 2996, 3654 only | 13.5 |
| INDEX 0x1000 | `check_blocks` -> `handle_htree` (3580-3587; 2772-2858); device test fails if set (150-151) | directory work; only what the inputs touch: a special file with INDEX_FL is "bad" (7.2) [t] |

## 7. Type, special files, symlinks

**7.1 Dispatch** (pass1.c:1990-2040). Type is `i_mode & S_IFMT` via `LINUX_S_IS*`. Directory: marked in dir map. Regular: reg map. CHR/BLK/FIFO/SOCK: counted only if
`e2fsck_pass1_check_device_inode` passes (7.2), then `check_extents_inlinedata`, `check_immutable`, `check_size`. Symlink: counted only if
`e2fsck_pass1_check_symlink` passes (7.4). Everything else (including a failed special-file or symlink test and a mode with no valid S_IFMT, e.g. mode 0 with links > 0) ->
`mark_inode_bad` (2040, 2308-2327). [t] The mode bits other than S_IFMT (setuid, setgid, sticky, permissions) are never tested. [t]
Before dispatch, `check_is_really_dir` (709-859) may rewrite the mode: for a mode that is not dir/reg/lnk and `i_block[0] != 0`, if the data (inline,
extent block 0, or block-map blocks all valid and unused, not a device with links 1) begins with a valid `.`/`..` pair: `PR_1_TREAT_AS_DIRECTORY`
(FIX): yes -> mode set to S_IFDIR keeping the permission bits. [t]

**7.2 Device, FIFO, socket** (`e2fsck_pass1_check_device_inode`, 141-170): returns 0 (bad) if `INDEX_FL` or `EXTENTS_FL` is set; if `IMMUTABLE_FL|APPEND_FL` is
set and any of `i_block[4]`..`i_block[14]` is nonzero, bad; otherwise good. `i_block[0..3]` are never tested, and `i_block[4..14]` only with the immutable/append flag (comment
at 153-163). `INLINE_DATA_FL` does **not** make it bad. [t] So: the old 16-bit device number (`i_block[0]`), the new 32-bit form (`i_block[0]=0`, `i_block[1]`),
the driver's `i_block[2] = 0`, device maxima, FIFO/socket with nonzero `i_block[0..3]` or nonzero words 4-14 without the flags, all pass.
For a good one: `check_extents_inlinedata` (`PR_1_SPECIAL_EXTENTS_IDATA`: flags cleared; **EXTENTS_FL cannot reach it** because EXTENTS_FL already made the inode bad),
`check_immutable`, `check_size` (`PR_1_SET_NONZSIZE`: `EXT2_I_SIZE != 0` -> size set 0, FIX).
A bad one: `mark_inode_bad`; pass 2 (for an inode named by a directory entry, pass2.c:1537-1549) or pass 4 (`link_counted == 0`, pass4.c:240-245) runs
`e2fsck_process_bad_inode` (pass2.c:1981-2121): `PR_2_BAD_CHAR_DEV` / `_BLOCK_DEV` / `_FIFO` / `_SOCKET` (CLEAR): yes -> `deallocate_inode` (inode freed, **file removed**), the
directory entry is cleared. The same function re-runs the device test on the freshly read inode (2013-2024). [t]
A device inode with `INLINE_DATA_FL` on an inline_data volume (ino >= first_ino) never reaches 7.2 intact: row 6 requires `system.data`; a device has none -> `PR_1_INLINE_DATA_NO_ATTR`
(TRUNCATE) zeroes `i_block` (the device number) and clears the flag; without the feature `PR_1_INLINE_DATA_SET` clears the inode (6). [t]

**7.3 Mode validity** (pass 2): `PR_2_BAD_MODE` (CLEAR) when `i_mode` is none of the seven types (pass2.c:2008-2012): yes -> `deallocate_inode` (file removed). Only run for inodes pass 1 marked bad. [t]

**7.4 Symlinks** (`e2fsck_pass1_check_symlink`, 176-258). Good only if all hold; each failure returns 0 -> `mark_inode_bad` -> pass 2/4 `PR_2_INVALID_SYMLINK` (CLEAR; yes -> `deallocate_inode`, the link is removed): [t]
1. `i_size_high == 0`, `i_size != 0`, no `INDEX_FL` (182-184).
2. Inline data (`INLINE_DATA_FL`): no EXTENTS_FL, `ext2fs_inline_data_size` succeeds and equals `i_size` (186-197).
3. Else "fast" is decided **by size only**: `ext2fs_is_fast_symlink` = symlink with `0 < i_size < 60` (symlink.c:208-212; **not** by `i_blocks`). Fast: EXTENTS_FL -> bad; the buffer is `i_block` (60 bytes) (199-203).
4. Else (size >= 60): extent-mapped: must have exactly one extent in the root (`info.num_entries == 1`, `max_depth == 0`) at `e_lblk 0`, `e_len 1`; block-mapped: `i_block[0]` is the block and `i_block[1..14]` are all 0; the block must lie in `[s_first_data_block, blocks_count)` and be readable; buffer is that block, `buflen = blocksize` (205-245).
5. Length: **encrypted** (`ENCRYPT_FL`): `len = le16(buf[0..1]) + 2`; **plain**: `len = strnlen(buf, buflen)` (247-250). Then `len >= buflen` -> bad; `len != i_size` -> bad (252-256).
So for an encrypted symlink: the stored 2-byte length must satisfy `le16 + 2 == i_size` and `i_size < 60` (fast) or `< blocksize` (slow); a length prefix of 0 with `i_size 2` passes; **no NUL/zero test** on the decoded name and no test that ciphertext is present. A fast encrypted symlink of `i_size` 58 (`le16` 56) passes; one with `i_size` 62 must be a one-block slow symlink (`le16` 60). [t]
Symlink size is not tested by `check_blocks` (`bad_size && !LINUX_S_ISLNK`, 3667). A fast symlink with `EXTENTS_FL` set and no valid blocks (`ext2fs_inode_has_valid_blocks2` false) gets `PR_1_FAST_SYMLINK_EXTENT_FL` (CLEAR: flag cleared) before the symlink test runs (1974-1981). [t]

## 8. i_extra_isize, extra fields, timestamps (`check_inode_extra_space`, pass1.c:620-699)

Runs at row 12 (links > 0, ino >= first_ino or root). [t]

| Step | Line | Condition | Outcome |
|---|---|---|---|
| a | 632-635 | `s_inode_size == 128` | return: no extra, xattr or time test at all |
| b | 642-650 | `i_extra_isize != 0` and (`< 4` or `> s_inode_size - 128` or `& 3 != 0`) | `PR_1_EXTRA_ISIZE` (FIX, PREEN_OK): yes -> if out of range set `s_want_extra_isize`, else round up to a multiple of 4; inode written. **No -> return** (skips c-e) |
| | | `i_extra_isize == 0` | accepted; e2fsck honours the stored 0: the in-inode area starts at offset 128, not 160 [t] |
| c | 662 | `i_extra_isize >= (s_inode_size - 128) - 4` | return (no xattr scan, no time test). 124 on a 256-byte inode returns; 120 scans an 8-byte area |
| d | 665-670 | the 4 bytes at `128 + i_extra_isize` equal `0xEA020000` | `check_ea_in_inode` (9). Otherwise skipped silently (no report) |
| e | 676-697 | `ctx->now < 2 * 2^32` (before 2242; `now` = `time()` or env `E2FSCK_TIME`, e2fsck.c:38-42) and, for any of atime, ctime, crtime, mtime: base word bit 31 set **and** the matching `_extra & 3 == 3` | `PR_1_EA_TIME_OUT_OF_RANGE` (FIX, PREEN_OK, NO_OK): yes -> those epoch bits cleared (`&= ~3`) and the inode written: 2310-2378 becomes 1901-1969 |

Not tested: whether `i_extra_isize` covers the field (the `_extra` words at 132-159 are examined for any `i_extra_isize`, even 4, where they overlap the xattr area; see leads); `s_min_extra_isize` / `s_want_extra_isize` as limits; nanosecond bits (`extra >> 2`); epoch bits 0-2; epoch 3 with bit 31 clear; any value of `i_dtime`
beyond the low-dtime test (4); `i_crtime` zero; i_version, `i_projid`, `i_version_hi`; reserved bytes 126-127 and the area between `i_projid` and `128 + i_extra_isize`. [t]
(grep `projid|i_projid` in e2fsck/*.c: no match. `i_crtime` appears only in the epoch test.)

## 9. In-inode xattr area (`check_ea_in_inode`, pass1.c:461-603)

Entry: magic matched (8d). `storage_size = s_inode_size - 128 - i_extra_isize`; entries start at 4 bytes after the magic; `remain = storage_size - 4`;
a `region` of `[0, storage_size)` tracks occupied bytes. `region_allocate` returns **1 on overlap, -1 when the span leaves the region, and 1 for a zero-length span** (region.c:63-74, 94-98); all call sites test it as truthy, so out-of-range and overlap are the same outcome. [t]

Loop while `remain >= 16` (entry header) and the entry's first 4 bytes are not zero (`EXT2_EXT_IS_LAST_ENTRY`, 501-502), per entry, in this order:
1. `region_allocate(entry offset, EXT2_EXT_ATTR_LEN(e_name_len))` (header + name rounded to 4; 505): overlap or beyond the area -> `PR_1_INODE_EA_ALLOC_COLLISION`.
2. `remain -= 16`; `EXT2_EXT_ATTR_SIZE(e_name_len) > remain` -> `PR_1_ATTR_NAME_LEN` (515-519). (Reached only when step 1 passed, i.e. when earlier values already consumed `remain`.)
3. `remain -= round4(name_len)`.
4. `e_value_inum == 0`: `e_value_size > remain` -> `PR_1_ATTR_VALUE_SIZE` (526-530); `e_value_size != 0` and `region_allocate(4 + e_value_offs, round4(e_value_size))` fails (offset beyond the area, overlap with the header, another value, or the magic) -> `PR_1_INODE_EA_ALLOC_COLLISION` (532-539). There is **no separate value-offset code**: `PR_1_ATTR_VALUE_OFFSET` exists in problem.c:977 but is not raised in v1.47.4 pass1.c. [t]
   Hash: `h = ext2fs_ext_attr_hash_entry` (unsigned name bytes); if `e_hash != 0 && e_hash != h` recompute with signed bytes (541-545); if `e_hash != 0` and still different -> `PR_1_ATTR_HASH`. **`e_hash == 0` is accepted** (547). [t]
5. `e_value_inum != 0`: feature `ea_inode` clear -> `PR_1_EA_INODE_FEATURE` (FIX: feature set), then `check_large_ea_inode` (11); a returned problem goes to the common fix below.
6. `remain -= e_value_size` (only for inum 0); next entry.
After the loop: `region_allocate(offset of the next entry, 4)` for the end marker (579): a missing marker (list runs to the area end) or a value overlapping the marker -> collision. [t] So an attribute that "exactly fills" the area must still leave the 4-byte terminator.
Common fix (584-602): `problem != 0` and `fix_problem` yes -> `*(u32*)header = 0` (magic cleared: **every** in-inode attribute is dropped, including `system.data`), inode written (fix-discards-data). No, or no problem -> `inc_ea_inode_refs` counts EA-inode references of the entries scanned. [t]
Not tested in the in-inode area: the name bytes (NUL allowed, any `e_name_index` including 0), name length 0, value order, duplicate names, sortedness, an `e_value_offs` of an entry with `e_value_inum != 0`, `e_value_size > 1<<24` with `e_value_inum == 0` (bounded by `remain` instead, which is at most inode size). [t]
An area with the magic cleared, or with a different magic, is skipped without a report (8d). A 128 + `i_extra_isize` such that fewer than 8 bytes remain is not scanned (8c). [t]

Ordering note for inline-data inodes: row 6 (pass1.c:1596-1652) reads the same area through libext2fs (`ext2fs_xattrs_read_inode`, lib/ext_attr.c:1047-1131) **before** this scan; libext2fs errors map to `PR_1_INLINE_DATA_NO_ATTR` (6), so on an inline file a corrupt in-inode area is reported as "no system.data" (truncate) rather than as an xattr collision.

## 10. External xattr block (`check_ext_attr`, pass1.c:2493-2769) and its reference count

Called from `check_blocks` (3506) once per inode. [t]

| Step | Line | Test | Outcome |
|---|---|---|---|
| 1 | 2511-2513 | `blk = ext2fs_file_acl_block` (low word, plus `l_i_file_acl_high << 32` **only if the `64bit` feature is set**, lib/blknum.c:547-554) is 0 | return |
| 2 | 2522-2527 | `ext_attr` (xattr) feature clear, or `blk < s_first_data_block`, or `blk >= blocks_count` | `mark_inode_bad`; return 0 (the block is ignored, not counted in i_blocks). Pass 2 `process_bad_inode`: `i_file_acl && !xattr feature` -> `PR_2_FILE_ACL_ZERO` (CLEAR; pass2.c:1999-2006); out of range -> `PR_2_FILE_ACL_BAD` (CLEAR; 2097-2105): yes -> `i_file_acl = 0` (attributes discarded). Both only for an inode named by a directory entry or unreferenced (pass 4) |
| 3 | 2560-2590 | block already validated (`block_ea_map`) | no revalidation; `ea_refcount_decrement`; if that fails (no entry or 0) -> `refcount_extra` incremented |
| 4 | 2597-2607 | `ext2fs_read_ext_attr3` (lib/ext_attr.c:216-239: read; checksum verify (metadata_csum only, csum.c:155-156); header check = `h_magic` is v1 **or** v2 magic and `h_blocks == 1`; the header error wins over the checksum error) | `EXT2_ET_EXT_ATTR_CSUM_INVALID` -> `failed_csum = 1`, continue; `EXT2_ET_BAD_EA_HEADER` -> error dropped; other errors (read failure) -> `PR_1_READ_EA_BLOCK` (CLEAR) |
| 5 | 2611-2617 | `ctx->ext_attr_ver` (default 2; `-E ea_ver=1` sets 1, unix.c:690-703) magic mismatch: `h_magic != 0xEA020000` | `PR_1_BAD_EA_BLOCK` (CLEAR): yes -> clear xattr. No -> continue |
| 6 | 2619-2622 | `h_blocks != 1` | `PR_1_EA_MULTI_BLOCK` (CLEAR) |
| 7 | 2633-2636 | region over `[0, blocksize)`; header span `[0, 32)` | collision cannot happen |
| 8 | 2641 | loop while `entry < block end` and first 4 bytes of the entry nonzero (the **4-byte** terminator, not 16) | per entry below |
| 8a | 2644-2649 | `region_allocate(entry offset, LEN(e_name_len))` fails (overlap or past the block end) | `PR_1_EA_ALLOC_COLLISION`; "no" -> `break` (end scan) |
| 8b | 2650-2657 | `ext_attr_ver == 2 && e_name_index == 0` (ver 1: `e_name_len == 0 || e_name_index != 0`) | `PR_1_EA_BAD_NAME`. No in-block check of the name bytes or of `e_name_len == 0` with a nonzero index |
| 8c | 2658-2665 | `e_value_inum == 0`: `e_value_size > 1<<24` **or** `e_value_offs + e_value_size > blocksize` | `PR_1_EA_BAD_VALUE`. (`==` blocksize is accepted: offs 65532 + size 4 on 64 KiB blocks passes) |
| 8d | 2666-2672 | `e_value_size != 0` and `region_allocate(e_value_offs, round4(e_value_size))` fails | `PR_1_EA_ALLOC_COLLISION`. The value is **not** required to lie past the entry table except through the overlap test |
| 8e | 2674-2685 | hash: unsigned, then signed on mismatch; `e_hash != hash` (a **zero stored hash is a mismatch** here, unlike in-inode) | `PR_1_ATTR_HASH` (CLEAR): yes -> clear xattr. No -> `entry->e_hash = hash` in the buffer only (written only if the checksum repair at step 10 runs) |
| 8f | 2686-2703 | `e_value_inum != 0`: feature `ea_inode` clear -> `PR_1_EA_INODE_FEATURE` (sets feature); `check_large_ea_inode` (11); `quota_blocks` accumulated | |
| 9 | 2707-2710 | `region_allocate(next entry offset, 4)` (end marker) fails | `PR_1_EA_ALLOC_COLLISION` |
| 10 | 2717-2723 | `failed_csum` and no earlier fix: | `PR_1_EA_BLOCK_ONLY_CSUM_INVALID` (FIX): yes -> block rewritten with a recomputed checksum (`ext2fs_write_ext_attr3`, ext_attr.c:251-278) |
| 11 | 2757-2760 | accepted | `inc_ea_inode_refs`; `ea_refcount_store(refcount, blk, h_refcount - 1)`; `mark_block_used`; `block_ea_map` set |

Fields never read by e2fsck at all (grep `h_hash|h_reserved|h_checksum|h_refcount` in e2fsck/*.c: only the refcount sites): `h_hash`, the three `h_reserved` words; the checksum only through libext2fs verify. Entry order (sortedness), duplicate names, `e_value_offs` of EA-inode entries, `e_name_index` values other than 0, NUL bytes in names, name length 0 with a nonzero index, entry hashes of a value in the block being unequal when `e_value_inum != 0` (that is 11) are not checked. [t]
The block checksum seed is `fs->csum_seed` over the **64-bit** block number and the block with `h_checksum` zero (csum.c:129-146): a block at or above 2^32 needs the `64bit` feature for step 1 to build its number. [t]

**Reference count** (pass1.c:2449-2488, 2093-2103; ea_refcount.c). Step 11 stores `h_refcount - 1` as the number of **further** referrers expected (a stored 0 creates no entry, ea_refcount.c:253-266). Each further inode naming the block decrements; at 0 or no entry it increments `refcount_extra` (3). At the end of the pass: entries left in `refcount` (more claimed than found) -> `PR_1_EXTATTR_REFCOUNT` (FIX; message "reference count R, should be N"): yes -> `h_refcount = h_refcount - left`, block rewritten (adjust sign -1); entries in `refcount_extra` -> `h_refcount + extra` (+1). [t] There is no upper bound on `h_refcount` in pass 1: 1024 (`EXT4_XATTR_REFCOUNT_MAX`) and above are accepted when the referrer count agrees (no such constant in e2fsck/*.c). [t] A stored `h_refcount` of 0 on a used block: `h_refcount - 1` wraps in 32 bits to 0xFFFFFFFF; the fix computes `0 + (-1) * (int)count` = 1 (relies on `(int)0xFFFFFFFF == -1`) [t] with that conversion [u: implementation-defined].
The fix does not touch attributes (fix-no-loss). A block whose refcount is read by `adjust_extattr_refcount` goes through `ext2fs_read_ext_attr3` again, so a block with a **failing checksum** or **bad header** makes that function fail: `PR_1_EXTATTR_READ_ABORT` and the adjustment stops (2466-2470). [t]
Later passes that adjust the refcount of a block use `ext2fs_adjust_ea_refcount3` (ext_attr.c:293-329), which reads with checksum verification and header check: an inode freed by pass 2 `deallocate_inode` whose xattr block has a bad header, bad magic, `h_blocks != 1` or a failing checksum (the "no" answers of 5, 6, 10, or a pass 1 that declined) ends in `PR_2_ADJ_EA_REFCOUNT` (PR_FATAL, abort; pass2.c:1901-1915); the same read inside pass 1B's `delete_file` is `PR_1B_ADJ_EA_REFCOUNT` (no prompt, no abort; pass1b.c:722-737). `EXT2_ET_BAD_EA_BLOCK_NUM` (out-of-range block) is turned into count 1 instead. [t]

Orphan block: `clear_extattr` does not release the block; with `i_file_acl` 0 the block is simply not marked found, so pass 5 reports and frees it (block bitmap differences). An allocated-but-unreferenced xattr block is likewise a pass 5 finding (not pass 1). [t for the clear path; pass 5 not read]

## 11. EA inodes (`check_large_ea_inode`, pass1.c:328-394; `track_ea_inode`; pass 4)

Called for every entry with `e_value_inum != 0`, in-inode (9.5) or block (10.8f). Result is a problem code returned to the caller, which then runs `fix_problem` and clears the xattr (block) or the in-inode area. In order: [t]
1. `e_value_inum < EXT2_FIRST_INODE` or `> s_inodes_count` -> `PR_1_ATTR_VALUE_EA_INODE` (338-342). The root and every reserved inode fail this.
2. Read the EA inode with `e2fsck_read_inode` (344). **A checksum failure on that inode is fatal** (`util.c:492-503` `fatal_error`, because `IGNORE_CSUM_ERRORS` is not set): the whole run aborts. (Not for the inode currently scanned, which is stashed.)
3. `e_value_size == 0` or `e_value_size != EXT2_I_SIZE(ea inode)` -> `PR_1_ATTR_VALUE_SIZE` (346-350). No test of the 1<<24 bound for EA-inode entries.
4. Hash: `hash_entry3` = name hash folded (`<<16 | >>16`, `^`) with the EA inode's **`i_atime` taken raw** (`ext2fs_get_ea_inode_hash`, ext_attr.c:185-188; hashing at 112-140): `hash == e_hash` or `signed_hash == e_hash` accepts, `quota_blocks` = size in clusters. The crc32c of the value is **never recomputed** (no crc in pass 1-4: grep `crc32c` no match). [t]
5. Else Lustre check: `ea_inode.i_mtime == owner ino && ea_inode.i_generation == owner i_generation` -> accepted, `quota_blocks = 0` (366-369). Else: EA inode lacks `EA_INODE_FL` -> `PR_1_ATTR_VALUE_EA_INODE`; has the flag -> `PR_1_ATTR_HASH` (370-379).
6. EA inode lacks `EA_INODE_FL`: `PR_1_ATTR_SET_EA_INODE_FL` (FIX): yes -> flag set on the EA inode and written, accepted; no -> `PR_1_ATTR_NO_EA_INODE_FL` returned (383-391).
`e_value_inum` equal to the owning inode is not tested (it passes 1 and 3 if sizes agree). `e_value_offs`, `e_name_index`, the owner/EA inode link counts and the EA inode's mode are not tested here. [t]
Counting: `inc_ea_inode_refs` (408-432) adds one reference per accepted entry (in-inode: each scan; block: once, at first validation, so a shared block counts once whatever its `h_refcount`). `track_ea_inode` (1554-1563) records each inode with `EA_INODE_FL` (links > 0) with `EA_INODE_NO_REFS`.
Pass 4 (`check_ea_inode`, pass4.c:98-151; called when `ea_inode_refs` has an entry for the inode, 225-238):
- recorded but never referenced (`EA_INODE_NO_REFS`) **and** `link_counted == 0` (no directory entry): `PR_4_EA_INODE_SPURIOUS_FLAG` (CLEAR: flag cleared; pass 4 then reconnects it as a normal file). With a directory link and no xattr reference nothing is reported (the code tests `*link_counted == 0`, despite the comment). [t]
- referenced: `link_counted` forced to 1; stored reference count `i_ctime << 32 | l_i_version` (ext_attr.c:195-198) compared with the actual count: unequal **and** `i_ctime != i_atime` -> `PR_4_EA_INODE_REF_COUNT` (FIX: count stored). Equal `i_ctime`/`i_atime` is the Lustre case and is accepted.
- the usual link comparison then runs: `i_links_count != 1` -> `PR_4_BAD_REF_COUNT` (FIX: links set to 1).
- A **zero-links** EA inode (orphan) is skipped by row 3 before row 4 of section 3: it is not tracked or counted in pass 1, its blocks are not marked found. Orphan-list release is pass 0 (`release_orphan_inodes`, super.c), not read here. [t for the pass 1 skip; u for super.c]

## 12. Encryption

**12.1 What pass 1 does.** Row 15: `ENCRYPT_FL` set -> `add_encrypted_file` (encrypted_files.c:364-394). It does not test the `encrypt` feature, `s_encrypt_algos`, `s_encrypt_pw_salt`, `s_encryption_level`, `stable_inodes`, or the block size
(grep `feature_encrypt|stable_inodes|s_encrypt_algos|encrypt_pw_salt|encryption_level` in e2fsck/*.c: no match; the only other `ENCRYPT_FL` uses are journal.c:1043 (journal inode), rehash.c:495, pass3.c:433). [t] Inodes are only seen here when they reach row 15 (links > 0; reserved inodes < first_ino other than root do not).

**12.2 Reading the context** (`get_encryption_policy_id`, 221-278; `read_encryption_xattr`, 142-158). `ext2fs_xattrs_open` (lib/ext_attr.c:1747-1755) fails with `EXT2_ET_MISSING_EA_FEATURE` when **neither** `ext_attr` nor `inline_data` is set; then `ext2fs_xattrs_read` (in-inode area, then the block) and `ext2fs_xattr_get(h, "c")`. Names are built as prefix + short name from the 8-entry table (ext_attr.c:393-414): index 9 has **no prefix**, so the context (index 9, name `c`) is found as the bare name `c`; any other entry with an unmapped index (0, 5, 9, 11 and above) and name `c` would match too (first match in read order: in-inode entries before block entries). [t]
Any error from open/read/get other than out-of-memory -> `NO_ENCRYPTION_POLICY` (237-240): **a corrupt xattr area or block, a missing xattr feature, a bad block number, a bad value size/offset, a bad EA hash, a checksum failure of the xattr block, an `i_extra_isize & 3` (INODE_CORRUPTED, ext_attr.c:1067-1070) are all reported as a missing context.** The read goes through `ext2fs_read_ext_attr3`, so a bad block checksum is such an error, and the block has not been through `check_ext_attr` yet (row 15 before row 17). [t]

**12.3 Outcome by context** (`fscrypt_context_to_policy`, 164-212; `add_encrypted_file`, 380-393):

| Context xattr | Result | Prompt and fix |
|---|---|---|
| absent / unreadable (12.2) | `NO_ENCRYPTION_POLICY` | `PR_1_MISSING_ENCRYPTION_XATTR` (CLEAR_FLAG): yes -> `ENCRYPT_FL` cleared, inode written. The file keeps its ciphertext, plain-looking. No -> unchanged. Then the inode is not recorded as encrypted |
| length 0 | `CORRUPT_ENCRYPTION_POLICY` | `PR_1_CORRUPT_ENCRYPTION_XATTR` (CLEAR_INODE): yes -> `add_encrypted_file` returns -1, `goto clear_inode` (1983-1985): **inode cleared** (fix-discards-data). No -> not recorded |
| version byte 0 | CORRUPT | same |
| version 1 and length != 28 | CORRUPT | same |
| version 2 and length != 40 | CORRUPT | same |
| version 1, length 28 or version 2, length 40 | policy = context without nonce | recorded (`policy_id`); nothing else about the bytes is tested |
| version >= 3 (any length >= 1) | `UNRECOGNIZED_ENCRYPTION_POLICY` (shared id for all of them) | recorded, no prompt |

The policy compared later is: v1: version, both modes, flags, 8-byte descriptor (`memcmp` of 12 bytes); v2: version, both modes, flags, the 4 reserved bytes (this is where `log2_data_unit_size` sits), the 16-byte identifier (24 bytes). The nonce is excluded. [t]
**Not validated at all**: modes (any value, any pair), flags (PAD bits, DIRECT_KEY, IV_INO_LBLK_*), reserved bytes of v2, `log2_data_unit_size`, descriptor/identifier, nonce, whether the volume has `stable_inodes` for IV_INO_LBLK policies, mode pairs, v1 with casefold. [t]

**12.4 Consistency within a directory** (pass 2; the policy id map built here lives until the end of pass 2, pass1.c:2125, pass2.c:297). `check_encrypted_dirent` (pass2.c:1004-1014), for every entry of a directory whose inode has a recorded policy (including `UNRECOGNIZED`, 1305, 1622) except `.` and `..` (`dot_state > 1`, 1624): [t]
- `ext2fs_dirent_name_len < 16` (`EXT4_CRYPTO_BLOCK_SIZE`) -> `PR_2_BAD_ENCRYPTED_NAME` (CLEAR): yes -> entry cleared (file becomes unconnected). No -> volume marked invalid (553-563). No upper-length, padding, or character test on names.
- policy id of the child differs from the directory's: child has no policy and `needs_encryption` (dirent file-type, else the pass 1 reg/dir maps, else the child's mode: regular, directory, symlink; 952-971) -> `PR_2_UNENCRYPTED_FILE`; child has another policy (a different version or any byte of the compared policy) -> `PR_2_INCONSISTENT_ENCRYPTION_POLICY` (both CLEAR: entry cleared). Two `UNRECOGNIZED` ids are equal (987); a v1 directory with an `UNRECOGNIZED` child is "inconsistent".
- Special files (CHR, BLK, FIFO, SOCK) in an encrypted directory never need encryption (961, 968-970); a special file that does carry `ENCRYPT_FL` and a context is just recorded with its own policy id: if it equals the directory's -> fine; if it differs -> `PR_2_INCONSISTENT_ENCRYPTION_POLICY` (the `file_encpolicy_id != NO_ENCRYPTION_POLICY` branch has no `needs_encryption` exemption, 990-996).
- The root inode (2) is treated like any directory: if it carries a context, every entry of `/` is checked (names under 16 bytes, unencrypted `lost+found`, ...).

**12.5 lost+found** (pass 3, `e2fsck_get_lost_and_found(fix=1)`, pass3.c:405-455): `lost+found` found in root with `ENCRYPT_FL` -> `PR_3_LPF_ENCRYPTED` (CLEAR): yes -> unlink from root and (after the restart) a new `lost+found` is created; the old directory is reconnected as an unconnected directory (contents kept). Pass 1 itself calls `e2fsck_get_lost_and_found(ctx, 0)` (1426), fix = 0: no prompt, only finds it. [t for the code at 427-437; the restart and reconnect are pass 3 internals not followed here]

**12.6** Pass 1 never reads file contents, names, `s_encrypt_*` fields, verity or the key. Ciphertext, all-zero encrypted blocks, zeroed ranges and holes of encrypted files are not examined (block ranges only). A symlink's encrypted target is checked for length only (7.4). htree hashes of encrypted directories are not checked in pass 1 (`handle_htree` 2772-2858 tests only root info: `ext4_hash_in_dirent` demands SIPHASH, 2818-2826); that and `rehash` are pass 2 / 3A and are not traced here. [t]

## 13. Size, block count, mapping limits, verity

**13.1 `check_blocks` flow** (3467-3726). For an inode that reaches it: `check_ext_attr` (10) -> inline-directory block bookkeeping, or block iteration (extents: `check_blocks_extents` 3333-3413; block map: `ext2fs_block_iterate3` + `process_block`) -> `PR_1_ZERO_LENGTH_DIR` (3589: directory with `num_blocks == 0` and no inline data; CLEAR, PREEN_OK: clear inode) -> size tests (13.2) -> i_blocks test (13.3) -> bigalloc rule. Extent tree structure checks (`scan_extent_node`, 2932-3331: bad start, out of order, end beyond bounds, zero length, ends beyond fs, directory too big, collisions, depth) are outside the inputs except the verity exemption (13.5). [t]
`pb.last_block` is the last mapped logical block (extents: includes uninitialized extents, `start_block = pb->last_block = last_lblk`, 3308-3310); `pb.last_init_lblock` is the last **initialized** one (3311-3313; block maps: equal to `last_block`, 3537).

**13.2 Size tests** (3621-3683; `size = EXT2_I_SIZE` = low | high << 32). Directory: [t]
| `bad_size` | Condition |
|---|---|
| 7 | inline-data directory: `ext2fs_inline_data_size` fails or differs from `i_size` |
| 5 | not inline and `size & (blocksize - 1) != 0` |
| 1 | `size / blocksize > last_block + 1` |
| 2 | `size / blocksize < last_block + 1` and the shortfall `> s_prealloc_dir_blocks` (the **only** tolerance; there is no separate one-block allowance for an interrupted growth) |
Non-directory:
| `bad_size` | Condition |
|---|---|
| 3 | `last_init_lblock >= 0`, `size < last_init_lblock * blocksize` (strict: a last initialized block starting exactly at `size` passes) and **not** `VERITY_FL` |
| 4 | not extent-mapped (no `extents` feature or no EXTENTS_FL) and `size > ext2_max_sizes[log_block_size]` = `(12 + b + b^2 + b^3) * blocksize`, `b = blocksize/4` (1258-1266) |
| 6 | extent-mapped and `size > 2^(32 + blockbits) - 1` |
For a regular file `size` is not otherwise bounded: the driver's own limits (i_blocks 32-bit without huge_file, the tree limits at small block sizes, `EFBIG`) are not tested. Symlinks are exempt (3667). [t]
Fix (`PR_1_BAD_I_SIZE`, FIX, PREEN_OK; pctx `group` = the `bad_size` number): `i_size = (last_block + 1) * blocksize` (inline directories: the inline size), written; if the new size is 0 and INLINE_DATA_FL: flag and `i_block` cleared (3672-3681). For bad_size 3 and 6 this **raises** or sets i_size around the mapped blocks; data in the file is not removed, a regular file's tail may change length. [t]
`i_size_high` of a **directory** without `largedir`: `mark_inode_bad` (1939-1941); pass 2 (`process_bad_inode`, pass2.c:2106-2114) clears it (`PR_2_DIR_SIZE_HIGH_ZERO`) **only if** `i_blocks < 2^(29 - blockbits)` (raw `i_blocks`, 512-byte units), otherwise not. For a regular file, `i_size_high` is ordinary size. [t]
Large files: `ctx->large_files++` for a **regular** file with `size >= 0x80000000` (3684-3686; ext2fs.h:822-825); at the end of pass 2 `PR_2_FEATURE_LARGE_FILES` (FIX, PREEN_OK) when the superblock lacks `large_file`: yes -> feature set, superblock written to all copies (`MASTER_SB_ONLY` cleared), and rev-0 volumes get `ext2fs_update_dynamic_rev` (pass2.c:304-315). The count is lowered when pass 2 later frees such an inode (pass2.c:1930-1935). No such feature test for non-regular types. Directory size >= 2 GiB/`largedir` goes to `large_dirs` (handle_htree 2853-2855; `PR_2_FEATURE_LARGE_DIRS`, pass1.c:2159). [t]

**13.3 i_blocks** (3611-3699). `pb.num_blocks` counts **clusters** (data + extent/indirect blocks + the xattr block as `EXT2FS_B2C(ea_block_quota.blocks)` + in-inode EA-inode quota) [t]. Then: `num_blocks *= blocksize/512` unless (`huge_file` feature **and** `HUGE_FILE_FL`) (3611-3613); then `num_blocks *= cluster ratio` (3614): so on bigalloc an inode with one block, one cluster of 16 blocks of 1 KiB reports 32 sectors. Compared with `ext2fs_inode_i_blocks` = `i_blocks | (huge_file ? l_i_blocks_hi << 32 : 0)` (lib/blknum.c:80-86). Skipped for `s_creator_os == HURD` (3687). Flagged when unequal, **or** when `huge_file` and `HUGE_FILE_FL` and `l_i_blocks_hi != 0` (3689-3691; unconditional on the counts). `PR_1_BAD_I_BLOCKS` (FIX, PREEN_OK) yes -> `i_blocks = num_blocks` (low 32) and `l_i_blocks_hi = num_blocks >> 32` (**written even without huge_file**). [t]
Without `huge_file`: `l_i_blocks_hi != 0` is not part of the comparison; pass 1 only marks the inode bad (1947-1950, creator != Hurd) and pass 2 clears the word (`PR_2_BLOCKS_HI_ZERO`, CLEAR, only when `s_creator_os == EXT2_OS_LINUX`, pass2.c:2076-2084). `HUGE_FILE_FL` set without the feature is read as an ordinary flag: not tested, `num_blocks` scaled by `blocksize/512`. [t]
Block-mapped file on a bigalloc volume with data blocks (ino root or >= first_ino): `PR_1_NO_BIGALLOC_BLOCKMAP_FILES` (3706-3715; not in inputs). [t]

**13.4 Largest files**: a file whose extents reach exactly `2^32 - 1` logical blocks is accepted by size test 6 (`size <= 2^(32+bits) - 1`) and by the extent tests; e2fsck has no `EFBIG` notion. A file whose only block is at the highest logical block with `i_size` at the limit passes test 3 when `i_size >= last_init_lblock * blocksize`. [t]

**13.5 Verity** (`EXT4_VERITY_FL`): the only two uses in e2fsck are (a) `scan_extent_node` 2993-2997: an extent whose end `last_lblk` exceeds the parent's `end_block` is **not** `PR_1_EXTENT_END_OUT_OF_BOUNDS` if it also lies beyond `eof_block` and is uninitialized **or** the inode has `VERITY_FL`; (b) size test 3 exempted (3654). Grep `VERITY|verity` over e2fsck/*.c, ext2_fs.h: only those, plus the `verity` ro_compat bit in the known-feature mask (ext2fs.h:749; lib/e2p/feature.c:83). No test of: the flag against the feature, against the file type (a directory with the flag is read normally), EXTENTS_FL/INLINE_DATA_FL, the descriptor, its size trailer, the Merkle tree, the 64 KiB placement, hash algorithm, salt, block size, levels, the signature. Tree and descriptor blocks are ordinary mapped blocks past `i_size` and counted in `i_blocks`; an inode **without** `VERITY_FL` having initialized blocks past `i_size` gets size test 3 (an interrupted enable-verity leftover is therefore repaired by **extending** `i_size` over the tree, unless the kernel orphan processing truncated it first, which is `release_orphan_inodes`, not traced). The inode that has the flag but no `EXTENTS_FL` is only repaired by the generic `PR_1_UNSET_EXTENT_FL` (6), and only when its `i_block` holds a valid extent header. [t; orphan step u]

## 14. Fields shared with the Hurd layout, owner, and other fixed fields

**14.1** uid/gid: pass 1 never tests them; the quota code reads `i_uid | l_i_uid_high << 16` and the gid equivalent (ext2_fs.h:540-541), using the Linux layout whatever `s_creator_os` is (bytes 120 and 122 for both layouts). [t]
**14.2** Hurd (`s_creator_os == 1`, switch at pass1.c:1930-1937): `frag = h_i_frag`, `fsize = h_i_fsize` are osd2 bytes 0 and 1 (the Linux `l_i_blocks_hi` word, inode bytes 116-117). Nonzero `frag`, `fsize`, **or** `i_faddr`, **or** a directory with `i_size_high` and no `largedir` -> `mark_inode_bad` (1939-1942). Pass 2 `process_bad_inode`: `i_faddr` -> `PR_2_FADDR_ZERO` (CLEAR, zeroed, pass2.c:2041-2047); on a Hurd-creator volume `PR_2_FRAG_ZERO`, `PR_2_FSIZE_ZERO` zero the two bytes (2049-2074) **whether or not `huge_file` is set** (the test is on creator OS only), so a nonzero `i_blocks_high` on a Hurd huge_file volume loses those bits (fix-discards-data) and `PR_1_BAD_I_BLOCKS` is not tested for Hurd (3687), so the short `i_blocks` is not reported afterwards. [t]
**14.3** `i_file_acl_high`: `creator != HURD && !64bit && file_acl_high != 0` -> bad (1943-1946); pass 2 repairs `PR_2_I_FILE_ACL_HI_ZERO` (CLEAR, PREEN_OK) only when `s_creator_os == EXT2_OS_LINUX` (2086-2095). With the `64bit` feature the word is part of the xattr block number (`ext2fs_file_acl_block`, blknum.c:549-553) whatever the creator OS: on a Hurd-creator 64bit volume the Hurd `h_i_mode_high` bytes (osd2 + 2) are read as block-number high bits. `i_projid` is not read by pass 1; quota accounting reads it only when `s_inode_size > 128` and, for the stored `i_extra_isize`, `128 + i_extra_isize >= 160` (lib/support/mkquota.c:255-274): a Hurd inode that keeps `i_extra_isize 0` accounts to project 0, and project quota is skipped on 128-byte inodes. [t; quota dictionaries exist only for enabled quota types, u for a volume without quota]
**14.4** Superblock-level Hurd rule: `PR_0_HURD_CLEAR_FILETYPE` (CLEAR) in `check_super_block` for `s_creator_os == HURD` with `filetype` set, **skipped when read-only** (`-n`) (super.c:1266-1275): yes -> feature cleared, super dirty, `MASTER_SB_ONLY` cleared (backups rewritten). Pass 0 is outside this unit's files; pointer only. The only other `HURD` test in `super.c` is not present (grep `HURD` in super.c: this is the only match), so Hurd with `huge_file`, `metadata_csum` or `casefold` is not refused by e2fsck. [t]
**14.5** `h_i_author` (osd2 bytes 8-11) overlaps `l_i_checksum_lo` and `l_i_reserved`; with `metadata_csum` the inode checksum covers them (csum.c:621-649), so a Hurd author code on a checksum volume fails verification (2.2); without the feature it is never read. [t]

## 15. Bad blocks inode (inode 1)

After 5: `ext2fs_block_iterate3(fs, 1, 0, ..., process_bad_block)` (1756-1757), pass1.c:3995-4152: [t]
| Condition on listed block `blk` | Outcome |
|---|---|
| 0 | skipped |
| `blk < s_first_data_block` or `>= blocks_count` (any pointer, indirect ones included) | `PR_1_BB_ILLEGAL_BLOCK_NUM` (CLEAR, latch `PR_LATCH_BBLOCK` asks `PR_1_INODE_BBLOCK_LATCH` "Bad block inode has illegal block(s)" first): yes -> pointer zeroed, the list entry is lost |
| indirect/dind/tind block (`blockcnt < 0`) on filesystem metadata | `PR_1_BB_FS_BLOCK` (CLEAR): yes -> pointer zeroed (bbcheck set) |
| indirect block already marked found | `PR_1_BBINODE_BAD_METABLOCK` (CLEAR): yes -> pointer zeroed (the whole subtree of listed blocks is dropped), `bbcheck` set |
| other indirect block | marked used |
| data entry (`blockcnt >= 0`) not yet found | marked found (`fs_badblocks_count++`); list order and repeats are **not** tested |
| data entry already marked found | looks for the owner: primary superblock / GDT -> `PR_1_BAD_PRIMARY_SUPERBLOCK`/`_GROUP_DESCRIPTOR` (clear pointer on yes), backup copies reported only, bitmaps -> `PR_1_BB_BAD_BLOCK`/`PR_1_IB_BAD_BLOCK` (relocate), inode table -> nothing; one of the inode's own indirect blocks -> `PR_1_BBINODE_BAD_METABLOCK`; else `PR_1_PROGERR_CLAIMED_BLOCK` (PROMPT_NONE, PREEN_OK, message only) |
After the walk, if `bbcheck` was set: `PR_1_BBINODE_BAD_METABLOCK_PROMPT` (PROMPT_CONTINUE, PREEN_NOMSG, not PREEN_OK): "no" (`-n`) -> pass 1 aborts (1764-1768); `-p` -> `preenhalt`. [t]
The list loader used by `ext2fs_open_inode_scan` (inode.c:158-171) and pass 1: `ext2fs_read_bb_inode` (lib/read_bb.c:65-100) ignores out-of-range blocks and inserts the rest into an ascending, duplicate-free list (`ext2fs_badblocks_list_add`, badblocks.c:108-152), so an unsorted or repeated list gives the same set as a sorted one for the scan and for inode-table handling (2.4); `process_bad_block` itself walks the raw list. [t]

## 16. Fields and forms pass 1 reads without a check (not checked)

Each: [t] by the greps named in 6, 8, 10, 12, 13 unless noted.
- Superblock fields: `s_encrypt_algos`, `s_encrypt_pw_salt`, `s_encryption_level`, `stable_inodes`, the `encrypt` feature, block-size-vs-page rules: no use in e2fsck/*.c.
- Inode: `i_generation` (only the csum seed and the Lustre EA-inode test, 366-367), `i_version`/`l_i_version` (EA-inode refcount word only, ext_attr.c:195-198), `i_version_hi`, `i_projid`, `i_crtime`/`_extra` except the epoch repair, `i_atime` etc. nanosecond bits, `i_dtime` beyond 4, uid/gid, mode permission/setuid/setgid/sticky bits, `l_i_reserved` (126-127), bytes between `i_projid` and `128 + i_extra_isize`, `i_osd1` (Hurd translator) -- no read.
- Flags: all in 6 not listed as tested.
- ACLs (`system.posix_acl_access`, `system.posix_acl_default`): pass 1 never decodes them (grep `posix_acl|POSIX_ACL` in e2fsck/*.c: no match); an ACL is an xattr like any other for 9, 10, 11; its header, tag set, version (1 or the userspace 2), entry sizes, mask, relation to `i_mode`, use on a non-directory (default ACL) are unchecked. `ext2fs_xattr_get` converts ACL values (ext_attr.c:1195-1199) only if a caller asks for those names, which pass 1 does not. [t]
- Names of xattr entries in the in-inode area and in the block, NUL bytes, duplicates across the two areas (the two scans are independent, no cross-compare), sort order, `e_name_index` values other than 0 (block only), gnu. (index 10) namespace.
- Contents: file data, directory contents (apart from `check_is_really_dir`), encrypted data, zero blocks, symlink targets (7.4 length only).
- `h_hash`, `h_reserved` of the xattr block.
- Device numbers (`i_block[0..3]`), FIFO/socket `i_block` up to word 3.

## 17. Switches

| Switch | Effect on the checks above |
|---|---|
| `-n` / `-p` / `-y` / interactive | 1: answers; `PREEN_NO` (immutable/append, special-file extents/inline flags) never fix under `-p` or `-n`; `-p` stops on every prompting code that lacks `PREEN_OK` (`PR_1_EA_*` block problems, `PR_1_ROOT_NO_DIR`, `PR_1_EXTENT_*`, `PR_1_MISSING_ENCRYPTION_XATTR`, `PR_1_CORRUPT_ENCRYPTION_XATTR`, `PR_1_EXTATTR_REFCOUNT`, `PR_1_EA_BLOCK_ONLY_CSUM_INVALID`, `PR_1_INODE_IS_GARBAGE`, `PR_1_SET_IMAGIC`, `PR_1_INVALID_BAD_INODE`, `PR_2_*` bad-inode codes, ...) |
| `E2F_OPT_READONLY` (`-n`) | `s_last_orphan` is not cleared (1372); `PR_0_HURD_CLEAR_FILETYPE` not raised (super.c:1267) |
| `-E ea_ver=1` | block entry name test inverted (2650-2653) |
| `E2FSCK_TIME` env (`ctx->now`) | the 2242 cut-off of 8e, `ctx->now` stored in `i_dtime` by 4 |
| `e2fsck.conf` `[problems]`, `[options] broken_system_clock` | problem flags (1); `broken_system_clock` does not affect pass 1 (unix.c:352-413 uses it for the check interval) |
| `-E fixes_only` | `E2F_OPT_FIXES_ONLY` skips extent tree statistics (2953), not repairs |
| `-D`, `-E bmap2extent` | extent rebuild/rehash scheduling only (3409-3412, 3550-3557, 3717-3721) |
| `CONFIG_DEVELOPER_FEATURES` | adds `PR_1_CLEAR_UNINIT_EXTENT` with `-E clear_uninit` (3039-3052): off in a default build |
| `s_creator_os` | Hurd branch (14); pass 2 repairs gated on `EXT2_OS_LINUX` (14.2-14.3) |
| volume features | `metadata_csum` (checksums 2.2, 10.4), gdt_csum / metadata_csum (itable_unused skip, 2.1), `64bit` (xattr block high word), `xattr`, `ea_inode`, `inline_data`, `extents`, `huge_file`, `largedir`, `bigalloc`, `imagic_inodes`, `quota`, `casefold` as named in each section |

## 18. Index: record ID -> section -> what the trace settles

"no-change": the form is valid for pass 1 (no code is raised). "not-detected": the form is invalid or odd but nothing is raised. Codes are as in 1.

EXT4-VAL-ACL-001, EXT4-VAL-ACL-002, EXT4-VAL-ACL-001, EXT4-VAL-ACL-002, EXT4-VAL-ACL-002, a removed case, EXT4-VAL-ACL-005, EXT4-VAL-ACL-006 -> 16 (ACL not decoded), 9: no-change; the entry sits in the in-inode area or block under 9 / 10.
EXT4-VAL-ACL-001 -> 10, 16: no-change (block checks only).
EXT4-VAL-XATTR-011 -> 11, 16: no-change if the EA inode passes 11.
EXT4-VAL-ACL-003 -> 16: no-change.
EXT4-VAL-ACL-004 -> 16: not-detected.
a removed case, a removed case, a removed case, a removed case, a removed case -> 12.1, 16: no-change (superblock fields never read).
EXT4-VAL-CRYPT-001 -> 12.2-12.5: fix-no-loss for the lost+found variant (`PR_3_LPF_ENCRYPTED`); an ordinary encrypted directory: no-change.
EXT4-VAL-CRYPT-002 -> 12.2: no-change if the block is readable (context read before the block is validated).
EXT4-VAL-CRYPT-003, EXT4-VAL-CRYPT-003, EXT4-VAL-CRYPT-020, EXT4-VAL-CRYPT-022 -> 12.6: no-change (contents not read).
EXT4-VAL-CRYPT-004 -> 12.4: names under 16 bytes -> `PR_2_BAD_ENCRYPTED_NAME`; dot and dotdot exempt; otherwise no-change.
EXT4-VAL-CRYPT-005 -> 12.6: not covered (htree hash of encrypted directories is pass 2 / 3A; pass 1 `handle_htree` does not read names).
EXT4-VAL-CRYPT-006, EXT4-CRYPT-028 -> 12.4: no-change.
EXT4-VAL-CRYPT-007, EXT4-VAL-CRYPT-008, EXT4-VAL-CRYPT-009, EXT4-VAL-CRYPT-012, EXT4-VAL-CRYPT-013, EXT4-VAL-CRYPT-014, EXT4-VAL-CRYPT-023, EXT4-VAL-CRYPT-015, EXT4-VAL-CRYPT-021 -> 12.3: no-change (version 1 / 2 and the right length are recorded; modes, flags, reserved bytes, `log2_data_unit_size` unvalidated; v2 policies differing only there are different policies for 12.4).
EXT4-VAL-CRYPT-010, EXT4-VAL-CRYPT-004, EXT4-VAL-CRYPT-011 -> 12.4: no-change (only the under-16 test).
EXT4-VAL-CRYPT-016, EXT4-VAL-CRYPT-017, EXT4-VAL-CRYPT-018, EXT4-VAL-CRYPT-016, EXT4-CRYPT-038 -> 7.4: no-change when `le16 + 2 == i_size` and `i_size < 60` (fast) or `< blocksize` (slow: size 62 needs one block holding le16 60); otherwise `PR_2_INVALID_SYMLINK`.
EXT4-VAL-CRYPT-001, EXT4-VAL-CRYPT-004 -> 12.3: no-change (empty directory still needs 1 block: `PR_1_ZERO_LENGTH_DIR` otherwise).
EXT4-VAL-CRYPT-003 -> 12.3, 12.4: no-change (equal policies; nonce excluded).
a removed case -> 12.1: no-change (no flags).
EXT4-INV-CRYPT-014 -> 12.2, 12.3: fix-no-loss (`PR_1_MISSING_ENCRYPTION_XATTR`, flag cleared; the file stays ciphertext).
a removed case -> not covered: no block-size/page check in pass 1.
EXT4-VAL-CRYPT-001 -> 12.5: fix-no-loss (`PR_3_LPF_ENCRYPTED`, pass 3).
EXT4-VAL-CRYPT-019 -> 12.1, 12.2: the feature is not tested; recorded as encrypted when the xattr reads; no-change. (If neither `ext_attr` nor `inline_data` is set the context cannot be read: `PR_1_MISSING_ENCRYPTION_XATTR`.)
EXT4-INV-CRYPT-005 -> 12.1: no-change (flag clear: row 15 not taken).
a removed case -> 12.2, 6: not detected as a combination; INLINE_DATA_FL needs `system.data` (6) and the context must read; unobserved otherwise (no code tests the pair).
EXT4-VAL-INODE-001, EXT4-VAL-INODE-001 -> 13.2: block-mapped: `size > (12+b+b^2+b^3)*blocksize` -> `PR_1_BAD_I_SIZE` (bad_size 4); the driver's lower limits are not tested; at or below the limit no-change.
EXT4-VAL-INODE-002, EXT4-VAL-INODE-003 -> 13.2, 13.4: extent-mapped: `size > 2^(32+bits)-1` -> bad_size 6; otherwise no-change.
EXT4-VAL-INODE-004, EXT4-VAL-INODE-004, EXT4-VAL-INODE-005, EXT4-VAL-INODE-006, EXT4-VAL-INODE-007, EXT4-VAL-INODE-002 -> 13.2, 13.3: no-change; size >= 2^31 on a regular file counts toward `PR_2_FEATURE_LARGE_FILES` (006: feature set in the form: no report).
EXT4-VAL-INODE-008 -> 13.2: fix-no-loss (`PR_2_FEATURE_LARGE_FILES`: feature set, pass2.c:304-310).
EXT4-BIGALLOC-001 -> 13.3: no-change (blocks times blocksize/512 times cluster ratio).
EXT4-VAL-INODE-009, a removed case, EXT4-VAL-SUPER-007, a removed case, a removed case -> 14.1, 14.5, 16: no-change (osd1 / author not read; with metadata_csum `h_i_author` is under the inode checksum, 2.2).
EXT4-VAL-INODE-010 -> 14.3: no-change without the `64bit` feature; with `64bit` on a Hurd-creator volume the word is read as `i_file_acl_high` and a nonzero value makes block 1 an out-of-range block (`PR_2_FILE_ACL_BAD`, discards the xattr block reference).
EXT4-VAL-INODE-011 -> 10, 16: no-change (index 10 not tested in blocks; nonzero index passes 8b).
EXT4-VAL-DIR-011 -> 14.4: pass 0, fix-no-loss (not `-n`); outside pass 1.
EXT4-HURD-011 -> 14.4: e2fsck has no refusal for these features on Hurd volumes; unobserved for other effects.
EXT4-VAL-INODE-012 -> 14.3: pass 1 does not read `i_projid`; quota accounting uses the stored `i_extra_isize`; no-change.
EXT4-VAL-INODE-012 -> 8: e2fsck honours the stored `i_extra_isize` 0 (xattr area at 128); no code complains; no-change.
EXT4-VAL-INODE-009 -> 14.2: fix-discards-data (pass 1 marks bad; pass 2 `PR_2_FRAG_ZERO` / `PR_2_FSIZE_ZERO`; the short i_blocks is not reported, 3687).
EXT4-VAL-INODE-013, EXT4-INODE-002, EXT4-VAL-INODE-014, EXT4-VAL-INODE-014, EXT4-VAL-INODE-015, EXT4-VAL-INODE-014, EXT4-VAL-INODE-014, EXT4-VAL-INODE-014, EXT4-VAL-INODE-014, EXT4-VAL-INODE-014, EXT4-VAL-INODE-014 -> 8, 9: no-change for in-range multiples of 4 (0 or 4 up to the record size); 855/856: the xattr area is scanned at `128 + i_extra_isize` (if magic there) or skipped when fewer than 8 bytes remain; the time fields are tested whatever the covering.
EXT4-VAL-INODE-015 -> 2.3, 8: no-change; the garbage test is off when the inode size equals the block size.
EXT4-VAL-GROUP-002, EXT4-VAL-INODE-016 -> not covered: inode counts are superblock geometry (pass 0); pass 1 only loops to `s_inodes_count`.
a removed case, EXT4-VAL-INODE-017, EXT4-VAL-INODE-018 -> 13.3: no-change when counted equal; `HUGE_FILE_FL` with `l_i_blocks_hi != 0` and the feature -> `PR_1_BAD_I_BLOCKS` regardless of counts.
EXT4-INODE-012, a removed case, EXT4-VAL-INODE-019, a removed case, a removed case, EXT4-VAL-INODE-020, EXT4-VAL-INODE-021, EXT4-INODE-035 -> 16: no-change / not-detected (857: not-detected), values not read.
EXT4-INODE-018 -> 6, 7.2: no-change on a regular file or directory; on special files and symlinks `PR_1_SET_IMMUTABLE`.
EXT4-INODE-018, EXT4-INODE-020, EXT4-INODE-018, EXT4-INODE-018, EXT4-INODE-018, EXT4-INODE-018, EXT4-INODE-020 -> 6: no-change (flags not read; EOFBLOCKS, TOPDIR, PROJINHERIT, JOURNAL_DATA etc. by grep).
EXT4-INODE-020 -> 6: no-change (feature set: map only).
EXT4-VAL-INODE-022 -> 7.1: no-change for the seven types; any other type nibble -> `mark_inode_bad` -> `PR_2_BAD_MODE`.
a removed case -> 2.2: no-change.
a removed case -> 2.1, 2.2, 4: no-change; on a group-checksum volume the slot is outside the scan when it lies in the last `bg_itable_unused` of its group; elsewhere an all-zero slot has links 0, mode 0: `continue` with no report; an all-zero 128-byte base passes the checksum.
a removed case, a removed case, a removed case -> 4: no-change (links 0: skipped; mode nonzero and dtime 0 would be `PR_1_ZERO_DTIME`; dtime below `s_inodes_count` is `PR_1_LOW_DTIME` unless disabled).
EXT4-SPECIAL-002, EXT4-SPECIAL-002, EXT4-SPECIAL-002 -> 15, 2.4: 4000 no-change for order, `PR_1_PROGERR_CLAIMED_BLOCK` message for a repeated data block; 7100 fix-discards-data (`PR_1_BBINODE_BAD_METABLOCK`, then `_PROMPT`); 7101 fix-discards-data (pass 1 skips the inodes of the listed table block; pass 2 `PR_2_BB_INODE`).
EXT4-VAL-INODE-013 -> 8, 16: no-change (no test relates `inline_data` to the inode size).
a removed case -> 4: fix-no-loss (`PR_1_ZERO_DTIME`).
EXT4-VAL-INODE-014 -> 16: no-change (128-byte inode: step 8a returns; no `i_projid` reader).
EXT4-INODE-033 -> 13.3, 14.2: fix-no-loss (`PR_2_BLOCKS_HI_ZERO`, creator Linux only); `HUGE_FILE_FL` itself not tested.
EXT4-VAL-INODE-023, EXT4-VAL-INODE-023, EXT4-VAL-INODE-024, EXT4-VAL-INODE-025, a removed case, EXT4-VAL-INODE-028 -> 14.1, 16: no-change (008: a freed inode is skipped, 4).
EXT4-VAL-SPECIAL-001, EXT4-VAL-SPECIAL-002, EXT4-VAL-INODE-022, EXT4-VAL-SPECIAL-003, EXT4-VAL-SPECIAL-001 -> 7.2: no-change (`i_block[0..3]` untested; words 4-14 only with immutable/append).
EXT4-VAL-TIME-001, EXT4-VAL-TIME-002, EXT4-VAL-TIME-004, EXT4-VAL-TIME-003, EXT4-VAL-TIME-006, EXT4-VAL-TIME-004, a removed case, EXT4-VAL-TIME-005, EXT4-VAL-INODE-014, EXT4-VAL-TIME-006, EXT4-VAL-TIME-001, EXT4-VAL-TIME-001, EXT4-VAL-TIME-001, a removed case, EXT4-VAL-TIME-007, EXT4-VAL-TIME-007 -> 8: no-change (not examined: only epoch 3 with bit 31 set is).
EXT4-VAL-TIME-006, EXT4-VAL-TIME-007, EXT4-VAL-TIME-007 -> 8e: fix-discards-data when `ctx->now < 2242` (epoch bits cleared; 600: extra 0xFFFFFFFF becomes 0xFFFFFFFC); else no-change. `-n`/`-p`: answered no / yes, never invalidates the volume.
a removed case, EXT4-VAL-SUPER-004 -> 4: no-change when `i_dtime >= s_inodes_count`; `PR_1_LOW_DTIME` below it (unless disabled by the superblock times).
EXT4-VAL-VERITY-001 -> 13.5: no-change.
EXT4-VAL-VERITY-001, EXT4-VAL-VERITY-002, EXT4-VAL-VERITY-003, EXT4-VAL-VERITY-004, EXT4-VAL-VERITY-015, EXT4-VAL-VERITY-016, EXT4-VAL-VERITY-001, EXT4-VAL-VERITY-005, EXT4-VAL-VERITY-005, EXT4-VAL-VERITY-006, EXT4-VAL-VERITY-007, EXT4-VAL-VERITY-008, EXT4-VAL-VERITY-009, EXT4-VAL-VERITY-013, EXT4-VAL-VERITY-010, EXT4-VAL-VERITY-011, EXT4-VAL-VERITY-012, EXT4-VAL-VERITY-013, EXT4-VAL-VERITY-014, EXT4-VAL-VERITY-014, EXT4-VAL-VERITY-012, EXT4-VAL-VERITY-015, EXT4-VAL-VERITY-012 -> 13.5: no-change (extent end past `eof_block` and size test 3 exempted by the flag; tree contents never read; 4241 unwritten extent within `i_size`).
EXT4-VAL-SUPER-005 -> 13.5: fix-no-loss if pass 1 reaches the inode before the orphan cleanup (size test 3 extends `i_size`); unobserved for the order with `release_orphan_inodes`.
a removed case -> 13.5: not-detected.
EXT4-VERITY-027 -> 13.5: no-change (silent: flag/type not tested).
EXT4-VAL-XATTR-001, EXT4-VAL-XATTR-004, EXT4-VAL-XATTR-005, EXT4-VAL-XATTR-017 -> 9: no-change.
EXT4-VAL-XATTR-002, EXT4-VAL-XATTR-003, EXT4-VAL-XATTR-003, EXT4-VAL-XATTR-003, EXT4-VAL-XATTR-006, EXT4-VAL-XATTR-007, a removed case, EXT4-XATTR-014, EXT4-VAL-XATTR-015, EXT4-VAL-XATTR-016, EXT4-VAL-XATTR-017, EXT4-VAL-XATTR-020, EXT4-VAL-XATTR-003, a removed case, EXT4-XATTR-056, EXT4-VAL-XATTR-019, EXT4-XATTR-014, EXT4-VAL-CSUM-001 -> 10: no-change (order, h_hash, h_reserved, stale or absent h_checksum without metadata_csum not tested; 1004 passes 8c at `offs + size == blocksize`; 970 needs `64bit`).
EXT4-VAL-XATTR-008 -> 9: no-change if a 4-byte terminator remains after the value, else `PR_1_INODE_EA_ALLOC_COLLISION`.
EXT4-VAL-XATTR-009, EXT4-XATTR-047, EXT4-XATTR-047 -> 10: no-change when `h_refcount - 1` equals the further referrers (no upper bound, 1024 included).
EXT4-XATTR-015, EXT4-VAL-XATTR-010, EXT4-VAL-XATTR-010 -> 9, 10: no-change (signed or unsigned hash accepted per entry).
EXT4-VAL-XATTR-011, EXT4-VAL-XATTR-027, EXT4-VAL-XATTR-011, EXT4-VAL-XATTR-011, EXT4-VAL-XATTR-012, EXT4-VAL-XATTR-013, EXT4-VAL-XATTR-014, EXT4-VAL-XATTR-021, EXT4-VAL-XATTR-011 -> 11: no-change when the checks of 11 hold (027: Lustre branch; 950: one reference per shared block; 3850/025: no size cap below 2^24 beyond equality with the EA inode size).
EXT4-VAL-XATTR-023 -> 9: no-change (magic zero: area skipped).
EXT4-VAL-SYMLINK-013 -> 13.3, 10: no-change (xattr block counted as one cluster).
EXT4-VAL-XATTR-025, EXT4-VAL-XATTR-025 -> 8, 9: no-change (1027 scans an 8-byte area; 6057 returns before scanning).
EXT4-VAL-SUPER-004 -> not covered by pass 1: super.c `release_orphan_inodes` (pass 0) is not read; in pass 1 an EA inode with links 0 is skipped before EA tracking (11).
EXT4-ALLOC-001 -> 10: not covered (pass 5; pass 1 never sees an unreferenced block).
a removed case -> 10 steps 4-5: fix-discards-data (`PR_1_BAD_EA_BLOCK`, `i_file_acl` cleared; header error beats checksum).
EXT4-ORPHAN-014 -> not covered (kernel orphan-file path); pass 1 side as 1079.
EXT4-VAL-XATTR-022 -> 9, 10: no-change (in-inode any index; block any nonzero index); index 0 in a block is `PR_1_EA_BAD_NAME` (= EXT4-CHK-XATTR-045).
EXT4-VAL-XATTR-023 -> 8d, 9: no-change (area skipped).
EXT4-VAL-XATTR-024 -> 11: no-change (value crc not recomputed; the hash compared uses the EA inode's raw `i_atime`).
EXT4-VAL-ACL-001 -> 9, 10: no-change in-inode; in a block the entry hash must match the hash of the empty name and value.
EXT4-DMG-XATTR-026 -> 9, 10, 16: no-change (no cross-area comparison; the two scans are independent).
EXT4-XATTR-053 -> 9, 10, 11: no-change in pass 1; libext2fs readers (`ext2fs_xattrs_read`, `EXT2_ET_EA_BAD_VALUE_OFFSET`) are called from pass 1 only for inline-data inodes (6, `get_inline_data_ea_size`) and encrypted inodes (12.2), where the error becomes `PR_1_INLINE_DATA_NO_ATTR` / `PR_1_MISSING_ENCRYPTION_XATTR`.
EXT4-VAL-XATTR-009 -> 10: fix-no-loss (`PR_1_EXTATTR_REFCOUNT`).
a removed case -> 9, 10: no-change.
EXT4-VAL-XATTR-019 -> 10: no-change on a `64bit` volume (high word used); without `64bit` the block number is the low word only.
EXT4-VAL-XATTR-018 -> 11: unobserved (depends on the stored `e_hash`; the hash compared is the name hash folded with the stored `i_atime`).
EXT4-GRD-CRYPT-026 -> 12.3: fix-discards-data (`PR_1_CORRUPT_ENCRYPTION_XATTR`, inode cleared).
EXT4-CHK-CRYPT-027 -> 12.3: not-detected (version >= 3: UNRECOGNIZED).
EXT4-CHK-CRYPT-027, EXT4-CHK-CRYPT-027, EXT4-INV-CRYPT-005, EXT4-CHK-CRYPT-027, EXT4-CHK-CRYPT-027 -> 12.3: not-detected.
EXT4-INV-CRYPT-008 -> 12.4: fix-no-loss (the directory entry is cleared; the child becomes unconnected). `PR_2_UNENCRYPTED_FILE` / `PR_2_INCONSISTENT_ENCRYPTION_POLICY`.
EXT4-GRD-CRYPT-028 -> 12.4: fix-no-loss (`PR_2_BAD_ENCRYPTED_NAME`; with "no" the volume is marked invalid).
EXT4-GRD-CRYPT-029, EXT4-GRD-CRYPT-030 -> 7.4: fix-discards-data for a length mismatch (`le16 + 2 != i_size`, or not below the buffer: `PR_2_INVALID_SYMLINK`); not-detected for a zero length prefix with `i_size 2` and for a decoded name starting with NUL.
EXT4-CHK-SUPER-022 -> 12.1: not-detected.
EXT4-INV-CRYPT-012 -> 12.3: not-detected.
EXT4-INV-CRYPT-013 -> 12.4: fix-no-loss (`PR_2_BAD_ENCRYPTED_NAME`, `PR_2_UNENCRYPTED_FILE`), only when the root carries a context.
EXT4-GRD-INODE-029 -> 8b: fix-no-loss (`PR_1_EXTRA_ISIZE`); "no" -> returns without the xattr scan.
EXT4-INV-INODES-002 -> not covered (superblock, pass 0).
EXT4-INV-INODES-003 -> 5: `PR_1_ROOT_NO_DIR` fix-discards-data; `PR_3_NO_ROOT_INODE` fix-no-loss, `PR_3_NO_ROOT_INODE_ABORT` / `PR_3_ROOT_NOT_DIR_ABORT` abort on "no"; `PR_1_BAD_I_SIZE` fix-no-loss; a root with zero blocks gets `PR_1_ZERO_LENGTH_DIR` (clears it).
EXT4-INV-INODES-004 -> 5: root links 0 -> `PR_3_NO_ROOT_INODE`; journal and quota inodes: **no links test in pass 1** (quota: mode and blocks only; journal: mode and blocks); the `EXT2_ET_NO_JOURNAL` path is journal.c, not traced.
EXT4-INV-INODES-005 -> 5: fix-discards-data (`PR_1_RESERVED_BAD_MODE`: `i_mode` set 0).
EXT4-INV-INODES-006 -> 5, 15: fix-discards-data (`PR_1_INVALID_BAD_INODE`).
EXT4-INV-INODES-007, EXT4-INV-INODES-008 -> 15, 2.4: fix-discards-data.
EXT4-INV-INODES-009 -> 4: fix-no-loss (`PR_1_SET_DTIME`, `PR_1_ROOT_DTIME`; `PR_1_LOW_DTIME` runs first below `s_inodes_count`).
EXT4-INV-INODES-010 -> 6: fix-no-loss (`PR_1_SET_IMAGIC`).
EXT4-INV-INODES-011 -> 6: fix-no-loss (`PR_1_UNSET_EXTENT_FL`, regular file or directory, valid header only).
EXT4-VAL-INODE-030 -> 6, 7.2: fix-discards-data (device with EXTENTS_FL -> `PR_2_BAD_*`; INLINE_DATA_FL -> `PR_1_INLINE_DATA_NO_ATTR` zeroes `i_block` / or `PR_1_INLINE_DATA_SET` clears the inode).
EXT4-INV-INODES-013 -> 6: fix-no-loss (`PR_1_SET_IMMUTABLE`) with `-y`/interactive only: under `-p` the default answer is no and with `-n` nothing is invalidated.
EXT4-INV-INODES-014 -> 7.2: fix-no-loss (`PR_1_SET_NONZSIZE`).
EXT4-CHK-INODE-031 -> 7.1, 7.3: fix-discards-data (`PR_2_BAD_MODE`, file removed).
EXT4-INV-INODES-016 -> 7.2: fix-discards-data (`PR_2_BAD_CHAR_DEV`, ...): INDEX_FL or EXTENTS_FL, or immutable/append with a nonzero word 4-14.
EXT4-GRD-INODE-032 -> 13.2: fix-no-loss (`PR_1_BAD_I_SIZE`, bad_size 3, 4, 6; negative sizes are just large `i_size_high`).
EXT4-GRD-INODE-033 -> 13.2: fix-no-loss (`PR_1_BAD_I_SIZE`, bad_size 1, 2, 5, 7); the shortfall tolerance is `s_prealloc_dir_blocks` only.
EXT4-INV-INODES-019 -> 13.3: fix-no-loss (`PR_1_BAD_I_BLOCKS`).
EXT4-GRD-INODE-033 -> 13.2: fix-no-loss (`PR_2_DIR_SIZE_HIGH_ZERO`) only when `i_blocks < 2^(29 - blockbits)`; larger directories are left.
EXT4-GRD-XATTR-041 -> 14.3: fix-no-loss (`PR_2_I_FILE_ACL_HI_ZERO`), creator Linux only.
EXT4-INV-INODES-022 -> 14.2: fix-no-loss (`PR_2_FADDR_ZERO`).
EXT4-DMG-INODE-034 -> 2.3: fix-discards-data (`PR_1_INODE_IS_GARBAGE`, only for links > 0; the inode is cleared).
EXT4-INV-INODES-024 -> 4: fix-no-loss (`PR_1_LOW_DTIME`; only when the superblock times do not disable it).
EXT4-INV-OWNER-001 -> 14.2: fix-no-loss (`PR_2_FRAG_ZERO`, `PR_2_FSIZE_ZERO`); the test is on creator OS, not on `huge_file`.
EXT4-INV-VERITY-001 -> 13.5, 6: fix-no-loss only when `i_block` holds a valid extent header (generic `PR_1_UNSET_EXTENT_FL`); otherwise not-detected.
EXT4-GRD-VERITY-018, EXT4-CHK-VERITY-019, EXT4-CHK-VERITY-019, EXT4-GRD-VERITY-018, EXT4-CHK-VERITY-020, EXT4-INV-VERITY-007, EXT4-GRD-VERITY-021 -> 13.5: not-detected.
EXT4-INV-XATTR-001 -> 10 steps 4-5: fix-discards-data (`PR_1_BAD_EA_BLOCK`); with "no" and a later deallocation of the inode: abort `PR_2_ADJ_EA_REFCOUNT` (pass 2) or report-only `PR_1B_ADJ_EA_REFCOUNT` (pass 1B).
EXT4-GRD-XATTR-029 -> 10 step 6: fix-discards-data (`PR_1_EA_MULTI_BLOCK`); same later abort/report as above.
EXT4-CHK-XATTR-030 -> 10 step 10: fix-no-loss (`PR_1_EA_BLOCK_ONLY_CSUM_INVALID`, only if nothing else was fixed); same later abort/report if the inode is deallocated first.
EXT4-GRD-XATTR-031 -> 9, 10: fix-discards-data: in-inode name overrun beyond a consumed `remain` -> `PR_1_ATTR_NAME_LEN`, otherwise `PR_1_INODE_EA_ALLOC_COLLISION`; block -> `PR_1_EA_ALLOC_COLLISION` (no name-length code in blocks); missing terminator -> collision.
EXT4-GRD-XATTR-032, EXT4-GRD-XATTR-033 -> 9, 10: fix-discards-data: block `PR_1_EA_BAD_VALUE` (`> 1<<24` or `offs + size > blocksize`); in-inode `PR_1_ATTR_VALUE_SIZE` (`> remain`) or `PR_1_INODE_EA_ALLOC_COLLISION` (offset out of area); value overlapping the table -> collision.
EXT4-VAL-XATTR-034 -> 9, 10: fix-discards-data (collision codes).
EXT4-INV-XATTR-007 -> 9, 10, 11: fix-no-loss (`PR_1_EA_INODE_FEATURE`: feature set) and the entry is then checked as an EA-inode entry (may still fail 11).
EXT4-GRD-XATTR-035 -> 11: fix-discards-data (`PR_1_ATTR_VALUE_EA_INODE`; root and reserved inodes excluded by `< first_ino`).
EXT4-GRD-XATTR-036 -> 11: not-detected as such (an owner naming itself passes 1 and 3 if sizes agree).
EXT4-GRD-XATTR-037 -> 11: fix-discards-data (`PR_1_ATTR_VALUE_SIZE`).
EXT4-INV-XATTR-011 -> 11: fix-no-loss (`PR_1_ATTR_SET_EA_INODE_FL`: flag set); "no" -> `PR_1_ATTR_NO_EA_INODE_FL` fix-discards-data.
EXT4-INV-XATTR-012 -> 6: fix-no-loss (`PR_1_EA_INODE_NONREG`: flag cleared).
EXT4-INV-XATTR-013 -> 11: fix-no-loss (`PR_4_EA_INODE_SPURIOUS_FLAG`) only when no directory entry links the inode.
EXT4-INV-XATTR-014 -> 11: fix-no-loss (`PR_4_EA_INODE_REF_COUNT`, `PR_4_BAD_REF_COUNT` sets links 1; Lustre-style `i_ctime == i_atime` exempt from the first).
EXT4-INV-XATTR-015 -> 11: fix-no-loss (`PR_4_EA_INODE_REF_COUNT`).
EXT4-CHK-XATTR-038 -> 11: fix-discards-data (`PR_1_ATTR_HASH`; unsigned or signed name hash accepted).
EXT4-CHK-XATTR-039 -> 11: not-detected.
EXT4-CHK-XATTR-040 -> 9, 10: fix-discards-data (`PR_1_ATTR_HASH`) for a block entry with a wrong or zero hash; an in-inode entry with 0 is accepted.
EXT4-INV-XATTR-019 -> 10 (refcount): fix-no-loss (`PR_1_EXTATTR_REFCOUNT`).
EXT4-GRD-XATTR-041 -> 10 step 2: fix-discards-data (`PR_2_FILE_ACL_BAD`).
EXT4-DMG-XATTR-042 -> 10 step 2: fix-discards-data (`PR_2_FILE_ACL_ZERO`).
EXT4-CHK-XATTR-043 -> 16: not-detected.
EXT4-INV-XATTR-023 -> 9, 10: not-detected.
EXT4-GRD-XATTR-044 -> 11: not-detected (EA-inode size is compared with the EA inode, not with 1<<24).
EXT4-INV-XATTR-025 -> 11, 16: not-detected.
EXT4-INV-XATTR-026 -> 6: fix-discards-data (`PR_1_INLINE_DATA_NO_ATTR`: `i_block` zeroed, size 0) on an inline_data volume; without the feature `PR_1_INLINE_DATA_SET` clears the inode.
EXT4-CHK-XATTR-045 -> 10 step 8b: fix-discards-data (`PR_1_EA_BAD_NAME`, `ext_attr_ver` 2); in-inode entries are not tested.
