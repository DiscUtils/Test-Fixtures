# Reader trace: e2fsck, superblock, geometry, groups, MMP, state (e2fsprogs v1.47.4)

Reader: `e2fsck` of e2fsprogs v1.47.4 (the `e2fsprogs` source, path `$HOME/.cache/corpus-src/e2fsprogs/v1.47.4`).
Pointers are `path:line symbol` inside that tree; `lib/` means `lib/ext2fs/`. Tags: `traced` (followed in code I read), `documented`
(a comment or the record's own text, not followed), `unobserved` (code does not settle it, with what). `traced (search)` is an
absence shown only by a Grep over the named files, not by reading a path. Older tags were not read: every "since vX" in the
inputs is `unobserved`. Rules file: `catalog/ext4/rules.md` version 4 read; it answered no open question here. Vocabulary of
conventions section 3 used for outcomes: `abort`, `fix-no-loss`, `fix-discards-data`, `report-only`, `no-change`, `not-detected`.

## 0. Run model (applies to every section)

| Item | Behaviour | Pointer |
|---|---|---|
| `-n` | sets `E2F_OPT_NO` then `E2F_OPT_READONLY`; fs opened without `EXT2_FLAG_RW`/`EXCLUSIVE` (so no MMP start, no flush, no journal replay); every `fix_problem` has `def_yn` 0, `ask` returns 0; a `PROMPT_NONE` problem returns 0 (the `if (fix_problem())` action is skipped) | unix.c:905-909,1024-1025,1514-1522; problem.c:2560-2563,2626-2630; util.c:287-290 |
| `-p`/`-a` | `E2F_OPT_PREEN`; a problem with prompt != `PROMPT_NONE` and without `PR_PREEN_OK` calls `preenhalt`: message "UNEXPECTED INCONSISTENCY; RUN fsck MANUALLY", `s_state \|= ERROR_FS`, close (flush), `exit(4)` (`FSCK_UNCORRECTED`). `PR_PREEN_OK` problems answer yes. Backup-superblock search is skipped | problem.c:2620-2621,2635-2637; util.c:352-368; unix.c:896-904,1533 |
| `-y` | `ask` returns 1 | util.c:291-294 |
| default | interactive `ask_yn` (default yes); without a tty and without -n/-p/-y: `fatal_error("need terminal for interactive repairs")` | unix.c:1491-1497; util.c:299 |
| `-f` | `E2F_OPT_FORCE`: skips `check_if_skip` | unix.c:368 |
| `fix_problem` return | answer, or for `PR_AFTER_CODE` the answer of `second_code` (so `PR_0_MISC_CORRUPT_SUPER`, `PR_0_FIRST_DATA_BLOCK`, `PR_0_INODE_COUNT_BIG`, `PR_0_BLOCKS_PER_GROUP` print then fall into `PR_0_SB_CORRUPT`, `PROMPT_NONE`) | problem.c:2666-2667,132-140,157-164,182-184,518-521 |
| unmark valid | answer 0 and not `PR_NO_OK` (prompting problems only) -> `ext2fs_unmark_valid` -> end state invalid, exit 4 | problem.c:2648-2649; unix.c:2145-2152 |
| "fixed" flag | `E2F_FLAG_PROBLEMS_FIXED` only when answer yes and prompt != `PROMPT_NONE`; it makes `check_if_skip` return at once (full check) | problem.c:2669-2673; unix.c:355-356 |
| abort | `E2F_FLAG_ABORT` set by the caller, `main` sees `E2F_FLAG_SIGNAL_MASK` after `check_super_block` and calls `fatal_error(ctx,0)`: stop MMP, flush io, exit `8` (+1 if the fs changed, +4 and -1 if the fs is no longer valid) | unix.c:1885-1887; util.c:49-85; e2fsck.h:83-90,193-197 |
| config | `CONFIG_MMP` is defined by default (`--disable-mmp` removes it, and then `EXT4_FEATURE_INCOMPAT_MMP` leaves the supported set and `ext2fs_mmp_*` return `EXT2_ET_OP_NOT_SUPPORTED`). `CONFIG_DEVELOPER_FEATURES` (`-E clear_all_uninit_bits`), `CONFIG_TESTIO_DEBUG`, `CONFIG_JBD_DEBUG` are off unless configured; none affects a check below | configure.ac:827-843; ext2fs.h:716-720; mmp.c:46,122; unix.c:769-773,1502-1507 |
| e2fsck.conf | profile keys that change results: `options.broken_system_clock`, `accept_time_fudge` (default 1, fudge 86400), `clear_test_fs_flag` (default 1), `defer_check_on_battery`, `old_bitmaps`, per-problem `preen_ok`/`no_ok`/`no_default`/`force_no` overrides (`reconfigure_bool`). Default assumed: file absent | super.c:1249-1251,1323-1330; unix.c:358-366,1510-1513; problem.c:2530-2557 |

Order of events in `main` (unix.c:1400-2178): `PRS` (options) -> `check_mount` -> open (§1, with retries §2) -> device size -> rev test
-> device_name -> **MMP check and reopen** (§8) -> `e2fsck_check_ext3_journal` (§11) -> **journal replay if needs_recovery** (RW only) ->
**feature gate** (§3) -> casefold encoding gate -> `ext2fs_mark_valid` -> `check_super_block` (§4,5,10) -> `check_if_skip` (§9) ->
`check_resize_inode` (§7) -> bad blocks inode read -> `e2fsck_run` (passes 1-5) -> journal/orphan-file/quota end tasks -> final state write (§9).

## 1. Open: libext2fs `ext2fs_open2` and the `main` retry (moment: before any e2fsck check)

Flags used: `EXT2_FLAG_SKIP_MMP | THREADS` first, plus `NOFREE_ON_ERROR`, `64BITS` (unless `old_bitmaps`), and `RW|EXCLUSIVE` unless -n
(unix.c:1500-1522). No `EXT2_FLAG_FORCE`, no `SOFTSUPP_FEATURES`, no `JOURNAL_DEV_OK`, no `IGNORE_CSUM_ERRORS` in the first open.
`IGNORE_SB_ERRORS` is added only by the second chance (§2).

Checks in the order the code runs them (openfs.c, first failure wins). "Err" is the errcode returned; what `main` does with it is §2.

| # | Where | Condition (exact) | Err | Ignorable by `IGNORE_SB_ERRORS` | Pointer |
|---|---|---|---|---|---|
| 1 | read | primary at byte 1024 (blksize 1024, block 1) or, with `superblock`, at `superblock * block_size` (block start, so offset 0 of the block for blocks >= 2 KiB; block_size required else `EXT2_ET_INVALID_ARGUMENT`) | read errors | - | openfs.c:217-237 |
| 2 | csum type | `metadata_csum` and `s_checksum_type != 1` | `UNKNOWN_CSUM` (kept in `retval`, overwritten by 3/4 below) | no | openfs.c:241-244; csum.c:75-81 |
| 3 | sb csum | `metadata_csum` and crc32c(~0, first 1020 bytes) != `s_checksum`; the read is repeated up to 3 more times (same bytes) | `SB_CSUM_INVALID` | no | openfs.c:245-249; csum.c:83-107 |
| 4 | magic | `s_magic != 0xEF53` (after 2/3, so it replaces their error) | `BAD_MAGIC` | no | openfs.c:262-265 |
| 5 | rev | `s_rev_level > 1` (`EXT2_LIB_CURRENT_REV`) | `REV_TOO_HIGH` | no | openfs.c:267-270; ext2fs.h:66 |
| 6 | incompat | `s_feature_incompat & ~EXT2_LIB_FEATURE_INCOMPAT_SUPP` (§3) | `UNSUPP_FEATURE` | no (only `EXT2_FLAG_FORCE`) | openfs.c:275-284 |
| 7 | ro_compat | RW open only: `s_feature_ro_compat & ~EXT2_LIB_FEATURE_RO_COMPAT_SUPP` | `RO_UNSUPP_FEATURE` | no | openfs.c:286-295 |
| 8 | journal_dev | `journal_dev` incompat bit and no `JOURNAL_DEV_OK` | `UNSUPP_FEATURE` | no | openfs.c:297-301 |
| 9 | log sizes | `s_log_block_size > 6` or `s_log_cluster_size > 19` or `s_log_block_size > s_log_cluster_size` or `s_log_groups_per_flex > 31` (unsigned compares) | `CORRUPT_SUPERBLOCK` | no | openfs.c:304-312; ext2_fs.h:102-103,125-126 |
| 10 | bigalloc | `bigalloc` and caller lacks `EXT2_FLAG_64BITS` (e2fsck passes it unless `old_bitmaps` in e2fsck.conf) | `CANT_USE_LEGACY_BITMAPS` | no | openfs.c:318-322; unix.c:1512-1513 |
| 11 | cluster | no `bigalloc` and `s_log_block_size != s_log_cluster_size` | `CORRUPT_SUPERBLOCK` | no | openfs.c:324-328 |
| 12 | inode size | `EXT2_INODE_SIZE` (128 when rev 0, else `s_inode_size`) `< 128` or `> blocksize` or not a power of 2 | `CORRUPT_SUPERBLOCK` | no | openfs.c:329-336; ext2_fs.h:115-116 |
| 13 | desc size | `64bit` and (`s_desc_size == 0` or [not ignore and (`> 1024` or `< 64` or not a power of 2)]) | `BAD_DESC_SIZE` | partly: only `0` stays an error | openfs.c:339-350; ext2_fs.h:281-282 |
| 14 | ratio | `s_blocks_per_group != s_clusters_per_group << (log_cluster - log_block)` | `CORRUPT_SUPERBLOCK` | no | openfs.c:352-358 |
| 15 | blocksize arg | `-B`/`block_size` given and != actual | `UNEXPECTED_BLOCK_SIZE` | - | openfs.c:363-368 |
| 16 | ipg zero | `s_inodes_per_group == 0` | `CORRUPT_SUPERBLOCK` | no | openfs.c:384-387 |
| 17 | group math | `s_blocks_per_group < 8` or `> EXT2_MAX_BLOCKS_PER_GROUP` or `inode_blocks_per_group > EXT2_MAX_INODES_PER_GROUP` or descriptors-per-block == 0 or `s_first_data_block >= blocks_count` | `CORRUPT_SUPERBLOCK` | no | openfs.c:394-402 |
| 18 | groups | `ceil((blocks_count - first_data_block) / blocks_per_group) >> 32` | `CORRUPT_SUPERBLOCK` | no | openfs.c:403-409 |
| 19 | inode count | `group_desc_count * s_inodes_per_group != s_inodes_count` | `CORRUPT_SUPERBLOCK` | **yes** | openfs.c:411-416 |
| 20 | first_meta_bg | `meta_bg` and `s_first_meta_bg > desc_blocks` (`>`, so equal is accepted) | `CORRUPT_SUPERBLOCK` | **yes** | openfs.c:419-424 |
| 21 | descriptors | read `desc_blocks` blocks from the primary locations (§5.2); no checksum, range or count test here | read errors | - | openfs.c:425-493 |
| 22 | backup source | `superblock > 1` and group-descriptor checksums: clear `BLOCK_UNINIT`, `INODE_UNINIT`, `bg_itable_unused = 0`, recompute every `bg_checksum`, mark super dirty if RW | - | - | openfs.c:497-514 |
| 23 | MMP | `mmp` and not `SKIP_MMP` and (`RW` or `EXCLUSIVE`) -> `ext2fs_mmp_start` (§8) | MMP errors | - | openfs.c:516-525 |
| 24 | casefold | `casefold` -> `ext2fs_load_nls_table(s_encoding)` (result tested later at unix.c:1853) | - | - | openfs.c:537-538 |

`EXT2_MAX_BLOCKS_PER_GROUP(s) = (2^16 - 8) * (cluster size / block size)`; `EXT2_MAX_CLUSTERS_PER_GROUP = 2^16 - 8`;
`EXT2_MAX_INODES_PER_GROUP = 2^16 - inodes per block` (ext2_fs.h:291-296). Row 17 compares `inode_blocks_per_group` (not
`s_inodes_per_group`) with the inode cap (openfs.c:397): `traced`.

Not checked at open: `s_first_data_block` equal to 0/1 (only `>= blocks_count`), group descriptor contents, `s_clusters_per_group`
multiple of 8, `s_inodes_per_group` multiple of 8 or of inodes per block, `s_reserved_gdt_blocks`, `s_r_blocks_count`,
`s_blocks_count` limits (other than 18), `s_first_ino`, `s_creator_os`, `s_state`.

Bitmap-read guard (later, `e2fsck_read_bitmaps`, at the latest pass 5): `s_clusters_per_group / 8 > blocksize` or `s_inodes_per_group / 8 > blocksize`
-> `EXT2_ET_CORRUPT_SUPERBLOCK` -> `com_err ... while retrying to read bitmaps` + `fatal_error` exit 8 (rw_bitmaps.c:233-241; util.c:302-333;
pass5.c:52). Bitmap checksum errors are ignored there (`IGNORE_CSUM_ERRORS` set around the read); pass 5 reports them separately.

## 2. Open failure handling in `main` (moment: right after the first open)

| Situation | Behaviour | Pointer |
|---|---|---|
| open ok, then `ext2fs_check_desc(fs)` fails, not -p, no -b | `PR_0_CHECK_DESC_FAILED` (message, `PROMPT_NONE`); if `group_desc_count > 1` prints "Group descriptors look bad... trying backup blocks...", `get_backup_sb`, reopen from the backup; if the backup open fails and the first open had succeeded, close it and go back to the original superblock; with one group no backup is tried and the run continues with the bad descriptors (check_super_block then reports) | unix.c:1533-1581 |
| open error `BAD_MAGIC`, `SB_CSUM_INVALID` or `CORRUPT_SUPERBLOCK`, not -p, no -b | `PR_0_OPEN_FAILED` message (`ext2fs_open2: %m`, `PROMPT_NONE`), fs freed, "Superblock invalid, trying backup blocks...", `get_backup_sb`, reopen. Backup opens fine: the run continues on the backup (this is the "primary rewritten from backup": `ctx->superblock` set so the superblock is marked dirty and the flush writes the in-memory copy as primary, with `s_block_group_nr` 0) | unix.c:1533-1566,1864-1866; closefs.c:305,427 |
| `-p`, or `-b` given, or no backup found | no backup attempt (or `get_backup_sb` returned 8193 without setting `ctx->superblock`, so the reopen reads the primary again) -> `failure:` | unix.c:1533-1535; util.c:557-645 |
| `failure:` with `UNSUPP_FEATURE`/`RO_UNSUPP_FEATURE` and an unsupported bit in the three words | print `"%s has unsupported feature(s): ..."`, `fatal_error("Get a newer version of e2fsck!")`, exit 8, **no PR_ code** | unix.c:1582-1594,1834-1851,1716-1717 |
| `failure:` other errors | `com_err("while trying to open")`, then by errcode: `REV_TOO_HIGH` message + `PR_0_SB_CORRUPT`; short read, `EPERM`/`EACCES`, `ENXIO`, `EBUSY`, `ENOENT`, `EROFS` hints; otherwise if `CORRUPT_SUPERBLOCK` or `BAD_DESC_SIZE` and `IGNORE_SB_ERRORS` not yet set: "Trying to load superblock despite errors...", set the flag, restore the primary if a backup was tried, `goto restart`; else `PR_0_SB_CORRUPT` (+ `check_plausibility` for `BAD_MAGIC`) and `fatal_error` exit 8 | unix.c:1595-1660 |
| other errors (`UNKNOWN_CSUM`, `MMP_*`, `UNSUPP_FEATURE` for `journal_dev` only, `BAD_DESC_SIZE` second time) | same `failure:` text and `PR_0_SB_CORRUPT`, exit 8 | unix.c:1631-1659 |

`get_backup_sb(ctx, fs, name, manager)`: blocksize from `fs`/`-B` if known else loops 1024..65536; for each candidate group from
`ext2fs_list_backups(NULL, &three, &five, &seven)` (function not read: `unobserved` for its sequence) up to `limit` (device blocks /
blocks-per-group, or 128 if unknown) reads 1024 bytes at `group * bpg` (+1 block when blocksize is 1024) and accepts the first whose
`s_magic == 0xEF53` and `EXT2_BLOCK_SIZE == blocksize`; no checksum or feature test; sets `ctx->superblock`, `ctx->blocksize` only on success; else returns 8193
(util.c:557-645). The accepted backup is then opened with `ext2fs_open2(superblock, blocksize)`, so rows 2-20 of §1 apply to it.

After the open, once: `fs->flags |= MASTER_SB_ONLY` (unix.c:1672); device size by `ext2fs_get_device_size2` (regular file: `st_size / blocksize`,
floor; getsize.c:243-251) stored in `ctx->num_blocks`, `GOT_DEVSIZE` (unix.c:1674-1706); `s_rev_level > 1` again -> `REV_TOO_HIGH` + "Get a newer version" exit 8
(unix.c:1712-1718, unreachable after §1 row 5).

## 3. Feature words (moment: open rows 6-8, then `main` after journal replay)

| Word | Supported set (all others refused) | Pointer |
|---|---|---|
| compat | dir_prealloc, imagic_inodes, has_journal, resize_inode, dir_index, ext_attr, sparse_super2, fast_commit, stable_inodes, orphan_file | ext2fs.h:705-714 |
| incompat | filetype, journal_dev, meta_bg, recover, extents, flex_bg, ea_inode, mmp (only with `CONFIG_MMP`), 64bit, inline_data, encrypt, casefold, csum_seed, largedir | ext2fs.h:716-735 |
| ro_compat | sparse_super, huge_file, large_file, dir_nlink, extra_isize, gdt_csum, bigalloc, quota, metadata_csum, readonly, project, shared_blocks, verity, orphan_present | ext2fs.h:737-750 |
| soft-supported | ro_compat `replica` only with `EXT2_FLAG_SOFTSUPP_FEATURES`; e2fsck never passes it, so `replica` is refused | ext2fs.h:756-757 |

| Case | Where it stops | Outcome | Pointer |
|---|---|---|---|
| unsupported **incompat** bit (e.g. `compression`, `dirdata`, any bit not in the list) | open row 6 | unsupported-feature message, `Get a newer version of e2fsck!`, exit 8, no PR_ code, in -n, -p and -y alike; fs opened (and MMP started only after open succeeded) so no write | openfs.c:275-284; unix.c:1582-1594 |
| unsupported **ro_compat** bit (`has_snapshot` 0x80, `replica` 0x800, `btree_dir` 0x4, bits above `orphan_present`) | RW run: open row 7; **-n**: the open passes, the gate at unix.c:1830-1851 | same message and exit 8 | openfs.c:286-295; unix.c:1830-1851 |
| unsupported **compat** bit (`lazy_bg` 0x40, `exclude_bitmap` 0x100, ...) | only unix.c:1830-1851 (open does not test compat) | same; note this gate runs **after** MMP check (§8), journal check (§11) and journal replay (RW), so a volume with an unsupported compat bit and `needs_recovery` is replayed before the abort | unix.c:1753-1824,1830-1851 |
| `journal_dev` incompat on an ordinary run | open row 8 `UNSUPP_FEATURE`; `features[]` are all zero (the bit is in the supported set), so the feature-print branch is skipped and `failure:` ends in `PR_0_SB_CORRUPT`, exit 8 | `unobserved` that this is the intended message | openfs.c:297-301; unix.c:1592-1596,1654 |
| `bigalloc` without `64bit` | accepted by open when `EXT2_FLAG_64BITS` is passed (it is by default); descriptors stay 32 bytes | no check ties bigalloc to 64bit | openfs.c:318-322; unix.c:1512-1513 |
| `bigalloc` without `extents` | no test in `check_super_block` (only `64bit` without `extents` has one: `PR_0_64BIT_WITHOUT_EXTENTS`, `PROMPT_FIX`, `PR_PREEN_OK|PR_NO_OK`, sets `extents`) | not checked (traced search of super.c) | super.c:1077-1083 |
| `shared_blocks` (ro_compat 0x4000) | accepted; with `-E unshare_blocks` (implies -f) and no duplicate blocks found, pass 1 clears the bit unless -n; without the option duplicate-block handling skips shared blocks | pass1.c:2178-2183,2400-2404; unix.c:762-765 |
| `readonly` (ro_compat 0x1000) | accepted, no special handling found in the files read | `unobserved` for the rest of e2fsck |
| casefold without a known encoding | after the feature gate: `"%s has unsupported encoding: %0x"`, "Get a newer version", exit 8 | unix.c:1853-1857 |
| casefold feature clear, `s_encoding`/`s_encoding_flags` non-zero | the encoding table is loaded only with the feature (openfs.c:537) and unix.c:1853 tests only with the feature; pass2.c:1085 reads `s_encoding_flags` (not read beyond that line) | openfs.c:537-538; unix.c:1853 |
| `metadata_csum` and `gdt_csum` both set | `PR_0_META_AND_GDT_CSUM_SET` (`PROMPT_FIX`, `PR_PREEN_OK|PR_NO_OK`): clear `gdt_csum`, recompute all descriptor checksums | super.c:1058-1066 |
| `csum_seed` without `metadata_csum` | `PR_0_CSUM_SEED_WITHOUT_META_CSUM` (`PROMPT_FIX`, `PREEN_OK|NO_OK`): clear feature and `s_checksum_seed` | super.c:1068-1075 |
| rev 0 with any feature word non-zero | RW only: `PR_0_FS_REV_LEVEL` (`PROMPT_FIX`, `PREEN_OK|NO_OK`) -> `ext2fs_update_dynamic_rev`: `s_rev_level` 1, `s_first_ino` 11, `s_inode_size` 128, other fields untouched; backups rewritten (`MASTER_SB_ONLY` cleared). -n: not reached at all (guard `!READONLY`), nothing reported there. Pass 1 has the same problem as `PR_1_FS_REV_LEVEL` when e2fsck itself turns on `large_file`/`largedir` | super.c:1277-1292; closefs.c:245-251; pass1.c:2160-2169 |
| Hurd and `filetype` | RW only: `PR_0_HURD_CLEAR_FILETYPE` (`PROMPT_CLEAR`, flags 0, so -p halts): clear `filetype`, backups rewritten. No test of Hurd against `64bit` or `ea_inode` anywhere in e2fsck (searched `s_creator_os` in e2fsck/*.c: only super.c:1268, pass1.c:1930-1947, pass1.c:3687, pass2.c:2049-2086) | super.c:1263-1275 |

libext2fs reads feature words regardless of revision (`EXT2_HAS_*_FEATURE` do not look at `s_rev_level`), but inode size and first inode
come from constants (128, 11) when `s_rev_level == 0` (ext2_fs.h:115-118,817-822): `traced`.

## 4. Superblock value checks in `check_super_block` (moment: pass 0, after the open and the feature gate)

Each `check_super_value` failure: `PR_0_MISC_CORRUPT_SUPER` (`PROMPT_NONE`, then `PR_0_SB_CORRUPT`), `E2F_FLAG_ABORT`, return from
`check_super_block` at the first failing test; `main` then `fatal_error`: **abort, exit 8, in -n, -p and -y alike** (no preenhalt: prompt is none),
the fs is still "valid" so no +4. Ranges are inclusive (`value < min` or `value > max` fails).

### 4.1 Ordered value tests (super.c:928-1027)

| # | Field | Test that fails | Notes |
|---|---|---|---|
| 1 | `s_inodes_count` | `< 1` | |
| 2 | blocks count (with `_hi` only if `64bit`) | `< 1` or `> blks_max`, `blks_max = (2^32 * EXT2_MAX_BLOCKS_PER_GROUP)` capped at `2^48 - 1` (64bit) or `2^32 - 1` | lib reads the hi word only with 64bit (blknum.c:107-112) |
| 3 | `s_first_data_block` | `> blocks_count` | exact value test is #17 |
| 4 | `s_log_block_size` | `> 6` | |
| 5 | `s_log_cluster_size` | `< s_log_block_size` or `> 19` | |
| 6 | `s_clusters_per_group` | `< 8` or `> cpg_max`, `cpg_max = min(8 * blocksize, 65528)` | no multiple-of-8 test |
| 7 | `s_blocks_per_group` | `< 8` or `> bpg_max`, `bpg_max = min(8 * blocksize * cluster ratio, 65528 * ratio)` | |
| 8 | `s_inodes_per_group` | `< inodes per block` or `> ipg_max`, `ipg_max = min(inodes_per_block * (blocks_per_group - 4), 65536 - inodes_per_block)` | **not** `8 * blocksize` |
| 9 | reserved blocks (with `_hi` if 64bit) | `> blocks_count / 2` (integer division) | |
| 10 | `s_reserved_gdt_blocks` | `> blocksize / 4` | equal accepted |
| 11 | `s_desc_size` | `> 1024` or not a power of 2 (0 passes) | applies **with or without** `64bit` |
| 12 | `s_inodes_per_group * group_desc_count` | `> 2^32 - 1` -> `PR_0_INODE_COUNT_BIG` (`PROMPT_NONE`, `PR_AFTER_CODE`) abort | |
| 13 | `s_inodes_count` vs that product | differs -> `PR_0_INODE_COUNT_WRONG` (`PROMPT_FIX`, flags 0): fix sets `s_inodes_count`; **-p halts (exit 4)**; -n or "no": `PR_0_MISC_CORRUPT_SUPER` ("inodes_count") abort | reachable only when the first open used `IGNORE_SB_ERRORS` (open row 19 refuses first) |
| 14 | `s_first_ino` (rev >= 1) | `< 11` or `> s_inodes_count` | |
| 15 | inode size | `< 128`, `> blocksize` or not a power of 2 | already refused by open row 12 |
| 16 | `s_blocks_per_group != s_clusters_per_group * ratio` | `PR_0_MISC_CORRUPT_SUPER` ("block_size") abort | already refused by open row 14 |
| 17 | `ctx->num_blocks < blocks_count` (device smaller) | `PR_0_FS_SIZE_WRONG` (`PROMPT_ABORT`, flags 0): -y/interactive yes -> `fatal_error` inside `fix_problem` (exit 8); **-p -> preenhalt exit 4**; **-n -> answer 0: continues**, fs unmarked valid (exit 4 at the end) | longer device: no test (`<` only) |
| 18 | `s_first_data_block != (log_block_size == 0 && ratio == 1 ? 1 : 0)` | `PR_0_FIRST_DATA_BLOCK` (`PROMPT_NONE`, `PR_AFTER_CODE`) abort | so 1 KiB with bigalloc expects 0 |

### 4.2 Group size fields

BIGALLOC-001/005/921/924/940, GEOM-003/004/087/3050/4000, SB-7201, LAYOUT-001..005,013: the only tests are open rows 9, 11, 14, 17, 18 and the table above
(#2, #5-#8, #16). Specific facts: `s_log_cluster_size` 18 and 19 both accepted (max is 19; `EXT2_MAX_CLUSTER_LOG_SIZE 29 - 10`); `s_log_cluster_size == s_log_block_size` is a
legal bigalloc (ratio 1; `cluster_ratio_bits` 0); `s_clusters_per_group > min(8 * blocksize, 65528)` fails #6 (a value of `(blocksize - 1) * 8`, as the record says mke2fs writes for 128 MiB+ clusters, is below that cap and passes; whether mke2fs writes it is `unobserved` here); `s_inodes_per_group` between `8 * blocksize` and
`ipg_max` passes #8 and is refused later by the bitmap-read guard (§1, exit 8); `s_inodes_per_group` up to `65536 - inodes_per_block` is the e2fsck bound (`EXT2_MAX_INODES_PER_GROUP`, 65504 at 8 KiB/256-byte inodes), a bit below `8 * 8192`.
Not checked in these files (`traced (search)` of openfs.c, super.c, rw_bitmaps.c for `% 8`, `& 7`): `s_clusters_per_group` and `s_inodes_per_group` multiple of 8, `s_inodes_per_group`
multiple of inodes per block; the `inode_blocks_per_group` rounding (openfs.c:359-362) absorbs both. A non-multiple `s_inodes_per_group` still trips open row 19 / table #13 when `s_inodes_count`
was not changed with it.
Last-group shortness (EXT4-VAL-GROUP-020): bitmap padding is a pass-5 test (`check_block_end`, PR_5_BLOCK_BMAP_PADDING; function bodies only grepped): `unobserved` for its result.

### 4.3 Flex group size

`s_log_groups_per_flex > 31` -> open row 9 `CORRUPT_SUPERBLOCK`; 31 accepted (BG-997). Without `flex_bg` the field is still tested at open (row 9 has no feature condition). e2fsck uses
`1 << s_log_groups_per_flex` only in `new_table_block` when relocating tables (pass1.c:4180).

### 4.4 Counts, 64bit halves, descriptor size

`s_blocks_count_hi`, `s_r_blocks_count_hi`, `s_free_blocks_hi` are combined only with `64bit` (blknum.c:107-112,137-142,167-172): SB-803/901 `traced`. `s_desc_size` is
interpreted only with `64bit` (`EXT2_DESC_SIZE`, ext2_fs.h:283-284) but tested by #11 always: a non-64bit volume with `s_desc_size` 48 or 2048 aborts (exit 8); 64, 128, 1024 pass #11 and are ignored (SB-804).
With `64bit`: `s_desc_size` 0 -> open row 13 (not ignorable: first try prints open failure and tries backups, second try after `IGNORE_SB_ERRORS` fails again -> `PR_0_SB_CORRUPT`, exit 8);
32 with `64bit` is refused by row 13 on the first try (`< 64`), passes row 13 on the second (ignore), passes #11, and `ext2fs_check_desc` accepts it (power of 2): descriptor hi fields are then read past the 32-byte
descriptor (`unobserved` outcome). `s_desc_size` 1024 with 1 KiB blocks: `EXT2_DESC_PER_BLOCK` 1, accepted; the descriptor checksum covers all 1024 bytes (csum.c:720,737-757).

### 4.5 Device size (EXT4-VAL-GROUP-025, EXT4-DMG-GROUP-032)

Table #17 above. Device longer than the volume: no test; the group count comes from `s_blocks_count` (openfs.c:403-410).

### 4.6 Extra isize (GEOM-046, EXT4-VAL-SUPER-019/075/076, EXT4-VAL-SUPER-011)

Only when `EXT2_INODE_SIZE > 128` (super.c:1029): `min = 4` (i_extra_isize + i_checksum_hi), `max = inode_size - 128`. For `s_min_extra_isize` and `s_want_extra_isize` each:
non-zero and (`< 4` or `> max` or `& 3`) -> `PR_0_BAD_MIN_EXTRA_ISIZE` / `PR_0_BAD_WANT_EXTRA_ISIZE` (`PROMPT_FIX`, flags 0, so -p halts); fix sets
`sizeof(struct ext2_inode_large) - 128` = 32 (`i_projid` at 0x9c, ext2_fs.h:503). 0 is accepted; 28 and 32 are accepted when inode size >= 160; on 128-byte inodes the test is skipped (SB-076, GEOM-046 fields read by
nothing else except pass1.c:654, `i_extra_isize = s_want_extra_isize` for inodes e2fsck expands: only that line seen). The `extra_isize` ro_compat feature is not consulted by the test (`traced`).

### 4.7 Revision (SB-002/003/072, EXT4-CHK-SUPER-022/4000, SB-8220)

`s_rev_level > 1`: §1 row 5; `main` then prints "filesystem revision is apparently too high", `PR_0_SB_CORRUPT`, `fatal_error` (no backup tried, no IGNORE retry): exit 8 (unix.c:1601-1607,1659).
Rev 0: inode size 128 and first inode 11 are constants; `s_first_ino`/`s_inode_size` are not tested for rev 0 (super.c:990). Rev 1: #14 and #15. Feature words with rev 0: §3 last-but-two row. `s_minor_rev_level`: not read (`traced (search)`).

### 4.8 Creator OS (SB-007/008/010, SB-6200)

`s_creator_os` is read by the Hurd filetype test (§3), by pass 1 (1930-1947, 3687) and pass 2 (2049-2086) for the osd1/osd2 layout and by nothing at superblock level (`traced (search)`). Other values (2 Masix ... 5+): no
superblock-level test. `HURD_COMPAT` of the kernel does not exist in e2fsck: no refusal for `64bit`/`ea_inode` on the Hurd.

### 4.9 UUID (SB-025/027)

`s_uuid` all zero: RW, `metadata_csum` off, and (`!csum_flag || !mounted`): `PR_0_ADD_UUID` (`PROMPT_NONE`): `uuid_generate`, `ext2fs_init_csum_seed`, dirty, `MASTER_SB_ONLY` cleared (backups rewritten). -n: not attempted
(`!READONLY` guard). With `metadata_csum` and a null UUID the branch is skipped (checksums seeded from the null UUID keep working). Reading a UUID never fails (super.c:1228-1244).
The UUID seeds `fs->csum_seed` when `metadata_csum` or `ea_inode` is set and no `csum_seed` feature (csum.c:33-41).

### 4.10 Test_fs flag (EXT4-VAL-SUPER-016)

RW, `clear_test_fs_flag` (default 1), `EXT2_FLAGS_TEST_FILESYS` set and (`/proc/filesystems` lists `ext4` or `check_for_modules("ext4")`): `PR_0_CLEAR_TESTFS_FLAG` (`PROMPT_CLEAR`, `PREEN_OK`): clear, `MASTER_SB_ONLY` cleared.
Whether the host kernel has ext4 is `unobserved` (runtime). super.c:1246-1261; util.c:680-717 (not read).

### 4.11 Hash flags and defaults (SB-1009, SB-1145)

`e2fsck_fix_dirhash_hint` (RW, `dir_index`, and neither `SIGNED` nor `UNSIGNED` flag set): `PR_0_DIRHASH_HINT` (`PROMPT_NONE`) sets `SIGNED` or `UNSIGNED` by the char-signedness of the build (`(char)255 == -1`): super.c:850-872.
Both bits set: no action. Users of the flag: `if (s_flags & UNSIGNED) hash_alg += 3` (pass2.c:1256-1258, rehash.c:161-163/473-475, lib link.c:121-123): UNSIGNED wins, SIGNED never read elsewhere (`traced`).
`s_def_hash_version` is read only by rehash (rehash.c:160,472,689), never validated in the files searched (`traced (search)` e2fsck/*.c): a value of 6 or higher is not reported by the superblock checks.
Other `s_flags` bits (0x10 snapshot, 0x20, 0x40): not read (SB-805; `traced (search)`).

## 5. Group descriptors

### 5.1 Reading, size and hi words

`EXT2_DESC_SIZE = 64bit ? s_desc_size : 32`; descriptors are addressed at `group * (desc_size & ~7)` in the table (blknum.c:209-216). Location hi words are used only with `64bit` (blknum.c:268-276,335-343);
`bg_free_blocks_count_hi`, `bg_itable_unused_hi` likewise (361-369,440-448). Bytes 0x14 (`bg_exclude_bitmap_lo`), 0x34, 0x3c and 64..desc_size are read by no accessor in these files (`traced (search)` blknum.c, csum.c, super.c, check_desc.c): BG-801, BG-984.
Checksum: `ext2fs_group_desc_csum` covers the full `EXT2_DESC_SIZE` bytes (little-endian build): `metadata_csum`: low 16 bits of crc32c(`csum_seed`, group number LE32, descriptor with `bg_checksum` zeroed); `gdt_csum`: crc16 over uuid, group, bytes before `bg_checksum`, then the rest to `desc_size`
(csum.c:716-784). Undefined `bg_flags` bits and padding are inside the covered range (BG-6205, BG-801, BG-984).

### 5.2 Where descriptor blocks are read (EXT4-VAL-GROUP-005/006/007/920/921/989/991/992, GEOM-008, BIGALLOC-920)

| Case | Rule in code | Pointer |
|---|---|---|
| table blocks | `desc_blocks = ceil(group_desc_count / (blocksize / desc_size))`; the table spans blocks `n` for `n < first_meta_bg` | openfs.c:417-418 |
| classic block `i` | `group_block + i + 1 (+1 if i == 0, blocksize 1024, ratio > 1)`; primary `group_block = s_first_data_block`; `group_zero_adjust = 1` when `group_block == 0 && blocksize == 1024` (1 KiB bigalloc, first data block 0): descriptors start at block 2 | openfs.c:35-52,431-445,457-460 |
| meta_bg block `i >= first_meta_bg` | `bg = descs_per_block * i`; block = first block of group `bg` + (1 if `bg_has_super(bg)`); a metablock group therefore spans `blocksize / desc_size` groups (BG-921); when reading from a backup (`group_block != s_first_data_block`) and the next group still fits, the copy in group `bg + 1` is read | openfs.c:53-80 |
| first_meta_bg | clipped to `desc_blocks` for reading; `s_first_meta_bg == desc_blocks` is accepted (`>` tests); `>` -> open row 20 (ignorable) / `PR_0_FIRST_META_BG_TOO_BIG` (`PROMPT_CLEAR`, flags 0, -p halts): clears `meta_bg`, `s_first_meta_bg = 0`; -n unmarks valid | openfs.c:419-424,450-456; super.c:1091-1100 |
| 1 KiB, `s_first_data_block` 0 with `meta_bg`, descriptor 0 | `i == 0 && blocksize == 1024 && ratio > 1` adds 1 (EXT4-VAL-GROUP-007 / BIGALLOC-920: block 0 + has_super 1 + adjust 1 = 2) | openfs.c:46-47,80 |
| partial last metablock group (BG-991) | only the primary copy is read by open; the second and last copies are never read or compared by the files read (`unobserved` whether anything else reads them); writing (`ext2fs_flush2`) loops existing groups only, so the absent third copy is never written | closefs.c:382-413; `ext2fs_super_and_bgd_loc2` closefs.c:103-118 |
| `meta_bg` + `flex_bg` (BG-992) | descriptors located as above; bitmap/table locations come from each descriptor and are only range tested (5.4) | check_super_block 1105-1147 |

### 5.3 Which groups hold a backup (BG-001..004, BG-6208, SB-1055)

`ext2fs_bg_has_super(fs, g)` (closefs.c:36-55): `g == 0` -> 1; `sparse_super2` -> `g == s_backup_bgs[0] || g == s_backup_bgs[1]` (no ordering, range or feature test; an entry 0 matches only group 0, already 1);
otherwise `g <= 1 || !sparse_super` -> 1; even -> 0; odd -> power of 3, 5 or 7. `s_backup_bgs` is read nowhere outside the `sparse_super2` branch of this function (`traced (search)` e2fsck/*.c, closefs.c). Consumers: `ext2fs_reserve_super_and_bgd`
(alloc_sb.c:44-80) from `mark_table_blocks` (pass1.c:4296-4300) and `ext2fs_check_desc` (check_desc.c:52-53); `check_backup_super_block` (§6); the resize inode check (§7). No code compares the actual on-disk backups' presence with these rules.
Effect on pass 5: the expected block map is built from the rule; any on-disk bitmap bit set for a block the rule does not reserve is `PR_5_BLOCK_UNUSED` (13.4).

### 5.4 Bitmap and inode-table locations (EXT4-VAL-GROUP-008..012, BG-922, BG-1001, GEOM-128, EXT4-VAL-HTREE-002, RESIZE-937, EXT4-CHK-GROUP-036)

`check_super_block` per group (super.c:1105-1147): range `first_block..last_block` = the whole volume `[s_first_data_block, blocks_count - 1]` with `flex_bg`, else the group's own range (`ext2fs_group_first_block2`..`last_block2`).

| Test | Fails when | Problem | Fix when answered yes | -p | -n |
|---|---|---|---|---|---|
| block bitmap | `loc < first_block` or `loc > last_block` | `PR_0_BB_NOT_GROUP` (`PROMPT_RELOCATE`, latch `PR_LATCH_RELOC`, flags otherwise 0) | loc set to 0 | halts (not PREEN_OK) | no change, fs unmarked valid |
| inode bitmap | same | `PR_0_IB_NOT_GROUP` | loc set to 0 | halts | same |
| inode table | `loc < first_block` or `loc + inode_blocks_per_group - 1 > last_block` | `PR_0_ITABLE_NOT_GROUP` (message adds "WARNING: SEVERE DATA LOSS POSSIBLE") | loc set to 0 | halts | same |
| zero location | after the tests, `loc == 0` | no message unless it also failed the range test (with `first_block == 0` zero is in range): `invalid_*_flag[g]++`, `invalid_bitmaps++` | - | - | - |

Consequence of a zero location (RW): `s_state &= ~VALID_FS`, dirty (super.c:1221-1224); pass 1 `handle_fs_bad_blocks` -> `new_table_block` allocates a new bitmap or inode table (pass1.c:2115-2116,4154-4210; body not read: `unobserved` for how data in the old table is treated; the problem text says data loss is possible,
the new inode table is empty).
Everything else about placement is **not checked** in superblock/descriptor code: contiguity of a flex group's tables (BG-010, BG-011, BG-012), position relative to the group start, stride offsets (GEOM-128), overlap among different groups' tables except in
`ext2fs_check_desc` and `mark_table_blocks`. A table straddling a group boundary (BG-1001) passes with `flex_bg` (range is the volume) and fails without it (`> last_block` of its own group).

`ext2fs_check_desc` (not -p, not -b; runs after a successful open): `EXT2_DESC_SIZE` not power of 2 -> `BAD_DESC_SIZE`; builds a sub-cluster map with every group's super/descriptor reservation; per group: block bitmap `< first || > last || already marked` -> `GDESC_BAD_BLOCK_MAP`; inode bitmap same ->
`GDESC_BAD_INODE_MAP`; inode table `< first` or last block `> last_block` or any block already marked -> `GDESC_BAD_INODE_TABLE` (check_desc.c:33-104). Failure -> `PR_0_CHECK_DESC_FAILED` + backup attempt (§2).
`mark_table_blocks` (pass 1) then reports overlaps among tables/bitmaps/superblock+descriptor reservations: `PR_1_ITABLE_CONFLICT`, `PR_1_BB_CONFLICT`, `PR_1_IB_CONFLICT` (all `PROMPT_RELOCATE`, flags 0): relocation via `invalid_*_flag` (pass1.c:4286-4364).
BG-922 (bigalloc flex): marks are per block into a sub-cluster map, converted to cluster granularity afterwards (pass1.c:1379-1381), so blocks of different groups sharing a cluster are not conflicts. `s_overhead_clusters` is not read (§12).
RESIZE-937: variant 1 (descriptors beyond the superblock's count): groups come from `s_blocks_count`, extra descriptors in the last descriptor block are never examined; variant 2 (count new, descriptor zero): zero locations -> the table above (with `flex_bg` and `s_first_data_block` > 0 a zero location is out of range: `PR_0_*_NOT_GROUP`; the other flags follow).

### 5.5 Checksum, UNINIT flags and counts (super.c:1148-1214)

| Test | Fails when | Problem and fix | Notes |
|---|---|---|---|
| counts | `bg_free_blocks_count > s_blocks_per_group` or `bg_free_inodes_count > s_inodes_per_group` or `bg_used_dirs_count > s_inodes_per_group` | no message; `ext2fs_unmark_valid` | forces a full check (see §9) and pass 5 fixes counts |
| checksum | `has_group_desc_csum && bg_checksum != computed` | `PR_0_GDT_CSUM` (`PROMPT_FIX`, `PREEN_OK`, latch `PR_LATCH_BG_CHECKSUM`: question `PR_0_GDT_CSUM_LATCH` asked once): clear `BLOCK_UNINIT` and `INODE_UNINIT`, `bg_itable_unused = 0`, recompute; always `ext2fs_unmark_valid` (even when fixed) | -n: unchanged, still unmark valid |
| flags without csum | no `metadata_csum`/`gdt_csum` and (`BLOCK_UNINIT` or `INODE_UNINIT` or `bg_itable_unused != 0`) | `PR_0_GDT_UNINIT` (`PROMPT_FIX`, `PREEN_OK`): clear them; unmark valid | `INODE_ZEROED` alone is not tested |
| last group | group `count-1` has `BLOCK_UNINIT` | `PR_0_BB_UNINIT_LAST` (`PROMPT_FIX`, `PREEN_OK`): clear; unmark valid | regardless of csum feature |
| unused count | csum feature and (`bg_itable_unused > bg_free_inodes_count` or `> s_inodes_per_group`) | `PR_0_GDT_ITABLE_UNUSED` (`PROMPT_FIX`, `PREEN_OK`): set 0; unmark valid | `>`: equal accepted |
| other bits | `bg_flags` bits other than the two UNINIT bits | nothing tests them | BG-6205 |
| free totals | `s_free_blocks_count > blocks_count` or `s_free_inodes_count > s_inodes_count` | `ext2fs_unmark_valid` silently | super.c:1212-1214 |

After the loop `ctx->free_blocks`/`free_inodes` hold the descriptor sums (super.c:1209-1210) and `check_if_skip` may rewrite the superblock totals from them (unix.c:432-449: `PR_0_FREE_INODE_COUNT`/`PR_0_FREE_BLOCK_COUNT`, `PROMPT_NONE`, `PR_PREEN_NOMSG`, skipped with -n).
Checks that do **not** exist at this level (`traced (search)` super.c, check_desc.c): `bg_itable_unused` leaving inodes below `s_first_ino` initialised (LAYOUT-026); `INODE_UNINIT` with `bg_free_inodes_count != s_inodes_per_group`; `BLOCK_UNINIT` on a group that holds metadata (reconstructed instead, 5.6);
the group's superblock/descriptor/reserved blocks fitting in the group (LAYOUT-029): only the table-range tests above apply.
Final rewrite: a completed RW full run calls `ext2fs_set_gdt_csum` (unix.c:2093): per group, `BLOCK_UNINIT` set when `free_blocks == s_blocks_per_group` and not last group; `INODE_UNINIT` set and `itable_unused = ipg` when `free_inodes == ipg`, else cleared and `itable_unused = ipg - last used inode`; then checksum recomputed; other flag bits untouched (csum.c:823-870). So stale `bg_itable_unused` or UNINIT flags are rewritten silently at the end (BG-014/018, CONVERT-015, LAYOUT-025/026).

### 5.6 UNINIT and lazy init as the library reads them (BG-014..018, BG-650, CONVERT-015)

| Item | Behaviour | Pointer |
|---|---|---|
| block bitmap read | group with csum feature, `BLOCK_UNINIT` **and a valid descriptor checksum**: bitmap not read, zero-filled; bitmap location `>= blocks_count` is also treated as zero; afterwards every `BLOCK_UNINIT` group gets super + descriptors + reserved GDT (`ext2fs_reserve_super_and_bgd`), its inode table range and both bitmap blocks marked | rw_bitmaps.c:363-391,183-218; alloc_sb.c:44-80 |
| inode bitmap read | `INODE_UNINIT` with csum feature and valid descriptor checksum: zero-filled, not read | rw_bitmaps.c:401-429 |
| inode scan | with the csum feature: `EXT2_SF_DO_LAZY` skips `INODE_UNINIT` groups; `inodes_left = ipg - bg_itable_unused` (0 if unused >= ipg); blocks to read trimmed to match | inode.c:196-208,228-229,639-642 |
| `INODE_ZEROED` | not consulted in the files read (`unobserved` whether any other code uses it; pass 5 sets it after a discard that zeroes, pass5.c:735-742) | - |
| group descriptor invalid csum | the UNINIT flags are then ignored by the readers above (the bitmap is read from disk) and cleared by `PR_0_GDT_CSUM` | rw_bitmaps.c:366-368 |
| open from a backup | UNINIT flags cleared and `itable_unused = 0` for every group (csum feature) | openfs.c:501-514 |

Past forms BG-015/BG-650 (BLOCK_UNINIT on groups that have backups or reserved GDT): the library reconstructs the in-use bits for all BLOCK_UNINIT groups with the same rule used for the expected map (`mark_table_blocks`), so no pass-5 difference arises from the flag alone; pass 5 only
reports `PR_5_BLOCK_UNINIT` when a **used** block is missing from the bitmap of a BLOCK_UNINIT group (pass5.c:433-442, `PROMPT_FIX`, `PREEN_OK`, clears the flag).

## 6. Backup superblocks

### 6.1 Reading from a backup (SB-1049, SB-086/087/089/091, SB-7100, SB-7101, SB-920)

Only `-b N` (and the automatic fallback of §2) reads one. `N` is the block number of the 1024-byte structure, in `-B` blocksize units, read at `N * blocksize` (offset 0 of the block for blocks >= 2 KiB; for 1 KiB the structure starts at block `1 + g * bpg`): openfs.c:217-237; `get_backup_sb` adds 1 for 1024 (util.c:615-616).
`s_block_group_nr` is never read (`traced (search)` e2fsck/*.c, openfs.c, closefs.c); the flush forces it to 0 for the primary (closefs.c:305,427) and writes `min(g, 65535)` into backups (closefs.c:260-263): SB-086/087 writer side `traced`.
A backup written by libext2fs has `VALID_FS` cleared and `needs_recovery` cleared (closefs.c:327-328,456); opening from it therefore gives: `check_if_skip` reason " was not cleanly unmounted" (unix.c:384-385); journal: when `ctx->superblock` is set and the journal superblock `s_start != 0` while the flag is clear,
`PR_0_JOURNAL_RECOVERY_CLEAR` then `PR_0_JOURNAL_RUN_DEFAULT` (`PROMPT_NONE`: runs the journal anyway, sets `E2F_OPT_FORCE`) (journal.c:1580-1590). A backup copied by the kernel (online resize) may have `VALID_FS`/`needs_recovery` set (SB-091): then with -b and no -f and a clean state `check_if_skip` can skip the check (`ctx->superblock` does not force one) while the superblock is dirty
and flushed (unix.c:1864-1866,483-485): `traced`; whether the kernel copy has those bits is `unobserved` (kernel not read).
Orphans from a backup (SB-7100/7101): `check_super_block` runs `release_orphan_inodes` (RW) on whatever `s_last_orphan` the backup carries and on the orphan file when `orphan_present` is set (§10); nothing compares them with the primary. The orphan-file blocks are read **now**, not as they were when the copy was written (`traced`).

### 6.2 Comparing the primary with a backup: `check_backup_super_block` (INV-SUPERBLOCK-3600, SB-092)

Called from `check_if_skip` (unix.c:386) and from the final write (unix.c:2085). Returns 0 at once if `MASTER_SB_ONLY` is clear, fs not valid, `ERROR_FS` in `s_state`, abort/cancel, or **-n**.
Otherwise for `g = 1..group_desc_count-1` with `ext2fs_bg_has_super(g)`: read 1024 bytes at `ext2fs_group_first_block2(g)`; read error -> next group; not plausible (`magic != 0xEF53`, `rev > 1`, `log_block_size + 10 > 16`, `inode size < 128`) -> next group;
**first plausible backup only**: differs if `s_feature_compat` (all bits), `s_feature_incompat & ~(extents|recover)`, `s_feature_ro_compat & ~(large_file|dir_nlink|orphan_present)`, `s_blocks_count`, `s_blocks_count_hi` (raw), `s_inodes_count`, or `s_uuid` differ -> `ret = 1`; then `break`.
Result 1: `check_if_skip` prints " primary superblock features different from backup, check forced" (full check), and the final write clears `MASTER_SB_ONLY` so `ext2fs_flush2` rewrites **all** backup superblocks and descriptor copies from the primary (closefs.c:390-405). No PR_ code, no prompt, no -n effect.
Never compared: times, counters, free counts, `s_state`, `s_block_group_nr`, `s_last_orphan`, other backups (`traced`). A backup with a different `s_blocks_count_hi` is compared even without `64bit`.

## 7. Resize inode (RESIZE-*, BG-315, CONVERT-946, INV-LAYOUT-010/031/033/034)

`check_resize_inode` runs after `check_if_skip`, i.e. **not when the check is skipped as clean** (unix.c:1888-1889). All problems below are `PROMPT_FIX/CLEAR/RECREATE` with flags 0: **-p halts**; -n unmarks valid.

| Step | Condition | Problem | Fix | Pointer |
|---|---|---|---|---|
| 1 | `resize_inode` and `meta_bg` both set | `PR_0_DISABLE_RESIZE_INODE` (`PROMPT_FIX`) | clear `resize_inode`, `s_reserved_gdt_blocks = 0`, dirty (any sizes; version-limited claims in the inputs are `unobserved`) | super.c:734-740 |
| 2 | no `resize_inode` and `s_reserved_gdt_blocks != 0` (runs after step 1 on the new state) | `PR_0_NONZERO_RESERVED_GDT_BLOCKS` (`PROMPT_FIX`) | set 0 | super.c:746-755 |
| 3 | read inode 7 fails | with the feature: `E2F_FLAG_RESIZE_INODE`, return | recreated at end of pass 1 | super.c:759-764 |
| 4 | no feature and any `i_block[i] != 0` (i < 15) | `PR_0_CLEAR_RESIZE_INODE` (`PROMPT_CLEAR`) | zero the whole inode 7 (its blocks become unreferenced; pass 5 frees them) | super.c:770-782 |
| 5 | feature and (another slot than `i_block[13]` non-zero, or `i_block[13] == 0`, or `i_links_count == 0`, or `!(i_mode & S_IFREG)` (bit test, so any mode with bit 0100000 passes: regular, symlink, socket), or DIND block `< s_first_data_block` or `>= blocks_count`) | `PR_0_RESIZE_INODE_INVALID` (`PROMPT_RECREATE`) | zero inode 7, set `E2F_FLAG_RESIZE_INODE`; RW (even if declined) `s_state &= ~VALID_FS`; recreated at the end of pass 1 with `ext2fs_create_resize_inode` (failure: `PR_1_RESIZE_INODE_CREATE` `PROMPT_CONTINUE`: no -> abort) | super.c:788-809; pass1.c:2127-2146 |
| 6 | read DIND block fails | same as 5 | | super.c:814-816 |
| 7 | for `i < s_reserved_gdt_blocks / 4` (**integer division by 4**; at most the first quarter of the reserved blocks, none when `< 4`): `dind[(desc_blocks + i) % (blocksize/4)] != s_first_data_block + 1 + desc_blocks + i` (+1 when blocksize 1024 and first data block 0) | same as 5 | | super.c:818-829 |
| 8 | for each reserved block read: for every group `j >= 1` with `ext2fs_bg_has_super(j)`: `ind[k++] != pblk + j * s_blocks_per_group` (32-bit `blk_t`) | same as 5 | | super.c:830-838 |

Not checked here: `i_size`, `i_blocks`, `EXTENTS_FL`, entries after the first quarter, `s_reserved_gdt_blocks` vs the number of mapped entries, cluster accounting (RESIZE-313/314/921, RESIZE-001 sizes): pass 1 inode 7 branch (pass1.c:1886-1888 mode test) and `check_blocks` marks only the DIND block (pass1.c:3938-3948);
`check_blocks` size/blocks tests for inode 7 are `unobserved` (not read). Entries are indexed modulo pointers-per-block (RESIZE-951: slot `(desc_blocks + i) % (blocksize/4)`). `sparse_super2` (RESIZE-920): step 8 uses `bg_has_super`, so only the backup groups of §5.3 are expected.
`s_reserved_gdt_blocks == 0` with `resize_inode` (RESIZE-927): steps 7 and 8 do not iterate; step 5 still requires a DIND block. At the maximum `blocksize/4` (RESIZE-925) accepted by §4.1 #10.
CONVERT-946: `resize_inode` cleared but `s_reserved_gdt_blocks != 0`: step 2 (`PR_0_NONZERO_RESERVED_GDT_BLOCKS`, any state of `VALID_FS`; the record's "on a volume marked valid" qualifier is not in the code) then step 4 clears inode 7 if it still has pointers. EXT4-GRD-GROUP-039 and CONVERT-946 `traced`.
RESIZE-004 (reserved blocks repeated in backup groups): the layout is established by `ext2fs_reserve_super_and_bgd` (`old_desc_blocks = desc_blocks + s_reserved_gdt_blocks` without `meta_bg`, `s_first_meta_bg` with it; alloc_sb.c:54-58) for `mark_table_blocks`. RESIZE-958/003/937: §5.4, §9.
RESIZE-003 (no feature, 0 reserved): steps 2 and 4 pass.

## 8. MMP (moment: after the first open, before the journal check; and again at the reopen)

`ext2fs_mmp_read` (mmp.c:44-124), in order: (a) `mmp_blk <= s_first_data_block` or `mmp_blk >= blocks_count` -> `MMP_BAD_BLOCK` (note `<=`: the first data block is refused; `blocks_count - 1` accepted); (b) opens its own fd (`O_DIRECT` unless a regular file; failure `MMP_OPEN_DIRECT`), seeks, reads `blocksize` bytes (`SHORT_READ`);
(c) `metadata_csum` and not `IGNORE_CSUM_ERRORS` and crc32c(`csum_seed`, first 1020 bytes = offset of `mmp_checksum`) != the LE32 at 1020 -> remembered as `MMP_CSUM_INVALID`; (d) `mmp_magic != 0x004D4D50` -> `MMP_MAGIC_INVALID`, **replacing** (c). The block is copied to the caller's buffer in cases (c) and (d). Without `metadata_csum` the checksum is not verified (csum.c:50-60).
Sequence constants: CLEAN `0xFF4D4D50`, FSCK `0xE24D4D50`, MAX `0xE24D4D4F` (ext2_fs.h:1158-1161). `mmp_check_interval` is 16 bit (ext2_fs.h:1170).

### 8.1 `e2fsck_check_mmp` (unix.c:1223-1311), first open with `SKIP_MMP`, also in -n

| Read result / seq | Result | Behaviour | -n |
|---|---|---|---|
| `MMP_BAD_BLOCK` | `PR_0_MMP_INVALID_BLK` (`PROMPT_CLEAR`, `PREEN_OK`) | fix: `s_mmp_block = 0`, dirty, return 0 | answer 0: `fatal_error` exit 8 |
| `MMP_MAGIC_INVALID` | `PR_0_MMP_INVALID_MAGIC` (`PROMPT_FIX`, `PREEN_OK|NO_OK`) | fix: `ext2fs_mmp_clear` (rewrites a clean block: magic, seq CLEAN, hostname, device name, `mmp_check_interval = max(s_mmp_update_interval, 5)`, checksum if `metadata_csum`); return 0 | exit 8 |
| `MMP_CSUM_INVALID` (magic ok) | `PR_0_MMP_CSUM_INVALID` (same flags) | same fix | exit 8 |
| seq `== FSCK` | none | `com_err(... "while checking MMP block")` + `dump_mmp_msg` + hint `tune2fs -f -E clear_mmp`; `fatal_error` exit 8 in every mode | same |
| seq `> MAX` and not CLEAN/FSCK | none | `EXT2_ET_MMP_UNKNOWN_SEQ`, same message path, exit 8 | same |
| seq `<= MAX` (a running sequence, including exactly `MAX`) | none | accepted here; if `wait_time = 2 * interval + 1 > 20` or -v prints "MMP interval is %u seconds and total wait time is %u seconds. Please wait..." (value printed is `wait_time * 2`; no sleep here) | same |
| other errors (`OPEN_DIRECT`, short read, seek) | none | `com_err "while reading MMP block"`; exit 8 | same |

`interval = max(s_mmp_update_interval, 5)`; if the block's `mmp_check_interval` is larger it is used instead (no upper clamp, no test of `s_mmp_update_interval` against 300; it is a 16-bit field): unix.c:1244-1255.
A successful check closes the fs and **restarts** with `SKIP_MMP` cleared (unix.c:1758-1763).

### 8.2 `ext2fs_mmp_start` at the reopen (RW or EXCLUSIVE only; not in -n), mmp.c:296-391

| Seq in block | Behaviour |
|---|---|
| CLEAN | write a new random seq (`<= MAX`) with hostname and device name, **sleep `min(2c+1, c+60)` s**, re-read, seq changed -> `MMP_FAILED`; else set seq FSCK and write |
| FSCK | `MMP_FSCK_ON` |
| `> FSCK` | `MMP_UNKNOWN_SEQ` |
| `<= MAX` | **sleep `min(2c+1, c+60)`**, re-read; changed -> `MMP_FAILED`; unchanged -> same as CLEAN (a second sleep follows) |

`c = max(s_mmp_update_interval, 5)` raised to the block's `mmp_check_interval` if larger. So a clean MMP block costs one wait and a running one two (c = 5: 11 s each; c = 600: 660 s each; interval 0: floor 5). Errors from `ext2fs_mmp_start` make `ext2fs_open2` fail (`SKIP_MMP` set, `ext2fs_mmp_stop`, free): `main`'s `failure:` path (§2) -> `PR_0_SB_CORRUPT` text + `fatal_error` exit 8.
During the run: `e2fsck_mmp_update` every 4 groups of inodes in pass 1 and at pass starts; the block changed by someone else -> `MMP_CHANGE_ABORT` -> `fatal_error` (pass1.c:1429-1431; mmp.c:446-485). At close/abort: `ext2fs_mmp_stop` rewrites seq CLEAN (closefs.c:514; util.c:59) unless `SKIP_MMP`/RO.
Pass 1 marks `s_mmp_block` in the found-map only when `s_first_data_block < s_mmp_block < blocks_count` (pass1.c:1419-1423); the on-disk bitmap bit then compares in pass 5.

### 8.3 Record-specific results (v1.47.4)

| Record | Result |
|---|---|
| MMP-838 (`s_mmp_block = 0`) | `mmp_blk (0) <= s_first_data_block` for every geometry -> `MMP_BAD_BLOCK` -> `PR_0_MMP_INVALID_BLK` (yes in -y/-p): sets 0 again, dirty, close flushes it, restart -> `ext2fs_open2` RW -> `ext2fs_mmp_start` -> `mmp_read(0)` -> `MMP_BAD_BLOCK` -> open fails -> `failure:` -> `PR_0_SB_CORRUPT` text, **exit 8 on every run; -n exits 8 at the first step**. The repair is offered on every run and never lets the run proceed (RW); the superblock is not changed by it. `traced` |
| INV-MMP-001 (block number) | `> = blocks_count` or `<= s_first_data_block` -> same chain; equal to `s_first_data_block` is refused by e2fsprogs (`<=`) |
| INV-MMP-002 (magic) | `PR_0_MMP_INVALID_MAGIC`: block rewritten clean (previous content lost: `fix-no-loss` for the filesystem; the MMP block holds no file data) |
| INV-MMP-003 (checksum) | only with `metadata_csum`; `PR_0_MMP_CSUM_INVALID`, block rewritten clean |
| INV-MMP-004 (seq) | `> MAX` not CLEAN/FSCK: `UNKNOWN_SEQ` abort (`EXT2_ET_MMP_UNKNOWN_SEQ`, via `com_err`, no PR_ code) |
| INV-MMP-007 (block in use in bitmap) | pass 1 marks it (when in range, above); pass 5 compares: bit clear -> `PR_5_BLOCK_USED` (`" +%b"`, `PROMPT_NONE`, latch `PR_LATCH_BBITMAP`); latch end question `PR_5_BLOCK_BITMAP_END` (`PROMPT_FIX`, `PREEN_OK`) decides; yes: the on-disk block bitmap is replaced by the found map (13.4). No inode-claim test of the MMP block in the files read |
| MMP-015 (seq FSCK) | `EXT2_ET_MMP_FSCK_ON` at unix.c:1259-1260, exit 8 in all modes |
| MMP-014/010 (running sequence, also after remount ro) | accepted by the first check; RW: waits (two sleeps) then proceeds if unchanged; `mmp_nodename` and `mmp_time` are never compared (written at mmp.c:215,357; the print helper `dump_mmp_msg` not read) |
| MMP-001/011/012/013/017/019/4001/4002 | block content other than seq, magic, checksum, check_interval is not interpreted by the code read; `mmp_bdevname`/`mmp_nodename` are bounded copies on write only (`strncpy`, `gethostname`: mmp.c:215-220,357-362). MMP-019: with the feature clear nothing reads the block (unix.c:1753, openfs.c:516, pass1.c:1419) |
| MMP-004/005/007/801/802/3800/4120/009 | interval rules above; no value of `s_mmp_update_interval` is rejected (0 -> 5; > 300 and up to 65535 accepted) |
| MMP-016/4000 (1024-byte struct) | checksum offset 1020 of the struct regardless of blocksize; with blocksize > 1024 the bytes after 1024 are read into the buffer but never covered by the checksum; writes cover `sizeof(struct mmp_struct)` only (mmp.c:151) |
| MMP-7100 (non-zero pads) | with `metadata_csum` pads are inside the checksummed 1020 bytes: stale checksum -> `PR_0_MMP_CSUM_INVALID`; recomputed checksum -> accepted; without `metadata_csum` ignored |
| MMP-4004 | no `metadata_csum`: `mmp_checksum` never verified or written (csum.c:50-72) |
| MMP-3050/4003 | `blocks_count - 1` accepted by the range test; seq `MAX` handled as running (not unknown) |

## 9. State, skip decision, counters, final write

### 9.1 `check_if_skip` (unix.c:342-486), after `check_super_block`

Order: `PROBLEMS_FIXED` -> return (check runs) | `-f`, `-b badblocks`, `-c` -> return | `journal_only` -> skip | `orphan_file && orphan_present` -> return (check runs) | else reason chain:
(1) `s_state & ERROR_FS` or fs unmarked valid by `check_super_block` -> " contains a file system with errors"; (2) `!(s_state & VALID_FS)` -> " was not cleanly unmounted"; (3) `check_backup_super_block` (§6.2) -> " primary superblock features different from backup";
(4) `s_max_mnt_count > 0` (signed 16: 0xFFFF is -1, 0 never) and `s_mnt_count >= max` -> " has been mounted %u times without being checked" (deferred on battery if `< 2 * max`); (5) `s_checkinterval != 0` and not broken clock: `ctx->now < lastcheck` (after subtracting the fudge) -> "last checked time in the future"; `now - lastcheck >= interval` -> "has gone %u days...".
A reason prints "<dev> <reason>, check forced." and the passes run. No reason: the superblock totals may be refreshed from the descriptor sums (`PR_0_FREE_INODE_COUNT`/`FREE_BLOCK_COUNT`, `PROMPT_NONE`, skipped with -n), "clean, N/M files, ..." printed, `ext2fs_close_free` (flushes if dirty) and **`exit(0)`**: no pass runs, the final state write of 9.3 is **not** done.
Therefore without `-f`: a volume with `s_state == VALID_FS` or `VALID_FS | undefined bits` (including `ORPHAN_FS` 0x4, FC_REPLAY 0x20, bits 0x8/0x10/0x40..) and no other reason is "clean" and its `s_state` is untouched (STATE-016, SB-6206, SB-017): `traced`. Stale group counts or bitmaps (BG-1024, STATE-004) are not examined either; only orphan release (§10, which runs before) and the dirty superblock changes are written.
`s_lastcheck`/times use `ext2fs_get_tstamp` = `(hi << 32) | lo` with all 8 bits of the hi byte on read (ext2fs.h:645-652), but `ext2fs_set_tstamp` stores only `& 3` of the high part (ext2fs.h:635-644): SB-046 read side `traced`.

### 9.2 Counters (SB-033/035/036/038, SB-1139, STATE-664)

Only the tests (4) and (5) above, the display ("check in N mounts" when <= 5 left), and `s_mnt_count = 0` after a completed RW full check (unix.c:2091). `s_max_mnt_count == -1` or `0` and `s_checkinterval == 0`: no reason from either (SB-033, SB-1139). `s_mnt_count` 65535 with a positive max: reason (4). e2fsck never changes `s_max_mnt_count` or `s_checkinterval`.

### 9.3 Times (SB-040/041/046/664)

`check_super_block`: if (`-f` or `s_checkinterval != 0`) and not `broken_system_clock` and clock sane: `s_mtime > now` -> `PR_0_FUTURE_SB_LAST_MOUNT` (`PROMPT_FIX`, `PREEN_OK|NO_OK`) or, when `<= now + fudge` (86400), `PR_0_FUTURE_SB_LAST_MOUNT_FUDGED` (`PROMPT_NONE`, `PREEN_OK|NO_OK`); fix sets the time to now. `s_wtime` the same (`LAST_WRITE`). With -n nothing changes (answers 0, `NO_OK` keeps the fs valid). Times
with a non-zero hi byte are compared as 40-bit values, so SB-046 values above now are "future": super.c:1332-1359. `s_mkfs_time` and `s_wtime`/`s_mtime` are used by pass 1 only to decide whether `i_dtime` values might be times (pass1.c:1411-1417). Past-form SB-664 (hi byte zero): reads as the low 32 bits (a time in 1970-2106): no special handling. Final write sets `s_lastcheck = now` unless the clock is insane.

### 9.4 `s_state` (STATE-003/005/016/012/650/683, SB-6206, SB-017)

Bits read by e2fsck: `ERROR_FS` 0x2 and `VALID_FS` 0x1 (`traced (search)` e2fsck/*.c: unix.c:381-385,2082-2088,2145-2162; super.c:805,1222,1298,1430; journal.c:246,1596,1619,1719-1736,1872; util.c:363). `EXT3_ORPHAN_FS` 0x4 appears nowhere in e2fsck or the library files searched; FC_REPLAY 0x20 is set by e2fsck itself during fast-commit replay and restored (journal.c:887-895,953); unknown bits are carried.
Final write (RW, not signal/restart; **only when the check ran**): `if valid: s_state = VALID_FS` (drops ERROR_FS, ORPHAN_FS and every other bit; `FSCK_NONDESTRUCT` if VALID was clear) `else s_state &= ~VALID_FS`; `s_lastcheck`; `s_mnt_count = 0`; zero bytes `s_error_count`..before `s_mount_opts` (offsets 404..511 per the record: `EXT4_S_ERR_START/END/LEN`, ext2_fs.h:743,755,781; the `_hi` and errcode bytes at 632-635 lie outside); `ext2fs_set_gdt_csum`; dirty (unix.c:2074-2097).
So `s_state` becomes VALID alone on every completed run that ends valid, whether or not a problem was found; that includes clearing `ORPHAN_FS` and undefined bits, as a side effect, not a repair. Invalid end state: ERROR_FS bit untouched, VALID cleared, exit 4.
STATE-003 (VALID clear): `check_if_skip` reason (2) -> check runs, no problem code; `s_state = VALID_FS` at the end if still valid. Offline `resize2fs` is out of scope here (inputs cite resize/main.c:442-463, `unobserved`).
STATE-005 (ERROR_FS): reason (1); `release_orphan_inodes` skips the list and orphan file (§10); with -p the check runs (ERROR_FS is a reason, not a problem). STATE-012/650/683 (offline resize/tune2fs -I interrupted): with ERROR_FS the check is forced; without it (STATE-650) and `s_state == VALID_FS`, a plain run is "clean" and skips; with -f the damage would be found by passes 1-5 (not traced here). STATE-683 additionally: old `s_inode_size` with new-stride tables is read with the old stride (`unobserved` result).
SB-017 (`FC_REPLAY|ERROR_FS` on disk): nothing reads FC_REPLAY on open; ERROR_FS is a reason; the final write replaces `s_state` by VALID.

### 9.5 Error-record fields (STATE-006/008/010/011/668/670, SB-081/085)

Never read by checks (`traced (search)`: `s_first_error*`, `s_last_error*`, `s_error_count` appear only in the final `memset`). ERROR_FS set with no record (STATE-011) is just ERROR_FS. `s_error_count != 0` with `ERROR_FS` clear (STATE-670): not a skip reason; the next completed full check zeroes 404..511 (SB-085, STATE-668: the hi/errcode bytes survive).
e2fsck itself writes `ERROR_FS` into `s_state` on `preenhalt` (util.c:363) and when a journal error number is found (journal.c:1617-1623).

### 9.6 needs_recovery (STATE-001/002/004)

`needs_recovery` set: RW -> journal replay then `restart` (unix.c:1788-1824; `E2F_FLAG_RESTARTED` guards a second replay); **-n -> "Warning: skipping journal recovery because doing a read-only filesystem check." and the check proceeds on the unreplayed (stale) structures**. `needs_recovery` clear with no `orphan_present`: nothing. STATE-004: see §10 (orphan lists are released at `check_super_block` time, before the skip decision).

## 10. Orphans: list and file (moment: `check_super_block`, RW only; then end of run for the file)

`release_orphan_inodes` is called only when not -n (super.c:1297). In -n nothing of the list is read and nothing reported (a read-only run does not reach PR_0_ORPHAN_*).

| Step | Condition | Behaviour | Pointer |
|---|---|---|---|
| entry | `s_last_orphan == 0 && !orphan_present` -> nothing | | super.c:516-518 |
| head | `s_last_orphan = 0` unconditionally (win or lose), dirty. Pass 1 repeats it for any RW run (pass1.c:1372-1377) | | super.c:533-534 |
| error state | `s_state & ERROR_FS` -> release quota ctx, return 0: **list and orphan file left unprocessed**, head already cleared | STATE-015 | super.c:542-546 |
| bad head | `ino && (ino < EXT2_FIRST_INODE || ino > s_inodes_count)` | `PR_0_ORPHAN_ILLEGAL_HEAD_INODE` (`PROMPT_NONE`, message only), return 1 | super.c:548-552 |
| each member | read inode; `PR_0_ORPHAN_CLEAR_INODE` (`PROMPT_NONE`, "Truncating" if `i_links_count`, else "Clearing"); `next_ino = i_dtime`; if `next_ino && (next_ino < first_ino \|\| next_ino > s_inodes_count)` -> `PR_0_ORPHAN_ILLEGAL_INODE` (`PROMPT_NONE`), return 1 **before** the inode's blocks are released | | super.c:317-340 |
| release blocks | `ext2fs_inode_has_valid_blocks2` (dirs, regular files, non-fast symlinks; inline-data excluded) false -> only the xattr block step; else block iterate (depth-first): `blk == 0` skip; same cluster as the previous skip; `blk < s_first_data_block \|\| blk >= blocks_count` -> `PR_0_ORPHAN_ILLEGAL_BLOCK_NUM` (`PROMPT_NONE`), abort iteration; bit clear in the **loaded block bitmap** -> `PR_0_ORPHAN_ALREADY_CLEARED_BLOCK` (`PROMPT_NONE`), abort; else (truncate: only blocks from `ceil(i_size/blocksize)`, partial last block zeroed; empty indirect blocks removed) `ext2fs_block_alloc_stats2(-1)`. An abort returns 1 **without rewriting the inode** (blocks freed before the abort stay freed) | STATE-005, STATE-017 | super.c:82-263 |
| finish | links 0: `ext2fs_inode_alloc_stats2(-1)` (no test that the inode bitmap bit was set), `ext2fs_set_dtime`; links > 0: `i_dtime = 0`; write inode; continue with `next_ino` | STATE-002/003 (INV) | super.c:345-358 |
| loop end | any return 1 stops the whole walk (the rest of the chain stays) and `check_super_block` sets `s_state &= ~VALID_FS` (RW) so a full check follows | | super.c:559-562,1297-1300 |
| orphan file | after the list: `orphan_present && !orphan_file` -> `goto err_buf` (return 1); else `process_orphan_file` (requires `orphan_file` feature): inode read via `ext2fs_read_inode(s_orphan_file_inum)` whose failure test is `retval < 0` (an `errcode_t` error is positive, so a failed read is **not** noticed: `traced`, see leads); `i_size & (blocksize - 1)` -> `PR_0_ORPHAN_FILE_WRONG_SIZE` (`PROMPT_NONE`) return 1; block iterate with `BLOCK_FLAG_HOLE|DATA_ONLY`: a hole before `i_size/blocksize` -> `PR_0_ORPHAN_FILE_HOLE`; tail magic `!= 0x0b10ca04` -> `PR_0_ORPHAN_FILE_BAD_MAGIC`; `metadata_csum` and block checksum bad -> `PR_0_ORPHAN_FILE_BAD_CHECKSUM` (all `PROMPT_NONE`), abort recovery of the file (return 1). Valid block: each non-zero slot released like a list member, slots zeroed, checksum updated, block written. All blocks done: `orphan_present` cleared | | super.c:440-503,373-438 |
| duplicates | no duplicate test: a member released twice: links 0 -> after the first release `i_dtime` holds a time, which the second visit reads as `next_ino` and (if `> s_inodes_count`) reports `PR_0_ORPHAN_ILLEGAL_INODE` and stops (INV-STATE-2000/2002); links > 0 -> dtime 0 after the first truncate, so a cycle among truncated members ends without report after one extra visit. The value written by `ext2fs_set_dtime` was not read: `unobserved` | |

End of run (unix.c:1975-2037, only after passes ran without abort):
- `orphan_file` without `has_journal` -> `PR_6_ORPHAN_FILE_WITHOUT_JOURNAL` (`PROMPT_CLEAR`, `PREEN_OK`): truncate file, clear feature.
- `check_init_orphan_file` (super.c:650-712): builds an expected clean block (zero slots, magic, checksum with the block number) and compares each block; size not a block multiple -> `PR_6_ORPHAN_FILE_WRONG_SIZE` (`PROMPT_NONE`) ret 1; hole -> `PR_6_ORPHAN_FILE_HOLE` ret 1; first differing block -> `PR_6_ORPHAN_BLOCK_DIRTY` (`PROMPT_CLEAR`, `PREEN_OK`), after yes all blocks are rewritten clean (ret 2); no -> ret 1 (abort of the walk).
  `ret == 2` or (`ret == 0 && orphan_present` and `PR_6_ORPHAN_PRESENT_CLEAN_FILE` (`PROMPT_CLEAR`, `PREEN_OK|NO_OK|PREEN_NOMSG`)) -> clear `orphan_present`. `ret == 1` and `PR_6_ORPHAN_FILE_CORRUPTED` (`PROMPT_RECREATE`, `PREEN_OK`): truncate and recreate the orphan file (default size `ext2fs_default_orphan_file_blocks`), data in the old file lost; with `invalid_bitmaps`: `PR_6_ORPHAN_FILE_BITMAP_INVALID` message, not recreated.
- no `orphan_file` but `orphan_present` -> `PR_6_ORPHAN_PRESENT_NO_FILE` (`PROMPT_CLEAR`, `PREEN_OK`): clear the bit (also reached from `release_orphan_inodes` returning 1, which already cleared VALID_FS).
Pass 1 reserved inode `s_orphan_file_inum` (pass1.c:1853-1878): feature on: mode not regular -> `PR_1_ORPHAN_FILE_BAD_MODE` (`PROMPT_CLEAR`, `PREEN_OK`): `i_mode = S_IFREG` only; then `check_blocks`; **no test of link count, of the inode number range or of `s_orphan_file_inum == 0`**; feature off: `i_links_count || i_blocks || i_block[0]` ->
`PR_1_ORPHAN_FILE_NOT_CLEAR` (`PROMPT_CLEAR`, `PREEN_OK`): the inode is zeroed (its blocks lose their owner and are freed in pass 5: data discarded). pass4.c:213 and pass2.c:1461,1950 exempt that inode number from the unattached/directory-entry tests.

Records: INV-STATE-001 (head and chain pointer range) and INV-STATE-2000 report only; **the head is zeroed whether or not the head is valid**, then VALID_FS is cleared for a later full check. INV-STATE-002, -003, -008: no code tests them (`traced`: no bitmap test in `release_orphan_inode`; no mode test beyond `has_valid_blocks2`; no link-count test on the orphan-file inode).
INV-STATE-009/011/2003/8160/014/006/007: as in the table (`PR_6_*` after `PR_0_*` when `orphan_present` led to the early walk). INV-STATE-2003 (slots non-zero, `orphan_present` clear): the early walk does not run (needs the bit or a list head); `check_init_orphan_file` compares the whole block, so any non-zero slot -> `PR_6_ORPHAN_BLOCK_DIRTY` (data = entries discarded).
`ext2fs_block_iterate3` behaviour for holes and for extent-mapped orphan files (BLOCK_FLAG_HOLE handling, range checks of extent blocks) is in `lib/ext2fs/block.c`, not read: `unobserved`.

## 11. Journal fields at superblock level (moment: before `check_super_block`; then `e2fsck_move_ext3_journal` inside it)

| Case | Path | Outcome | Pointer |
|---|---|---|---|
| no `has_journal`, no recover, `s_journal_inum == 0`, `s_journal_dev == 0`, null journal uuid | `e2fsck_check_ext3_journal` returns 0 | nothing: CONVERT-020 (inode 8 zeroed, still allocated: pass 1 inode 8 branch with `s_journal_inum != 8` requires `i_links_count`, `i_blocks`, `i_block[0]` zero else `PR_1_JOURNAL_INODE_NOT_CLEAR`; both agree here), CONVERT-316 (leftover `s_jnl_blocks`/`s_jnl_backup_type`: no code reads them in this state) | journal.c:1513-1517; pass1.c:1800-1825 |
| `needs_recovery` set, no `has_journal`, `s_journal_inum == 0` (CONVERT-956) | `e2fsck_get_journal`: `!s_journal_inum` -> `BAD_INODE_NUM` -> `e2fsck_journal_fix_bad_inode`: `has_journal`/`s_journal_inum` both false, so the `recover` branch: `PR_0_JOURNAL_RECOVER_SET` (`PROMPT_CLEAR`, `PREEN_OK`): yes -> `e2fsck_clear_recover(ctx, 1)` clears the flag **and `VALID_FS`** (full check follows), return 0; no (-n) -> `EXT2_ET_UNSUPP_FEATURE` returned -> `main`: `com_err "while checking journal"`, `fatal_error("Cannot proceed with file system check")`, **exit 8** | journal.c:1006-1011,1228-1258; unix.c:1773-1782 |
| journal in a visible regular file (CONVERT-023) | journal found via `s_journal_inum`; later `e2fsck_move_ext3_journal` (`check_super_block`): return if -n, `s_journal_inum == 0` or no `has_journal`; read inode; if `s_jnl_backup_type == 0` or (type is BLOCKS and `i_block` differs from `s_jnl_blocks`): `PR_0_BACKUP_JNL` (`PROMPT_NONE`) copies `i_block`, `i_size_high`, `i_size`, sets type `EXT3_JNL_BACKUP_BLOCKS` (**this writes `s_jnl_blocks`**); return if already inode 8; return unless `i_links_count == 1`; return if mounted/unknown; name must be one of `.journal`, `journal`, `.journal.dat`, `journal.dat` in the root directory with that inode; read bitmaps; `PR_0_MOVE_JOURNAL` (`PROMPT_NONE`): unlink the name, copy the inode to inode 8, `s_journal_inum = 8`, mark old inode dead (`i_links_count = 0`, dtime), free it in the inode bitmap and counts, backups rewritten. Errors: `PR_0_ERR_MOVE_JOURNAL` and `VALID_FS` cleared | journal.c:1756-1874; super.c:1366 |
| `has_journal` clear but a journal inode present with `s_journal_inum` set | `e2fsck_check_ext3_journal` loads it; `PR_0_JOURNAL_HAS_JOURNAL` (`PROMPT_CLEAR`, `PREEN_OK`): yes clears the journal fields (and `VALID_FS` when `recover` or inum < first_ino), no sets `has_journal` again (RW) | journal.c:1554-1578 |
| external journal hint (SB-902) | `has_journal` and non-null `s_journal_uuid`: blkid lookup by UUID, `stat`; if `st_rdev != s_journal_dev` -> `PR_0_EXTERNAL_JOURNAL_HINT` (`PROMPT_FIX`, `PREEN_OK`) stores the raw `st_rdev`; no decode of major/minor in e2fsck. Whether blkid finds the device is runtime: `unobserved` | journal.c:1881-1913 |

Journal superblock and replay details (jbd2 checks, `PR_0_JOURNAL_*` beyond these) belong to the journal trace, not this one.

## 12. Superblock and descriptor fields read without a check (or not read), v1.47.4

`traced (search)` = Grep over `e2fsck/*.c` (and `lib/ext2fs/{openfs,closefs,initialize,csum,blknum}.c` where noted); no hit other than those listed.

| Field | Where used | Check | Records |
|---|---|---|---|
| `s_errors` | not used (only `initialize.c:183` default, `swapfs.c:46`) | none | SB-018, SB-021 |
| `s_volume_name`, `s_last_mounted` | `s_volume_name` copied (bounded by `sizeof`) to the display name with whitespace/':' replaced by '_' (unix.c:1724-1732) and printed with `EXT2_LEN_STR` (1744-1746); `s_last_mounted` unused | none | SB-022..024, 029..031, 4000 |
| `s_default_mount_opts`, `s_mount_opts` | unused | none | EXT4-VAL-SUPER-010, 060, 061, 062, INV-SUPERBLOCK-013 |
| `s_flags` | hash bits (4.11), test_fs (4.10); other bits unused | none | SB-805, 1009, 064 |
| `s_r_blocks_count`, `s_def_resuid/gid` | reserved count tested (#9); resuid/gid unused | only #9 | SB-065/067/068/069 |
| `s_min_extra_isize`, `s_want_extra_isize` | 4.6 | as 4.6 | EXT4-VAL-SUPER-019..076, GEOM-046 |
| `s_kbytes_written` | adjusted at journal replay and close | none | SB-078 |
| `s_raid_stride`, `s_raid_stripe_width` | `fs->stride` only (openfs.c:495) | none | SB-094 |
| `s_block_group_nr` | never read | none | SB-086/087 |
| `s_algorithm_usage_bitmap`, `s_prealloc_blocks`, `s_minor_rev_level`, `s_lpf_ino`, `s_snapshot_*`, `s_encryption_level`, `s_reserved*` | no reference found | none | SB-805 |
| `s_prealloc_dir_blocks` | pass 1 `check_blocks`: number of blocks a directory may have beyond `i_size` before `bad_size 2` (pass1.c:3645-3648, lines not read in full) | none at superblock level | SB-986 |
| `s_def_hash_version` | rehash only (4.11) | none | SB-1145 |
| `s_log_groups_per_flex` | open row 9; relocation sizing | `> 31` | BG-997 |
| `s_first_meta_bg` | §5.2 | `>` desc_blocks | EXT4-VAL-GROUP-006/989 |
| `s_overhead_clusters` (GEOM-010) | **not read** in e2fsck or openfs/closefs/csum/blknum (`traced (search)`) | none | GEOM-010, BG-922 |
| `s_backup_bgs` | §5.3 | none | BG-003/004/6208, SB-1055 |
| `s_checksum_seed`, `s_checksum_type` | seed used if `csum_seed`; type tested at open row 2 | row 2 | CSUM (other trace) |
| `s_creator_os` | 4.8 | none at sb level | SB-007/008/010 |
| `s_mkfs_time`, `s_lastcheck`, `s_mtime`, `s_wtime` | 9.1, 9.3, pass1 low-dtime | 9.3 | SB-040/041/046/664 |
| `s_state` | 9.4 | | STATE-*, SB-017/6206 |
| error fields | 9.5 | | STATE-006..011/668/670 |
| bg `bg_exclude_bitmap`, reserved, padding, undefined `bg_flags` bits | 5.1/5.5 | none | BG-801/984/6205 |
| `INODE_ZEROED` flag | not consulted in the files read | none | BG-017/018, CONVERT-015 |
| `s_encoding`, `s_encoding_flags` | casefold only | unix.c:1853 | SB-3100 |
| `s_jnl_*`, `s_journal_*` | §11 | | CONVERT-020/316 |

## 13. Problems from later passes that the inputs name

### 13.1 EXT4-VAL-HTREE-001 (INDEX_FL without `dir_index`)
pass 1 `handle_htree`: `!ext2fs_has_feature_dir_index` and `fix_problem(PR_1_HTREE_SET)` (`PROMPT_CLEAR_HTREE`, `PREEN_OK`) -> returns 1 (pass1.c:2781-2785). That the caller clears `EXT2_INDEX_FL` and marks the directory for pass 2 is `unobserved` (caller not read); entries are not removed by this problem.

### 13.2 CONVERT-944 (filetype byte without `filetype`)
pass 2 `check_filetype`: feature clear: `filetype == 0` or not fixed -> return 0; else byte set to `EXT2_FT_UNKNOWN`, return 1 (`PR_2_CLEAR_FILETYPE` `PROMPT_CLEAR`, `PREEN_OK`): pass2.c:592-607; problem.c:1686-1688. The pass-2 caller and the 16-bit `name_len` interpretation are `unobserved` (not read). "Since v1.41.0" `unobserved`.

### 13.3 CONVERT-952 (htree limit)
`PR_2_HTREE_BAD_LIMIT` (`PROMPT_CLEAR_HTREE`, `PREEN_OK`, problem.c:1756-1758); the pass-2 test was not read: `unobserved`.

### 13.4 Pass 5 (BG-1024, CONVERT-945, INV-CONVERT-002, INV-LAYOUT-027/028, INV-MMP-007)
- Block bitmap (pass5.c:309-559): per cluster compares the found map with the on-disk map: on-disk clear/used -> `PR_5_BLOCK_USED`, on-disk set/unused -> `PR_5_BLOCK_UNUSED` (both `PROMPT_NONE`, latch `PR_LATCH_BBITMAP`, `PREEN_OK|PREEN_NOMSG`; runs merged into `PR_5_BLOCK_RANGE_*`); a used block missing in a `BLOCK_UNINIT` group also asks `PR_5_BLOCK_UNINIT` (`PROMPT_FIX`, `PREEN_OK`) and clears the flag on yes.
  The latch end `PR_5_BLOCK_BITMAP_END` (`PROMPT_FIX`, `PREEN_OK|PREEN_NOMSG`) returns the answer: yes -> the on-disk map is replaced by the found map, padding set, counts redone; no -> `ext2fs_unmark_valid`. -n: answer no (exit 4). Header `PR_5_BLOCK_BITMAP_HEADER` is `PROMPT_NONE`.
- Counts: `PR_5_FREE_BLOCK_COUNT_GROUP`, `PR_5_FREE_INODE_COUNT_GROUP`, `PR_5_FREE_DIR_COUNT_GROUP` (`PROMPT_FIX`, `PREEN_OK|PREEN_NOMSG`): rewrite the descriptor field; totals `PR_5_FREE_BLOCK_COUNT`, `PR_5_FREE_INODE_COUNT` (`PREEN_OK|NO_OK|PREEN_NOMSG`): rewrite the superblock; "no": group counts unmark valid, totals do not (pass5.c:530-554,796-830). Pass 5 does not run when `check_if_skip` skipped (9.1): **stale counts on a volume that looks clean are not detected without -f**.
- Inode bitmap (pass5.c:561-834): `INODE_UNINIT` groups are skipped (`skip_group`) when the csum feature is on; an inode in use but not in the bitmap inside such a group -> `PR_5_INODE_UNINIT` (`PROMPT_FIX`, `PREEN_OK`), clears the flag. `PR_5_INODE_BITMAP_END` as above.
- Pass 2 directory entry naming an inode in an `INODE_UNINIT` group (pass2.c:1551-1578; enclosing condition before line 1548 not read): `PR_2_INOREF_BG_INO_UNINIT` (`PROMPT_FIX`, `PREEN_OK`) clears the flag and restarts later; no -> unmark valid; entry beyond `bg_itable_unused` -> `PR_2_INOREF_IN_UNUSED` (same handling, sets `bg_itable_unused = 0`).
- CONVERT-945: expected map reserves backups only per `bg_has_super` (5.3); extra on-disk backup blocks marked in the on-disk bitmap -> `PR_5_BLOCK_UNUSED`, fixed through the latch; `VALID_FS` clear (set by tune2fs) means the check runs. The kernel part of the record is outside this trace.

### 13.5 Bad blocks inode (GEOM-8200, INV-LAYOUT-035, SPECIAL-001/002)
`process_bad_block` (pass1.c:3995-4152) runs for the blocks of inode 1 (pass1.c:1725-1757, not read in full) after `mark_table_blocks`: a listed block not yet in the found map is simply marked (`fs_badblocks_count++`); a block already claimed by metadata:
primary superblock (group 0, `blk == s_first_data_block`) -> `PR_1_BAD_PRIMARY_SUPERBLOCK` -> `PR_1_BAD_PRIMARY_BLOCK` -> `PR_1_BAD_PRIMARY_BLOCK_PROMPT` (`PROMPT_CLEAR`, `PREEN_NOMSG`, so -p halts): yes removes the block from the list; primary descriptor block (`first_block < blk <= first_block + desc_blocks`, group 0) -> same chain with `PR_1_BAD_PRIMARY_GROUP_DESCRIPTOR`;
a backup superblock (group >= 1) -> `PR_1_BAD_SUPERBLOCK`, a backup descriptor copy -> `PR_1_BAD_GROUP_DESCRIPTORS` (both `PROMPT_NONE`, `PREEN_OK|PREEN_NOMSG`): message only, return 0, nothing changed (GEOM-8200 `traced`); block bitmap -> `PR_1_BB_BAD_BLOCK` (`PROMPT_RELOCATE`, flags 0), inode bitmap -> `PR_1_IB_BAD_BLOCK`: `invalid_*_flag`, relocated by `handle_fs_bad_blocks`; inside an inode table: no message (inode scan copes).
The record INV-LAYOUT-035 names only `PR_1_BB_BAD_BLOCK`; the other branches above exist (`traced`). Reserved inode 1 itself: pass 1 reserved-inode branch (pass1.c:1879-1905): mode must be 0 for inodes other than 2, 5, 7, 8..: `PR_1_RESERVED_BAD_MODE` (`PROMPT_CLEAR`, `PREEN_OK`) sets `i_mode = 0`; inode 5 (boot loader, EXT4-VAL-INODE-028): only a directory mode is refused; inode 7: non-zero mode must be regular; inode 6-10 as listed in the same branch.
SPECIAL-003 (root): pass1.c:1770-1799 (root not a directory `PR_1_ROOT_NO_DIR`; `dtime` set with links -> `PR_1_ROOT_DTIME`): ownership and mode 0755 are not tested in the lines read.

### 13.6 Cluster alignment (EXT4-GRD-GROUP-035)
pass1.c:3949-3964 (block map) and 3272-3283 (extents): a block that shares a cluster with the previous block but whose offset in the cluster differs from the logical offset: `PR_1_MISALIGNED_CLUSTER` (`PROMPT_NONE`, "Will fix in pass 1B") and the block is marked used **twice** so it appears as a duplicate; pass 1B/1C/1D handling (clone prompts) was not read: `unobserved` for the final result.

## 14. Index: record ID -> section

Sections: covered records name the section that settles the checker result. `not covered` states why.

| Section | Record IDs |
|---|---|
| §5.3 | EXT4-BG-001, EXT4-BG-001, EXT4-BG-001, EXT4-BG-001, EXT4-BG-001, EXT4-SB-053 |
| §5.2 | EXT4-INV-LAYOUT-014, EXT4-VAL-GROUP-005, EXT4-VAL-GROUP-006, EXT4-VAL-GROUP-007, EXT4-VAL-GROUP-005, EXT4-VAL-GROUP-005, EXT4-VAL-GROUP-010, EXT4-VAL-GROUP-005, EXT4-VAL-GROUP-005, EXT4-VAL-GROUP-022, EXT4-VAL-GROUP-015 |
| §5.4 | EXT4-VAL-GROUP-008, EXT4-VAL-GROUP-002, EXT4-VAL-GROUP-002, EXT4-VAL-GROUP-002, EXT4-VAL-GROUP-002, EXT4-BIGALLOC-001, EXT4-VAL-GROUP-002, EXT4-VAL-GROUP-002, a removed case, a removed case, EXT4-BIGALLOC-001, EXT4-GRD-GROUP-035 |
| §5.5 | EXT4-ALLOC-001, EXT4-BG-033, EXT4-BG-020, EXT4-VAL-GROUP-009, a removed case, EXT4-CHK-GROUP-036, EXT4-INV-LAYOUT-020, EXT4-GRD-GROUP-037, EXT4-INV-LAYOUT-022, EXT4-INV-LAYOUT-025 |
| §5.6 | EXT4-ALLOC-009, EXT4-ALLOC-001, EXT4-ALLOC-001, EXT4-ALLOC-009, EXT4-ALLOC-001 |
| §5.1 | EXT4-VAL-GROUP-011, EXT4-VAL-GROUP-012, EXT4-VAL-GROUP-021, EXT4-GEOM-006, EXT4-GRD-GROUP-030 |
| §13.4, §9.1 | EXT4-ALLOC-013, a removed case, EXT4-INV-CONVERT-001, EXT4-INV-LAYOUT-023, EXT4-INV-LAYOUT-024, EXT4-INV-MMP-005 |
| §7 | EXT4-VAL-GROUP-005, EXT4-RESIZE-001, EXT4-RESIZE-001, EXT4-RESIZE-001, EXT4-RESIZE-001, EXT4-RESIZE-001, EXT4-RESIZE-001, EXT4-RESIZE-001, EXT4-RESIZE-001, EXT4-RESIZE-001, EXT4-RESIZE-001, EXT4-RESIZE-001, EXT4-INV-LAYOUT-010, EXT4-INV-LAYOUT-027, EXT4-INV-LAYOUT-028, EXT4-INV-LAYOUT-029 |
| §4.3 | EXT4-BG-028, EXT4-INV-LAYOUT-026 |
| §4.2 | EXT4-BIGALLOC-001, EXT4-VAL-GROUP-017, EXT4-VAL-GROUP-016, EXT4-VAL-GROUP-017, EXT4-VAL-GROUP-017, EXT4-GEOM-003, EXT4-VAL-GROUP-020, EXT4-VAL-GROUP-019, EXT4-VAL-GROUP-025, EXT4-GEOM-003, a removed case, EXT4-INV-LAYOUT-001, EXT4-INV-LAYOUT-002, EXT4-INV-LAYOUT-003, EXT4-GRD-GROUP-031, EXT4-GRD-GROUP-031, EXT4-GRD-GROUP-031, EXT4-INV-LAYOUT-008, EXT4-GRD-GROUP-033, EXT4-GRD-GROUP-031, EXT4-VAL-GROUP-038 |
| §3 | EXT4-BIGALLOC-001, EXT4-VAL-SUPER-010, EXT4-VAL-SUPER-010, EXT4-VAL-SUPER-011, EXT4-SB-053, EXT4-CHK-SUPER-022, EXT4-CHK-SUPER-022, EXT4-VAL-SUPER-011, EXT4-VAL-GROUP-034, EXT4-VAL-GROUP-034 |
| §4.1 | EXT4-VAL-GROUP-018, EXT4-VAL-GROUP-019, EXT4-VAL-GROUP-024, EXT4-SB-046, EXT4-SB-046, EXT4-INV-LAYOUT-011, EXT4-GRD-GROUP-033, EXT4-INV-SUPERBLOCK-007, EXT4-INV-SUPERBLOCK-011 |
| §4.4 | EXT4-SB-046, EXT4-VAL-SUPER-012, EXT4-VAL-SUPER-013, EXT4-VAL-SUPER-014 |
| §4.5 | EXT4-VAL-GROUP-023, EXT4-DMG-GROUP-032 |
| §4.6 | EXT4-GEOM-010, EXT4-VAL-INODE-014, EXT4-VAL-INODE-014, EXT4-VAL-INODE-013, EXT4-INV-SUPERBLOCK-006 |
| §4.7 | EXT4-SB-002, EXT4-VAL-SUPER-006, EXT4-SB-002, EXT4-VAL-SUPER-017, EXT4-CHK-SUPER-022, EXT4-GRD-GROUP-031 |
| §4.8 | a removed case, EXT4-VAL-SUPER-007, EXT4-CSUM-022, EXT4-VAL-SUPER-007 |
| §4.9 | EXT4-SB-013, EXT4-SB-014 |
| §4.10 | EXT4-SB-053 |
| §4.11 | EXT4-VAL-SUPER-015, EXT4-SB-062 |
| §1 | a removed case, EXT4-CHK-SUPER-021 (with §2) |
| §6 | EXT4-BG-001, EXT4-BG-001, EXT4-BG-001, EXT4-BG-001, EXT4-BG-001, EXT4-SB-056, EXT4-BG-001, a removed case, a removed case, EXT4-INV-SUPERBLOCK-010 |
| §8 | EXT4-MMP-001, a removed case, a removed case, a removed case, a removed case, EXT4-VAL-SUPER-003, a removed case, a removed case, a removed case, EXT4-VAL-SUPER-003, EXT4-VAL-SUPER-003, a removed case, a removed case, a removed case, a removed case, a removed case, a removed case, a removed case, a removed case, EXT4-VAL-SUPER-003, a removed case, a removed case, a removed case, EXT4-MMP-001, a removed case, a removed case, EXT4-VAL-SUPER-003, EXT4-INV-MMP-001, EXT4-INV-MMP-002, EXT4-INV-MMP-003, EXT4-INV-MMP-004 |
| §9.1, §9.2 | EXT4-SB-025, EXT4-SB-025, EXT4-SB-025, EXT4-SB-025, EXT4-SB-025, a removed case |
| §9.3 | a removed case, a removed case, a removed case, a removed case |
| §9.4 | EXT4-VAL-SUPER-020, EXT4-SB-053, a removed case, EXT4-VAL-SUPER-020, EXT4-STATE-006, EXT4-STATE-006, EXT4-VAL-SUPER-020, a removed case, a removed case, EXT4-VAL-GROUP-002 |
| §9.5 | a removed case, EXT4-STATE-006, EXT4-STATE-006, a removed case, a removed case, EXT4-STATE-006, a removed case, a removed case |
| §9.6, §10 | EXT4-VAL-JOURNAL-021, a removed case, EXT4-VAL-SUPER-004 |
| §10 | EXT4-INV-STATE-001, EXT4-INV-STATE-002, EXT4-INV-STATE-003, EXT4-INV-STATE-004, EXT4-INV-STATE-005, EXT4-INV-STATE-006, EXT4-INV-STATE-007, EXT4-INV-STATE-008, EXT4-INV-STATE-009, EXT4-INV-STATE-010, EXT4-INV-ALLOC-002, EXT4-INV-STATE-011, EXT4-INV-STATE-012, EXT4-INV-STATE-013, EXT4-INV-STATE-014 |
| §11 | EXT4-VAL-JOURNAL-002, EXT4-VAL-JOURNAL-042, a removed case, EXT4-VAL-SUPER-001, EXT4-VAL-JOURNAL-004 |
| §12 | EXT4-SB-025, EXT4-SB-025, EXT4-VAL-SUPER-008, EXT4-VAL-SUPER-009, EXT4-VAL-SUPER-008, a removed case, EXT4-VAL-SUPER-016, EXT4-VAL-SUPER-009, EXT4-SB-025, EXT4-SB-025, EXT4-SB-025, EXT4-SB-025, EXT4-SB-046, EXT4-STATE-006, EXT4-SB-046, EXT4-SB-053, EXT4-SB-053, EXT4-VAL-SUPER-016, EXT4-ALLOC-013, EXT4-INV-SUPERBLOCK-008 |
| §13.1 | EXT4-VAL-HTREE-002 (caller of `handle_htree` not read) |
| §13.2 | EXT4-VAL-DIR-001 (pass-2 caller not read) |
| §13.5 | EXT4-SPECIAL-002, EXT4-INV-LAYOUT-030, EXT4-SPECIAL-002, EXT4-SPECIAL-002, EXT4-VAL-INODE-028, a removed case, a removed case, a removed case |
| §13.6 | EXT4-INV-LAYOUT-017 |

`not covered` (the code read does not settle the checker result):

| Record | Why |
|---|---|
| EXT4-VAL-EXTENT-001 | per-inode `EXTENTS_FL` with the volume feature: pass 1 inode/extent handling not read (§3 shows only that `extents` is supported) |
| EXT4-VAL-HTREE-001 | the pass-2 `PR_2_HTREE_BAD_LIMIT` test was not read (only the problem table entry, §13.3) |
| EXT4-VAL-SUPER-002 | metadata_csum enable interrupted: inode, extent and dirent checksum handling in pass 1/2 not read |
| a removed case, a removed case | interrupted inode resize: old `s_inode_size` with mixed inode-table strides; pass 1 inode scan and the interpretation of those tables not read (§9.4 only says the state is VALID) |
| EXT4-VAL-EXTENT-009 | extent length 40000 stored in `ee_len`: extent parsing (`lib/ext2fs/extent.c`, pass 1 `scan_extent_node`) not read |
| a removed case | extent inode with former indirect blocks allocated and counted in `i_blocks`: pass 1 `check_blocks` (blocks accounting, `PR_1_BAD_I_BLOCKS`) not read; pass 5 only shows how unowned blocks are freed (§13.4) |
| EXT4-SPECIAL-002/002/003/005/006/007 | listed under §13.5 for the lines read; bad-block inode block-iteration setup (pass1.c:1725-1757), root ownership/mode, reserved inode checksum handling are not read: only the mode tests of pass1.c:1879-1905 and the problems above are traced |
| a removed case, a removed case | interrupted `tune2fs -I` / offline resize: only the state-bit consequences are traced (§9.4); what a forced check finds in the damaged tables is not read |

Counts: 271 input lines; each ID appears once above (a record may be listed in a second section in the text: BG-1024 §9.1; EXT4-GRD-GROUP-031 §1 row 9 and §2; EXT4-GRD-GROUP-030 §4.4).
