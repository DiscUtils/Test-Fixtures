# Reader trace: e2fsck, journal / fast commit / orphans / quota (e2fsprogs v1.47.4)

Paths are `e2fsprogs` v1.47.4 (`e2fsck/` and `lib/` as in the tree). `[T]` traced in the code, `[D]` documented (comment or
header only), `[U]` unobserved (the code read does not settle it). Line numbers are from the files as read. Function names in
backticks. `PR_*` = problem code (`e2fsck/problem.c`).

## 0. How e2fsck decides (applies to every section)

**fix_problem** (`problem.c:2514-2680`) [T]:
- `def_yn` = 1, but 0 when `-n` (`E2F_OPT_NO`), or flag `PR_NO_DEFAULT`, or `PR_PREEN_NO` under `-p` (2558-2563).
- `PROMPT_NONE`: no question, `answer = def_yn` (2626-2630): so a PROMPT_NONE repair happens under `-y` and `-p` and is **declined under `-n`**.
- Any other prompt: `ask()` (`util.c:285-300`): `-n` no, `-y` yes, `-p` = `def_yn`. A `no` clears the valid flag unless `PR_NO_OK` (2648-2649).
- `PR_FATAL` (2623-2624) -> `fatal_error()` (`util.c:49-85`, exit 8, no further checking). `PROMPT_ABORT` answered yes (2663-2664) -> `fatal_error`.
- `-p`: a problem without `PR_PREEN_OK` and prompt != NONE calls `preenhalt()` first (2620-2621; `util.c:352-368` prints "UNEXPECTED INCONSISTENCY", sets `EXT2_ERROR_FS`, exits `FSCK_UNCORRECTED`).
- `-n` sets `E2F_OPT_READONLY` (`unix.c:1024-1025`).
- Per-problem flags can be overridden by `e2fsck.conf` `[problems]` (`problem.c:2530-2556`): a switch [T], default none.

Run modes used below: **Y** = `-fy` (or `-y`), **P** = `-p`, **N** = `-n`. Unless a row says otherwise the outcome is for Y.

**Vocabulary map (conventions section 3).** `abort` = `PR_FATAL` / `PROMPT_ABORT` yes / `fatal_error` after `com_err` / `preenhalt`.
`fix-no-loss` = repair that drops no data. `fix-discards-data` = repair that drops log content, a file, or entries. `no-change` = nothing
printed, nothing written. `not-detected` = code reads the bytes and does not test them. `report-only` = message, no repair.

**Switches** [T]: `journal.c:39` `#undef USE_INODE_IO` (journal is read through `ext2fs_bmap2`, not the inode I/O manager);
`__KERNEL__` is not defined in e2fsck so `recovery.c` has no readahead and `jread` reads one block at a time; `WORDS_BIGENDIAN`
byte swaps only; `CONFIG_DEVELOPER_FEATURES` gates `E2F_OPT_CLEAR_UNINIT` (`pass1.c:3039-3043`, off in a default build) [D: build
config not in the sources]; `-E journal_only` (`unix.c:371-372`, `720-725`) makes `check_if_skip` skip the full check after journal work.

## 1. Order of events in one e2fsck run (`unix.c`)

| # | Where | What | Source |
|---|---|---|---|
| 1 | `main` | `e2fsck_check_ext3_journal` unless the fs is mounted or busy. Any error: `com_err "while checking journal for %s"` + `fatal_error("Cannot proceed with file system check")` = abort. | `unix.c:1773-1782` [T] |
| 2 | `main` | `needs_recovery` set: under N print "skipping journal recovery because doing a read-only filesystem check" and go on with the unreplayed fs. Else `e2fsck_run_ext3_journal`, then close and **restart from the top** (once; a second need aborts "unable to set superblock flags"). | `unix.c:1788-1824` [T] |
| 2a | return mapping | `EFSBADCRC` -> "Journal checksum error found in %s"; `EFSCORRUPTED` -> "Journal corrupted in %s"; any other nonzero -> `com_err "while recovering journal of %s"`. None of these has a PR code and none aborts: the run restarts. | `unix.c:1807-1822`; `jfs_user.h:297-301` (`EFSBADCRC` = `EXT2_ET_BAD_CRC`, `EFSCORRUPTED` = `EXT2_ET_FILESYSTEM_CORRUPTED`) [T] |
| 3 | `check_super_block` | in this order: `release_orphan_inodes` (not under N), `e2fsck_validate_quota_inodes`, `e2fsck_move_ext3_journal` (backup + move, not under N), `e2fsck_fix_ext3_journal_hint`, `e2fsck_hide_quota` (not under N) | `super.c:1297`, `1361-1381` [T] |
| 4 | `main` | quota feature set: `quota_init_context(&ctx->qctx, fs, 0)` (a dict per type whose `s_*_quota_inum` is nonzero **now**, after step 3) | `unix.c:1928-1936`; `mkquota.c:294-332` [T] |
| 5 | `e2fsck_run` | pass 1 reads inode 8, the quota inodes and the orphan file inode and builds quota usage (section 13) | `pass1.c:1800-1878`, `3598-3609` |
| 6 | `main` after the passes | recreate journal (flag `E2F_FLAG_JOURNAL_INODE`); orphan file check; quota compare and rewrite | `unix.c:1941-2059` [T] |

A journal replay without error does not by itself force a full check: `e2fsck_clear_recover(ctx, 0)` leaves `EXT2_VALID_FS`
alone (`journal.c:240-248`); a replay error clears it, so `check_if_skip` sees "contains a file system with errors"/"not cleanly
unmounted" (`unix.c:381-385`) and runs the full check. With `-f` the full check always runs (`unix.c:368`). "A full check follows"
in a record is true for Y with `-f`, or after a cleared valid flag [T].

## 2. Finding the journal (`e2fsck_get_journal`, `journal.c:959-1226`)

Runs in step 1 and again inside `recover_ext3_journal` (`journal.c:1647`).

### 2.1 Choice of device
`uuid_is_null(sb->s_journal_uuid)` selects **internal** (1000); otherwise **external** (1087). `s_journal_dev` and `s_journal_inum` are
never compared with each other: an external UUID wins and `s_journal_inum` is ignored; `s_journal_dev` is only a fallback device
number for the lookup (1089-1097) [T]. (EXT4-INV-JOURNAL-015: not-detected.)

### 2.2 Internal journal inode
Test order [T]:
1. `s_journal_inum == 0` or `> group_desc_count * s_inodes_per_group` -> `EXT2_ET_BAD_INODE_NUM` (1006-1011).
2. `ext2fs_read_inode` error -> try backup (1022-1040).
3. `i_links_count == 0` **or** not `S_ISREG` **or** `EXT4_ENCRYPT_FL` -> `EXT2_ET_NO_JOURNAL` -> try backup (1041-1046).
4. `EXT2_I_SIZE / blocksize < JBD2_MIN_JOURNAL_BLOCKS` (1024, `kernel-jbd.h:60`) -> `EXT2_ET_JOURNAL_TOO_SMALL` -> try backup (1047-1051). Strict `<`: exactly 1024 blocks passes.
5. `ext2fs_block_iterate3(BLOCK_FLAG_HOLE, process_journal_block)`; callback aborts on `blk == 0` or `blk < s_first_data_block` or `blk >= blocks_count` (257-276). Then `(pb.last_block + 1) * blocksize < (int) EXT2_I_SIZE` -> `TOO_SMALL` -> try backup (1052-1060). The `(int)` cast truncates sizes of 2 GiB and up to 32 bits (a size whose low 32 bits are below the product passes, a size with bit 31 set compares as negative) [T]. The return value of the iterate call itself is overwritten and not tested.
6. `j_total_len = EXT2_I_SIZE / blocksize` (unsigned int, `jfs_compat.h:89`), block 0 mapped with `jbd2_journal_bmap` (1068-1082).

**Holes.** Block-mapped inode: the iterate callback is called with `blk = 0` for every unmapped slot (`block.c:523-553`, `BLOCK_FLAG_APPEND` = `BLOCK_FLAG_HOLE`), so a hole aborts at step 5 and (when blocks are missing before the end) gives `TOO_SMALL`. **Extent-mapped inode: interior holes are skipped** (`block.c:482-486` moves `blockcnt` to `extent.e_lblk`), only one call with `blk = 0` follows the last extent (`block.c:416-426`), so a hole in the middle passes step 5 [T]. At recovery time a read of an unmapped block goes through `jbd2_journal_bmap` -> `ext2fs_bmap2`, which returns `phys = 0` and error 0 for an unmapped extent block (`bmap.c:226-231`; `journal.c:111-115`) and `jread` then reads **filesystem block 0** as a journal block (`recovery.c:142-160`) [T]. Unwritten extents: iterate reports their blocks like written ones (`block.c:467-469` only passes the flag to `set_bmap`) and `ext2fs_bmap2` is called with no flag pointer in `jbd2_journal_bmap`, so the unwritten flag is not examined (EXT4-VAL-JOURNAL-038).

**Backup (`try_backup_journal`, 1025-1040).** Taken only when `s_jnl_backup_type == EXT3_JNL_BACKUP_BLOCKS` (1) and not yet tried; builds an inode with `i_block[0..14]` = `s_jnl_blocks[0..14]`, `i_size_high` = `[15]`, `i_size` = `[16]`, `i_links_count 1`, `i_mode S_IFREG|0600`, **`i_flags 0`** (memset at 1029), uses it through inode shortcuts, then repeats steps 3-5. Because `EXT4_EXTENTS_FL` is not restored, an extent-mapped journal's backup (an extent header in `i_block`) is read as a block map in step 5 [T]; the result for such a backup is then `TOO_SMALL` and the caller goes to `PR_0_JOURNAL_BAD_INODE` (3.x unobserved at run level). If the backup walk passes and not under N, the rebuilt inode is **written back** to `s_journal_inum` (1061-1066) silently (no PR code) = "fix-no-loss, silent" [T]. Backup absent (`type != 1`) -> the original error is returned.

**Caller mapping (`e2fsck_check_ext3_journal`, 1522-1530).** `BAD_INODE_NUM`, `BAD_BLOCK_NUM`, `JOURNAL_TOO_SMALL`, `NO_JOURNAL` -> `e2fsck_journal_fix_bad_inode` (4.2). Any other error (read error, external device errors) is returned to `main` -> abort (step 1) [T].

| Record condition | Test that fires | Outcome (Y) |
|---|---|---|
| EXT4-GRD-GROUP-039 inode links 0 | step 3 | backup ok: silent rewrite; else `PR_0_JOURNAL_BAD_INODE` (4.2) |
| EXT4-INV-JOURNAL-017 not regular / encrypt flag | step 3 | same |
| EXT4-GRD-BLOCKMAP-016 unmapped or out-of-fs block; size < 1024 blocks | steps 4-5 (block-mapped hole detected; extent interior hole **not detected**) | same |

### 2.3 External journal (1087-1194)
Name: `-j` option, else `blkid` by `s_journal_uuid`, else by `s_journal_dev` (1089-1097); none -> `PR_0_CANT_FIND_JOURNAL` (PROMPT_NONE, `PR_FATAL`) = abort. The `blkid` result depends on the host cache: [U] at run level.
Open `IO_FLAG_RW` (+ `EXCLUSIVE` unless root-readonly) (1117-1131). `start = ext2fs_journal_sb_start(blocksize) - 1`, read that block, take the ext2 superblock from it (offset 0 when `start != 0`, else `SUPERBLOCK_OFFSET`) (1138-1150). In order:
1. `jsuper.s_magic != 0xEF53` or no `journal_dev` incompat -> `PR_0_EXT_JOURNAL_BAD_SUPER` (`PR_FATAL`) = abort (1155-1161).
2. `memcmp(jsuper.s_uuid, fs s_journal_uuid)` -> `PR_0_JOURNAL_BAD_UUID` (`PR_FATAL`) = abort (1163-1169).
3. device superblock has `metadata_csum`: verify with a copy of the fs superblock forced to `metadata_csum`; mismatch -> `PR_0_EXT_JOURNAL_SUPER_CSUM_INVALID` (PROMPT_FIX, PREEN_OK): fix recomputes and writes it back (1172-1188). Only the checksum is tested, not `s_checksum_type`. N: not fixed, run continues (fix_problem returns 0) = report-only [T].
4. `j_total_len = min(ext2fs_blocks_count(&jsuper), 2^32-1)` (1191-1192): the journal length is the **ext2 superblock block count of the journal device**, not the device size. `start++` -> journal superblock at block 2 (1 KiB) or 1 (larger) (1193).
`jbd2_journal_bmap` with no `j_inode` is the identity (106-109). `s_nr_users` content, `s_users`, `s_first` are not read here (see 3.3).
`s_journal_dev` hint: `e2fsck_fix_ext3_journal_hint` (1881-1912), only when `has_journal` and an external UUID, `blkid` finds the device and `st_rdev != s_journal_dev`: `PR_0_EXTERNAL_JOURNAL_HINT` (PROMPT_FIX, PREEN_OK) sets `s_journal_dev`. No device found -> nothing (EXT4-INV-JOURNAL-023 outcome depends on the host: [U] at run level) [T].

### 2.4 Extent depth / unwritten flag of the journal inode (pass 1)
Inode 8 with `s_journal_inum == 8`: `check_blocks` (`pass1.c:1800-1814`), `PR_1_JOURNAL_BAD_MODE` if not regular. `check_blocks_extents` reports `PR_1_EXTENT_BAD_MAX_DEPTH` (PROMPT_FIX, `PR_NO_OK|PR_PREEN_NO|PR_PREEN_OK`) when `ext2fs_max_extent_depth < actual depth` (`pass1.c:3375-3380`). `ext2fs_max_extent_depth` = `1 + (31 - 2) / log2(extents_per_block)` (`extent.c:1746-1764`): blocksize 1024 -> 84 extents/block -> 5; 2048 -> 169 -> 5; 4096 -> 340 -> 4 [T, computed]. Fix = `force_rebuild`. An unwritten journal extent is cleared only for directories (`pass1.c:3028-3030`) and under `E2F_OPT_CLEAR_UNINIT` (developer build) -> left unchanged (EXT4-VAL-JOURNAL-038) [T]. Depth-1 index node (EXT4-VAL-JOURNAL-027): the journal reader uses `ext2fs_bmap2`, tree depth is not special [T].

### 2.5 Size, large_file, bigalloc
Journal inode >= 2 GiB: `check_blocks` counts it in `ctx->large_files` (`pass1.c:3684-3686`); `pass2.c:304-310` `PR_2_FEATURE_LARGE_FILES` (PROMPT_FIX, PREEN_OK) sets `large_file` when absent = fix-no-loss (EXT4-VAL-JOURNAL-025). `i_size_high` is part of `EXT2_I_SIZE` [T]; size >= 4 GiB: only the `(int)` cast hazard of 2.2 step 5 and `j_total_len` (unsigned int) [T]. Bigalloc: no journal-specific branch in e2fsck; inode 8 is excluded from `PR_1_NO_BIGALLOC_BLOCKMAP_FILES` (`pass1.c:3706-3711`, `ino >= EXT2_FIRST_INO`) [T]. `s_maxlen` smaller than the file: `j_total_len` is lowered to `s_maxlen` silently (3.2 step 9).

## 3. Journal superblock (`e2fsck_journal_load`, `journal.c:1278-1398`)

Read block (1287-1292): read error -> returns the error (`com_err "reading journal superblock"`) -> check step 1 aborts.

### 3.1 Checks in order (first failing check decides)
| # | Condition | Error returned | Source |
|---|---|---|---|
| 1 | `h_magic != htonl(0xc03b3998)` | calls `e2fsck_journal_fix_bad_inode` directly and returns its result (**0 when fixed**) | 1296-1297 |
| 2 | `h_blocktype == 3` (V1): `s_feature_compat \|\| s_feature_incompat \|\| s_feature_ro_compat \|\| s_nr_users` nonzero | `clear_v2_journal_fields` (3.2); no error | 1300-1307 |
| 3 | `h_blocktype == 4` (V2): `s_nr_users > 1` **and** fs `s_journal_uuid` null (internal) | `clear_v2_journal_fields` first | 1311-1313 |
| 4 | V2: `ntohl(s_nr_users) > 1` (rechecked after 3: cleared = 0 now) | `PR_0_JOURNAL_UNSUPP_MULTIFS` (`PR_FATAL`) = abort; returns `EXT2_ET_JOURNAL_UNSUPP_VERSION` | 1314-1317 |
| 5 | `h_blocktype` 1, 2 or 5 (descriptor, commit, revoke) | `EXT2_ET_CORRUPT_JOURNAL_SB` | 1324-1327 |
| 6 | any other blocktype (0, 6 and up) | `EXT2_ET_JOURNAL_UNSUPP_VERSION` | 1332-1333 |
| 7 | `s_feature_incompat & ~(REVOKE\|ASYNC_COMMIT\|64BIT\|CSUM_V2\|CSUM_V3\|FAST_COMMIT)` (`kernel-jbd.h:255-262`) | `EXT2_ET_UNSUPP_FEATURE` | 1336-1337 |
| 8 | `s_feature_ro_compat` any bit (`KNOWN_ROCOMPAT = 0`) | `EXT2_ET_RO_UNSUPP_FEATURE` | 1339-1340 |
| 9 | CSUM_V2 and CSUM_V3 both | `EXT2_ET_CORRUPT_JOURNAL_SB` | 1343-1344 |
| 10 | CSUM_V2 or V3 **and** `COMPAT_CHECKSUM` | `CORRUPT_JOURNAL_SB` | 1346-1348 |
| 11 | CSUM_V2/V3 and `s_checksum_type != 4` (`JBD2_CRC32C_CHKSUM`) | `CORRUPT_JOURNAL_SB` | 1350 / 42-49 |
| 12 | CSUM_V2/V3 and `be32(s_checksum) != crc32c(~0, jsb, 1024)` computed with the field zeroed | `CORRUPT_JOURNAL_SB` | 1351 / 51-76 |
| - | CSUM_V2/V3: `j_csum_seed = crc32c(~0, s_uuid, 16)` (journal UUID, not fs UUID) | - | 1354-1356 |
| 13 | `s_blocksize != htonl(fs blocksize)` | `com_err "no valid journal superblock found"`, `CORRUPT_JOURNAL_SB` | 1361-1366 |
| 14 | `s_maxlen < j_total_len`: `j_total_len = s_maxlen` silently. `s_maxlen > j_total_len`: `com_err "journal too short"`, `CORRUPT_JOURNAL_SB` | | 1368-1375 |
| 15 | `jbd2_has_feature_fast_commit` (journal incompat bit): `s_maxlen - num_fc < 1024` -> `com_err "incorrect fast commit blocks"`, `CORRUPT_JOURNAL_SB`. The subtraction is `uint32 - int` = unsigned: `s_maxlen < num_fc` wraps and **passes** [T, types per `jfs_compat.h:79-89`]. | | 1381-1388 |

Values it sets: `j_tail_sequence = j_transaction_sequence = s_sequence`, `j_tail = s_start`, `j_first = s_first`, `j_last = s_maxlen` (no fast commit) or (fast commit) `j_fc_last = s_maxlen`, `j_last = j_fc_last - num_fc`, `j_fc_first = j_last + 1` (1377-1395) [T]. `num_fc` = `s_num_fc_blks` or **256** when that field is 0 (`kernel-jbd.h:412-417`).

**Not tested here:** `s_first` (zero, past `s_maxlen`), `s_start` range, `s_sequence`, `s_errno` value, `s_nr_users == 1`, `s_users[0]`, `s_uuid` against the fs UUID, `s_dynsuper`, `s_max_transaction`, `s_max_trans_data`, `s_padding*`, `s_head` (never read anywhere in `e2fsck/`) [T]; the journal format against fs features (64bit, `metadata_csum`, `fast_commit`) [T: no reference to the fs superblock in `e2fsck_journal_load` except `journal.c:1203`]; the 10,240,000-block maximum (`JBD2_MAX_JOURNAL_BLOCKS` is used only to cap the revoke hash size, `journal.c:1661-1663`).

### 3.2 `clear_v2_journal_fields` (1260-1275)
`PR_0_CLEAR_V2_JOURNAL` (PROMPT_NONE, so Y and P do it, **N does not**). Does `memset(jsb + 0x24, 0, blocksize - 0x24)` in the in-memory buffer, marks it dirty, sets `E2F_FLAG_PROBLEMS_FIXED`. Offset 0x24 = end of `s_start`/`s_errno`: **zeroes feature words, `s_nr_users`, `s_uuid`, `s_num_fc_blks`, `s_users`**, leaves `h_blocktype` as 3 or 4 [T]. The buffer is written back at release (4.1).
- **mke2fs `-J ... v1_superblock` writes `s_nr_users = htonl(1)` and `s_uuid`** (`lib/ext2fs/mkjournal.c:62-72`): the V1 condition at 1302-1305 fires on `s_nr_users` alone, so e2fsck prints `PR_0_CLEAR_V2_JOURNAL` and clears those fields on the first run over mke2fs's own V1 form [T]. The "exceptions" listed in EXT4-INV-JOURNAL-013 (`s_nr_users` 1, `s_uuid`, `s_num_fc_blks`) are **not** exempt in this code; `s_num_fc_blks` alone does not trigger it (not in the 1302-1305 test).
- Internal V2 with `s_nr_users > 1`: cleared (Y/P), journal then continues loading with features zero; the v2 case continues as if no multi-user (EXT4-GRD-JOURNAL-054 first outcome). External V2 with `s_nr_users > 1`, or N: abort `PR_0_JOURNAL_UNSUPP_MULTIFS` (second outcome) [T].
- `s_nr_users` count 0 or 1: accepted; count 49 and 48 etc.: same refusal as any value > 1 (`s_users` is never read) [T].

### 3.3 `s_nr_users` rows
EXT4-JOURNAL-083 / 1081 / 6157, INV-2000: `PR_0_JOURNAL_UNSUPP_MULTIFS` = abort for external; internal journals are repaired by 3.2 (Y/P). EXT4-VAL-JOURNAL-004 (count 1, `s_users[0]` = fs UUID): accepted, **content not compared** [T]. EXT4-VAL-JOURNAL-003 (count 0, empty): accepted [T].

### 3.4 Unknown compat bits and feature words
`s_feature_compat` unknown bits ignored (`KNOWN_COMPAT = 0` is defined but never tested in `e2fsck_journal_load`) [T]; incompat/ro_compat unknown bits -> rows 7-8 above.
`e2fsck_check_ext3_journal` maps a load error (1532-1546):
| load result | action | outcome |
|---|---|---|
| `CORRUPT_JOURNAL_SB` | `e2fsck_journal_fix_corrupt_super` (4.3) | |
| `UNSUPP_FEATURE` | `PR_0_JOURNAL_UNSUPP_INCOMPAT` (**PROMPT_ABORT**): answered yes = abort; answered no (N) falls into 4.3 | Y abort, P preenhalt, N then 4.3 declines -> fatal "Cannot proceed" = abort |
| `RO_UNSUPP_FEATURE` | `PR_0_JOURNAL_UNSUPP_ROCOMPAT` (PROMPT_ABORT) same | abort |
| `JOURNAL_UNSUPP_VERSION` | `PR_0_JOURNAL_UNSUPP_VERSION` (PROMPT_ABORT) same | abort (also reached after `PR_0_JOURNAL_UNSUPP_MULTIFS` fatal) |
Then `e2fsck_journal_release(ctx, journal, 0, 1)` (drop: nothing written) and return.

### 3.5 s_head and `s_start`
`s_head` is read by no e2fsck path (a removed case/041/8200: no check, no use) [T: `grep` of `e2fsck/` finds only the `j_head` field in `jfs_compat.h`]. `s_start` range is not tested at load (EXT4-GRD-JOURNAL-059): see 5.1.

### 3.6 Sizes
Journal length is whatever the inode gives (>= 1024 blocks) or the device superblock block count; `s_maxlen` may be anything <= that (a removed case: lowered silently). `s_maxlen == 0` without fast commit: accepted, `j_last = 0` (EXT4-GRD-JOURNAL-054, EXT4-GRD-JOURNAL-055 first row not-detected) [T]. Maximum size: no test (EXT4-VAL-JOURNAL-025, 7101). Default sizes (EXT4-VAL-JOURNAL-006): never consulted by e2fsck except when it recreates a journal (4.2). Reserved v2 fields (EXT4-JOURNAL-099): read by no code except inside the v2/v3 superblock checksum (1024 bytes) [T].

## 4. Flag consistency, repairs, backup (`journal.c:1228-1875`)

### 4.1 `e2fsck_check_ext3_journal` (1503-1628) after a successful load
1. Early return when `has_journal`, `needs_recovery`, `s_journal_inum`, `s_journal_dev`, `s_journal_uuid` are all clear/zero (1514-1517) = EXT4-VAL-JOURNAL-002, 1058 no-change.
2. `no_has_journal` (1555-1578): `has_journal` clear but a journal was found: `PR_0_JOURNAL_HAS_JOURNAL` (PROMPT_CLEAR, PREEN_OK). Yes: if `needs_recovery` also asks `PR_0_JOURNAL_RECOVER_SET`; `force_fsck = recover || s_journal_inum < EXT2_FIRST_INODE` evaluated **before** zeroing `s_journal_inum/dev/uuid`; `e2fsck_clear_recover(force_fsck)`. No: re-sets `has_journal` (not under N).
3. `has_journal && !needs_recovery && jsb->s_start != 0` (1580-1610): `PR_0_JOURNAL_RECOVERY_CLEAR` (message only); then `PR_0_JOURNAL_RUN` (PROMPT_NULL "Run journal anyway", flags 0: **P halts**; or `PR_0_JOURNAL_RUN_DEFAULT` PROMPT_NONE when `ctx->superblock` is set = backup superblock in use). Yes: `E2F_OPT_FORCE`, set `needs_recovery`, so `main` replays. No (N, or declined): `PR_0_JOURNAL_RESET_JOURNAL` ("Clear journal", PREEN_NOMSG): yes -> `reset = 1`, clear `EXT2_VALID_FS`; release writes `s_start = 0` (log abandoned). N: both questions answered no, valid flag cleared by `ext2fs_unmark_valid` (no `PR_NO_OK`), nothing changed.
4. `!needs_recovery && jsb->s_errno` (1617-1624): `ctx->fs->super->s_state |= EXT2_ERROR_FS`, `s_errno = 0`, csum reset, dirty. No PR code. (Condition re-evaluated after the replay in 6.1.) [T]
5. `e2fsck_journal_release(ctx, journal, reset, 0)` (1626): not N: `s_sequence = j_tail_sequence`, `s_start = 0` only if `reset`, **superblock checksum recomputed and block written on every non-readonly run** (1472-1482) [T].

### 4.2 `e2fsck_journal_fix_bad_inode` (1228-1258)
`has_journal || s_journal_inum`: `PR_0_JOURNAL_BAD_INODE` (PROMPT_CLEAR, PREEN_OK). Yes: prints "journal has been deleted" when both set, clears `has_journal`, `s_journal_inum`, **zeroes `s_jnl_blocks`** (`s_jnl_backup_type` stays), sets `E2F_FLAG_JOURNAL_INODE`, drops master-sb-only, `e2fsck_clear_recover(ctx, 1)` (clears `needs_recovery`, clears valid) -> returns 0. No: returns `EXT2_ET_CORRUPT_JOURNAL_SB` (abort in main). Else if `needs_recovery`: `PR_0_JOURNAL_RECOVER_SET` (PROMPT_CLEAR, PREEN_OK): yes -> `clear_recover(1)`, 0; no -> `EXT2_ET_UNSUPP_FEATURE`. Neither: 0 [T].
Consequences: pass 1 `PR_1_JOURNAL_INODE_NOT_CLEAR` clears inode 8 when `s_journal_inum != 8` and it still has links, blocks or `i_block[0]` (`pass1.c:1815-1825`, PROMPT_CLEAR, PREEN_OK; `memset(inode, 0)`): the old journal is discarded. At the end `PR_6_RECREATE_JOURNAL` (PROMPT_NULL, `PR_PREEN_OK|PR_NO_OK`) recreates with `ext2fs_add_journal_inode3` (`unix.c:1941-1963`); size: `journal_size` is read from `s_jnl_blocks[15]/[16]` at `unix.c:1921-1926` **after** step 1 already zeroed them (4.2), so `journal_size < 1024` -> `ext2fs_get_journal_params` default for the fs (not the old size) [T]. The new journal sets `s_jnl_backup_type` 1 (`mkjournal.c:344`, per the record; not re-read).
**Bad magic path** (`journal.c:1296-1297`): the same function runs inside `e2fsck_journal_load` and returns 0, so `e2fsck_check_ext3_journal` continues (retval 0) to `no_has_journal`: `has_journal` is now clear, so `PR_0_JOURNAL_HAS_JOURNAL` is asked as well (answer yes: `force_fsck` true, fields already zero); answering no re-sets `has_journal` with `s_journal_inum` 0. Then release writes `s_sequence = j_tail_sequence` (0: the journal_t was never loaded) into the block it read [T].
Rows: EXT4-CHK-JOURNAL-053 = bad magic -> `PR_0_JOURNAL_BAD_INODE` (+ spurious HAS_JOURNAL); the log is discarded (needs_recovery cleared) = fix-discards-data. EXT4-INV-JOURNAL-024 (`has_journal` clear, journal named): 4.1 step 2, then pass 1 clears inode 8 when it is not `s_journal_inum`... Concretely: yes -> fields zeroed -> inode 8 (`s_journal_inum` now 0) still has links/blocks -> `PR_1_JOURNAL_INODE_NOT_CLEAR` = fix-discards-data. EXT4-INV-JOURNAL-025 (`needs_recovery` without any journal): `e2fsck_get_journal` returns `BAD_INODE_NUM` (inum 0, 1006-1011) -> `fix_bad_inode` -> `PR_0_JOURNAL_RECOVER_SET`: flag cleared, valid cleared = fix-no-loss.

### 4.3 `e2fsck_journal_fix_corrupt_super` (1445-1465) -> `PR_0_JOURNAL_BAD_SUPER`
Needs `has_journal`: `PR_0_JOURNAL_BAD_SUPER` (PROMPT_FIX, PREEN_OK). Yes: `e2fsck_journal_reset_super` (1400-1443): keeps a V1 signature, otherwise rewrites magic + V2 blocktype; **zeroes everything after the header**; sets `s_blocksize` = fs blocksize, `s_maxlen = j_total_len`, `s_first = 1`, `s_sequence = random (xor of a uuid)`; csum set; writes immediately. `j_transaction_sequence = 1`; `e2fsck_clear_recover(recover)` (valid cleared only if `needs_recovery` was set). The journal is empty afterwards (`s_start = 0`); every feature (including fast commit and its `s_num_fc_blks`) is gone [T]. No -> `CORRUPT_JOURNAL_SB` -> abort. N: abort ("Cannot proceed"). Without `has_journal`: falls to `fix_bad_inode` (4.2).
Rows that end here: EXT4-GRD-JOURNAL-054 (blocksize), -004 fast-commit variant (row 15), -005 (`s_maxlen > j_total_len`), -009, -010, -011, -012; EXT4-CHK-JOURNAL-057's first outcome (blocktype 1/2/5). Whether data is lost: the logged transactions are abandoned (s_start 0) whether or not `needs_recovery` was set; `needs_recovery` set also forces the full check [T].
EXT4-CHK-JOURNAL-057 second outcome (other blocktype): `PR_0_JOURNAL_UNSUPP_VERSION` abort. EXT4-CHK-JOURNAL-057 / 008: `PR_0_JOURNAL_UNSUPP_INCOMPAT` / `_ROCOMPAT` abort (3.4). INV-JOURNAL-006 (`s_first`): not-detected. INV-JOURNAL-013: 3.2 (`PR_0_CLEAR_V2_JOURNAL`).

### 4.4 `s_errno` (EXT4-VAL-JOURNAL-051, 2402)
4.1 step 4. Sets `EXT2_ERROR_FS` in `s_state` (file data untouched; `check_if_skip` then runs the full check) and zeroes `s_errno`, whatever its sign or byte order [T].

### 4.5 Backup of the journal inode (`e2fsck_move_ext3_journal`, 1756-1875)
Not under N; needs `s_journal_inum != 0` and `has_journal`; reads the inode, silently returns if the read fails (1774-1783). If `s_jnl_backup_type == 0` **or** (`type == 1` and `memcmp(i_block, s_jnl_blocks, 60) != 0`): `PR_0_BACKUP_JNL` (PROMPT_NONE) copies `i_block`, `[15] = i_size_high`, `[16] = i_size`, `type = 1` (1788-1800). **Only the 60 `i_block` bytes are compared**: size words that disagree, or any other `type` value, are not noticed [T]. EXT4-VAL-JOURNAL-042 / INV-JOURNAL-023 = fix-no-loss `PR_0_BACKUP_JNL`. External journals (`s_journal_inum == 0`): no backup work. EXT4-JOURNAL-003 (backup equals inode): no-change.

### 4.6 Moving a visible journal (EXT4-VAL-JOURNAL-042, 650)
Same function, after 4.5: only if `s_journal_inum != 8`, `i_links_count == 1`, fs not mounted, and a root entry named `.journal`, `journal`, `.journal.dat` or `journal.dat` with that inode (1805-1833). `PR_0_MOVE_JOURNAL` (PROMPT_NONE): unlink the name, write the inode as inode 8, set `s_journal_inum = 8`, free the old inode (1840-1867). Any error: `PR_0_ERR_MOVE_JOURNAL` and valid cleared. Other journal inode numbers or names: the journal stays where it is, silently [T]. Block-mapped journal on an extent volume (EXT4-VAL-EXTENT-001): no feature test, read via `ext2fs_bmap2` [T].

## 5. Recovery (`recovery.c`, entered from `recover_ext3_journal`)

`jbd2_journal_recover` (283-333): `s_start == 0` -> `j_transaction_sequence = s_sequence + 1`, return 0 (EXT4-VAL-JOURNAL-023; a removed case). Else SCAN, then REVOKE, then REPLAY, each only if the previous returned 0. Afterwards `j_transaction_sequence = ++info.end_transaction` (320) and `sync_blockdev` [T].

### 5.1 `do_one_pass` skeleton (455-890)
Start: `next_commit_ID = s_sequence`, `next_log_block = s_start` (not wrapped, not range-checked). Loop:
- non-SCAN pass: stop when `tid_geq(next_commit_ID, end_transaction)` (509-511).
- `jread(next_log_block)`: `offset >= j_total_len` -> `-EFSCORRUPTED` (137-140); `jbd2_journal_bmap` error -> that error; read error -> `-EIO`. A failing `jread` here is `goto failed` = pass returns the error (524-525). An `s_start` at or past `j_total_len` therefore ends in "Journal corrupted" (EXT4-GRD-JOURNAL-059) [T]. `s_start` below `s_first` or inside the fast-commit area is read as a log block, no test.
- `next_log_block++; wrap(...)` where `wrap` = `if (var >= last) var -= (last - j_first)`; `last` = `j_fc_last` when the **journal** has the fast commit incompat bit, else `j_last` (225-233): e2fsck wraps at `s_maxlen` with fast commit, not at the end of the regular area (EXT4-VAL-FASTCOMMIT-020) [T]. A log that wraps is read correctly only in the no-fast-commit case.
- `h_magic != JBD2_MAGIC` -> end of scan (538-541) (EXT4-VAL-JOURNAL-033, 1046). `h_sequence != next_commit_ID` -> end of scan (548-551) (EXT4-VAL-JOURNAL-033, 759). Magic is tested before sequence.
- blocktype: descriptor (5.2), commit (5.6), revoke (5.7), anything else -> `done` (847-851).
- `break` inside a `case` leaves the `switch`, not the `while`: the loop reads the next block with the same `next_commit_ID` (e.g. after `chksum_error`, 5.6) [T].
`done:` (855-886): SCAN sets `end_transaction = next_commit_ID` if still 0; other passes error `-EIO` if `end_transaction != next_commit_ID`. Then, if the **journal** has `FAST_COMMIT` and pass != REVOKE: `fc_do_one_pass` (7.1) and **its error replaces `success`** (878-882).

### 5.2 Transactions and gaps
Transaction = descriptor(s) + data + optional revoke + commit with consecutive `h_sequence` = `next_commit_ID`. Rows: EXT4-VAL-JOURNAL-021/043 (replayed in order; later writes win), 044 (descriptor of N+1 without commit: `next_commit_ID` not incremented, scan ends, `end_transaction = N+1`; N+1's data not replayed, no message), 045 (wrap, 5.1), 048 (`tid_gt`/`tid_geq` use signed `int` difference, `kernel-jbd.h:422-432`; equality tests are plain), 757 (commit-only block: commit case with no descriptor; counts), 758 (gap: ends scan at the gap, silently), 759 (a block of the next id where the commit belongs: sequence mismatch ends the scan, transaction not committed, neither replayed), 760 (two tags for one block: writes in log order, last wins), 037 (revoke + commit only: counts), 751 (revoke after data of its own transaction: applies, 5.7), 2401 (clean journal: `s_start` 0, nothing read), 050 / 1044 (stale data: ends scan, silent). No PR code or message in any of these; ends with `clear_recover(ctx, 0)` (no valid-flag change) = no-change [T].
EXT4-VAL-JOURNAL-034 (first block has no magic or wrong sequence): SCAN ends at once, `end_transaction = s_sequence`, REVOKE and REPLAY do nothing, `j_transaction_sequence = s_sequence + 1`; release (reset) writes `s_sequence = s_sequence + 1`, `s_start = 0`; `needs_recovery` cleared (6.1) [T].

### 5.3 Descriptor blocks and tags
`tag_bytes = journal_tag_bytes` (`kernel-jbd.h:386-402`): CSUM_V3 -> 16 (`journal_block_tag3_t`); else 12 (`journal_block_tag_t`) + 2 if CSUM_V2, then -4 unless 64BIT: 8 / 12 / 10 / 14 / 16. Tags are stepped `tagp += tag_bytes; if (!(flags & SAME_UUID)) tagp += 16` (698-699, 213-214); **the UUID bytes are never read or compared** (EXT4-VAL-JOURNAL-010, 1018, 1143, 752). The walk ends at `JBD2_FLAG_LAST_TAG` or when the next tag would pass `blocksize - descr_csum_size` (612-613; `count_tags` 196-221 same) — a descriptor block full without LAST_TAG replays normally (EXT4-VAL-JOURNAL-014, 755: a later descriptor's tags after its LAST_TAG are not read). `tag.t_blocknr` (+ high word when 64BIT) is `read_tag_block` (376-383): **no range test against the fs**, a write beyond the device fails inside `ll_rw_block` with `com_err "while writing block"` and is ignored (`journal.c:184-192`) (EXT4-GRD-JOURNAL-065: not-detected) [T]. Escape flag: first 4 bytes of the restored block set to the magic (680-683) (EXT4-VAL-JOURNAL-015). EXT4-VAL-JOURNAL-010..026 (tag sizes): by feature bits only; 64bit on the fs without the journal bit (EXT4-VAL-JOURNAL-007) has no effect on e2fsck [T]. EXT4-VAL-JOURNAL-013 (several descriptor blocks): each consumed via `count_tags` / the walk.
Written data: `memcpy` into a buffer for fs block `blocknr`, `mark_buffer_dirty`, `brelse` writes it at once (`journal.c:214-221`) — the fs is modified block by block during REPLAY, a failure mid-pass leaves a partial replay [T].

### 5.4 Descriptor checksum (CSUM_V2/V3)
`descr_csum_size = 4` set when a descriptor block is met (560-562); verify = `crc32c(j_csum_seed, block with tail zeroed)` vs `tail->t_checksum` (173-190). Failure: **SCAN** sets `need_check_commit_time = true` (never cleared in that pass) and goes on skipping `count_tags` blocks (577-581, 601-604); REVOKE / REPLAY -> `-EFSBADCRC`, `goto failed` (570-576). Then the next **commit block** in SCAN: `commit_time >= last_trans_commit_time` -> `-EFSBADCRC` ("Invalid checksum found in transaction"), pass fails; `commit_time < last` -> stale end, success (748-765). `last_trans_commit_time` starts 0, so the first transaction always fails. Because the SCAN pass fails, **nothing of the log is replayed** (earlier good transactions included) and `main` prints "Journal checksum error found" and clears the valid flag = fix-discards-data, no PR code (EXT4-CHK-JOURNAL-060) [T]. `h_commit_sec` is `be64` (739-740) (a removed case: the low word is 0 in a debugfs block, decoded as seconds * 2^32, only used in these comparisons).

### 5.5 Tag (data block) checksum
REPLAY only: `crc32c(csum_seed, be32(h_sequence of the descriptor)) then data block`; V3 compares 32 bits, V2 the low 16 (`be16`) (435-453, 649-660). Mismatch: the block is skipped, `success = -EFSBADCRC`, `block_error = 1`, the loop continues with the other tags of that transaction and later ones, printk "Invalid checksum recovering data block". The pass returns `-EFSBADCRC` (884-885): earlier blocks and the rest are already written. `main` prints "Journal checksum error found", valid cleared, journal reset = **partial replay, fix-discards-data**, no PR code (EXT4-CHK-JOURNAL-061) [T]. A revoked block is skipped before this check (640-646). Commit-block checksum does not cover data blocks in V2/V3.

### 5.6 Commit block (708-819)
- `need_check_commit_time` branch first (5.4).
- COMPAT_CHECKSUM (v1) and SCAN: if `end_transaction` is already set -> `j_failed_commit = end_transaction`, `break` (780-785). Else the commit is accepted when `crc32_sum == h_chksum[0]` and `h_chksum_type == 1` and `h_chksum_size == 4`, **or** type 0, size 0, checksum 0 (788-796) (EXT4-VAL-JOURNAL-030, 017); otherwise `chksum_error`. `crc32_sum` is `crc32_be` over each descriptor block and its data blocks (`calc_chksums` 389-415, run only when `!need_check_commit_time && !end_transaction`), reset to `~0` after an accepted commit (798). A transaction with no descriptor must carry `~0` or the all-zero triple. Revoke blocks are not in the crc.
- CSUM_V2/V3 and SCAN: `jbd2_commit_block_csum_verify` = `crc32c(seed, whole block with h_chksum[0] zeroed)` vs `h_chksum[0]` (417-433, 800-802). **No partial-block fallback** (EXT4-VAL-JOURNAL-031: the torn commit fails here).
- `chksum_error` (803-814): `commit_time < last_trans_commit_time` -> `ignore_crc_mismatch`, scan ends **successfully** (EXT4-VAL-JOURNAL-032). Else `end_transaction = next_commit_ID`; without `ASYNC_COMMIT`: `j_failed_commit = next_commit_ID`, `break` (the switch), the loop reads the next block (normally of another sequence: ends). With `ASYNC_COMMIT`: falls through, `last_trans_commit_time = commit_time`, `next_commit_ID++`, scan continues; later transactions are scanned but REVOKE/REPLAY stop at `end_transaction` (EXT4-VAL-JOURNAL-020, 039). `j_failed_commit` stays 0 for V2/V3 async.
- Accepted: `last_trans_commit_time = commit_time` (SCAN), `next_commit_ID++`.
- After the passes (`journal.c:1672-1677`): `j_failed_commit != 0` -> `PR_0_JNL_TXN_CORRUPT` (PROMPT_NONE message "Journal transaction %i was corrupt, replay was aborted"), `s_errno = -EINVAL` (host order) in the journal sb. `jbd2_journal_recover` returns 0 in this case, so `recover_retval == 0`: valid flag **not** cleared by `clear_recover`; the second `e2fsck_check_ext3_journal` turns `s_errno` into `EXT2_ERROR_FS` (6.1). Transactions before N are replayed, N and later are not = fix-discards-data (EXT4-VAL-JOURNAL-020; INV-JOURNAL-035, 036) [T].
- Commit time without any checksum feature (EXT4-VAL-JOURNAL-010, 2401): not examined except the SCAN `last_trans_commit_time` bookkeeping.

### 5.7 Revoke blocks (821-845, 894-931)
SCAN: revoke block checksum (V2/V3) verified with the descriptor routine; failure sets `need_check_commit_time` (5.4). REVOKE pass only: `rcount = be32(r_count)`; `rcount > blocksize - csum_size` (csum_size 4 with V2/V3) -> `-EINVAL` (909-910), `goto failed`: REVOKE pass fails, no REPLAY, "while recovering journal: Invalid argument" through `com_err`, valid cleared = fix-discards-data, no PR code (EXT4-GRD-JOURNAL-064; boundary `>` : `r_count == blocksize - csum_size` accepted). `r_count` below 16: the loop does not run. Records: `record_len` 8 with 64BIT else 4; `while (offset + record_len <= max)` so a trailing partial record is ignored (EXT4-VAL-JOURNAL-035); records are not tied to the block end beyond `r_count`; a second revoke block is bounded by its own `r_count` (EXT4-VAL-JOURNAL-026, 034). `jbd2_journal_set_revoke` keeps the highest sequence per block (`revoke.c:683-698`) (EXT4-VAL-JOURNAL-045). `jbd2_journal_test_revoke(blocknr, tid)` returns 1 unless `tid_gt(tid, record->sequence)` (`revoke.c:707-719`): a block logged in transaction t is skipped iff `t <= revoke tid` (EXT4-VAL-JOURNAL-018 skipped; 036 replayed). Revoke blocks are not byte-checked beyond that; revoke block numbers are not range-checked (EXT4-GRD-JOURNAL-065) [T]. Revoke block with the feature bit clear: REVOKE blocks are handled by blocktype, the `REVOKE` incompat bit is **not required** (EXT4-VAL-JOURNAL-018: not-detected) [T].

### 5.8 Hash table
`hash_size = roundup_power_of_two(s_maxlen / 16)` capped at `JBD2_MAX_JOURNAL_BLOCKS/16` (`journal.c:1661-1663`) [T].

## 6. After recovery

### 6.1 `recover_ext3_journal` / `e2fsck_run_ext3_journal` (1630-1747)
`recover_ext3_journal`: error from `jbd2_journal_recover` -> `errout` **without** `j_tail_sequence = j_transaction_sequence` (1679 is skipped); `e2fsck_journal_release(ctx, journal, 1, 0)` always runs: `s_sequence = j_tail_sequence` (the **old** `s_sequence` after an error, the new one after success), `s_start = 0`, csum set, written. A failed recovery therefore leaves an empty log with the old `s_sequence` while stale transactions with ids >= `s_sequence` still sit in the log [T, lead].
`e2fsck_run_ext3_journal`: not under N; saves `s_state & EXT2_ERROR_FS` from the **in-memory pre-replay** superblock, frees and **reopens the fs**, sets master-sb-only, `s_kbytes_written` fixup, `s_state |= saved ERROR_FS` (1714-1736). `e2fsck_clear_recover(ctx, recover_retval != 0)`: clears `needs_recovery`; on error clears `EXT2_VALID_FS` (240-248). Then `e2fsck_check_ext3_journal` once more (4.1 steps 3-5; with `s_errno` -> `EXT2_ERROR_FS`). Return value = that call's error, else the recovery error (1745-1746) [T].
Mapping of errors printed by `main` (section 1 row 2a): failed `jread` past the log = `EFSCORRUPTED` "Journal corrupted"; BADCRC (5.4, 5.5, FC scan) "Journal checksum error found"; `-EINVAL` (revoke, FC HEAD tid), `-EOPNOTSUPP` (FC features), `-ECANCELED` (FC unknown tag), `-EFAULT` (FC replay helpers, via `errcode_to_errno`, `journal.c:385-394`) = `com_err "while recovering journal of %s"` with the errno text. All restart e2fsck with the valid flag cleared and `s_start = 0`.

### 6.2 Superblock block in the log (EXT4-VAL-JOURNAL-044)
The fs superblock block is replayed like any block. No `s_error_*` preservation code exists (nothing equivalent to the kernel's save/restore) [T]; only `EXT2_ERROR_FS` from the in-memory pre-replay state is OR-ed back (6.1). `s_state`, `s_last_orphan`, free counts take the logged values; after reopen the orphan list is processed from the replayed `s_last_orphan` (section 9) [T].

## 7. Fast commit (e2fsck side, `journal.c:278-383`, `recovery.c:235-269`)

### 7.1 Geometry and gating
- Callback installed only when the **filesystem** has compat `fast_commit` (`journal.c:1203-1206`); `fc_do_one_pass` returns 0 at once without it (`recovery.c:244-245`). The journal incompat bit gates `fc_do_one_pass`, the wrap macro and the geometry (`recovery.c:878`; 3.1 row 15). So: fs flag without journal bit (EXT4-VAL-FASTCOMMIT-019, 089 e2fsck side): area ignored, `j_last = s_maxlen`; journal bit without fs flag (EXT4-VAL-FASTCOMMIT-001): area ignored; journal bit, fs flag: scanned. A **clean** journal (a removed case) is never read: recovery returns at `!s_start` [T].
- Area = blocks `j_fc_first = s_maxlen - num_fc + 1` through `j_fc_last = s_maxlen` (EXT4-VAL-FASTCOMMIT-015); `num_fc = s_num_fc_blks` or 256 when 0 (EXT4-VAL-FASTCOMMIT-039); the log is `s_first` ... `s_maxlen - num_fc` (`j_last`), the block at index `j_last` belongs to neither [T]. `j_total_len = min(inode size / bs, s_maxlen)` so block `s_maxlen` itself is **not readable** (`jread` refuses `offset >= j_total_len`).
- Minimum: `s_maxlen - num_fc >= 1024` (EXT4-VAL-FASTCOMMIT-015: exactly 1024 passes, `<` test at 1382-1383; unsigned wrap hole in 3.1 row 15). The inode-size test of 2.2 step 4 uses the whole file size, not `s_maxlen - num_fc`.
- External journal with fast commit (EXT4-VAL-FASTCOMMIT-015): same code; `j_total_len` from the device ext2 superblock (2.3). The 64:1 split is a writer fact (EXT4-VAL-FASTCOMMIT-015 value of `s_num_fc_blks` is read, not computed) [T].
- EXT4-VAL-FASTCOMMIT-015 (compat flag): accepted by the feature check (`ext2fs.h:712`, `EXT2_LIB_FEATURE_COMPAT_SUPP`) [T]. EXT4-VAL-FASTCOMMIT-015/007: layout facts read through `s_maxlen`, `s_num_fc_blks`, the incompat bit.
- EXT4-VAL-FASTCOMMIT-019 (journal without fast commit, `s_num_fc_blks` nonzero): `s_num_fc_blks` is read only inside the `jbd2_has_feature_fast_commit` branch (1381), so it is ignored [T].
- EXT4-FC-062 / EXT4-VAL-FASTCOMMIT-015: the fast commit pass (`fc_do_one_pass`) runs after the log pass for any journal checksum version; `jbd2_chksum` over the tags only (`journal.c:337-338`, `343-346`); `j_csum_seed` plays no role (the running `fc_crc` starts at 0, `journal.c:298`, `356`). A v2 journal is accepted as in 3.1 [T].
- Replay order: SCAN pass (log scan, then fast commit scan), REVOKE (no fast commit), REPLAY (log replay, then fast commit replay) (`recovery.c:878-882`) [T].

### 7.2 The scan (`ext4_fc_replay_scan`, 278-383), per area block
`end = b_data + blocksize - 1`; the loop is `for (cur = start; cur < end; cur += fc_len + 4)` (294, 313): it stops when fewer than 2 bytes remain (`cur >= bs - 1`) and **reads a 4-byte header when 2 or 3 bytes remain** (EXT4-GRD-FASTCOMMIT-046) [T]. A tag that ends at `bs - 1` (pre-v6.2 TAIL/PAD form) ends the loop normally (EXT4-VAL-FASTCOMMIT-004, 019); PAD of `fc_len` 0 at `bs - 4` is accepted (EXT4-VAL-FASTCOMMIT-006); PAD `fc_len = bs - 4 - off` ends at `bs` (EXT4-VAL-FASTCOMMIT-017).
Order [T]:
1. First block (`fc_replay_expected_off == 0`): `memset(state, 0)`; first tag not `HEAD` -> `return 0` (= `JBD2_FC_REPLAY_STOP`, **no error**, `jbd2` `jfs_compat.h:68-69`: STOP 0, CONTINUE 1) (297-305) (EXT4-VAL-FASTCOMMIT-037, 2007 first case).
2. `off != fc_replay_expected_off` -> `-EFSCORRUPTED` (307-310) (cannot happen with consecutive blocks).
3. Per tag, `fc_len` is trusted, no bound against the block end: ADD_RANGE, DEL_RANGE, LINK, UNLINK, CREAT, INODE, PAD: `fc_cur_tag++`, `fc_crc = crc32c(fc_crc, cur, 4 + fc_len)` (`ADD_RANGE` also calls `ext2fs_decode_extent`, which returns an error only for a wrong length argument, never here: `extent.c:1815-1834`) (320-339). **No length validation of any tag** (EXT4-GRD-FASTCOMMIT-046: not-detected; a length past the block end reads beyond the buffer) [T].
4. `TAIL`: `fc_cur_tag++`; crc over the first 8 bytes of the tag (`tl` + `fc_tid`); if `fc_tid == expected_tid && fc_crc == running` -> `fc_replay_num_tags = fc_cur_tag`; else `ret = num_tags ? STOP : -EFSBADCRC`; running crc reset to 0 either way (340-357). `expected_tid` = `end_transaction` of the log scan = first transaction id not found in the log (`recovery.c:238`, 256-258). `fc_len` of the TAIL is only used to advance (EXT4-VAL-FASTCOMMIT-015; EXT4-CHK-FASTCOMMIT-041).
5. `HEAD` (anywhere, not only first): `fc_features & ~0` (`EXT4_FC_SUPPORTED_FEATURES 0`, `fast_commit.h:24`) -> `-EOPNOTSUPP`; `fc_tid != expected_tid` -> `-EINVAL` **even when earlier commits were counted**; else counted and crc'd (358-372) (EXT4-VAL-FASTCOMMIT-015 value layout, 016, EXT4-GRD-FASTCOMMIT-046).
6. Any other tag value (including 0): `ret = num_tags ? STOP : -ECANCELED` (373-375) (EXT4-CHK-FASTCOMMIT-044, 8240, EXT4-DMG-FASTCOMMIT-018).
7. Loop ends on `ret < 0 || ret == STOP`; block end returns CONTINUE (1).
`fc_do_one_pass` (235-269) calls this for blocks `j_fc_first ... j_fc_last`; `STOP` or an error ends it; STOP returns 0 (success). Error -> `do_one_pass` sets `success = err` -> the SCAN pass fails -> REVOKE/REPLAY never run, **log transactions are not replayed either** (`recovery.c:306-310`) [T].

| Case | Result (Y) | Mapped |
|---|---|---|
| valid commit(s), then zeros / junk tag / TAIL with wrong crc or tid-mismatching later TAIL | STOP, earlier commits replayed, no message | no-change at the run level (log + counted commits replayed) |
| HEAD ... tags, no valid TAIL at all (EXT4-DMG-FASTCOMMIT-018; crash before TAIL) | `-ECANCELED` (zero tag) or `-EFSBADCRC` (TAIL bad) on the first commit: SCAN fails, nothing replayed incl. the log, "while recovering journal" (-ECANCELED) / "Journal checksum error found" (-EFSBADCRC), valid cleared, `s_start = 0` | fix-discards-data, no PR code |
| TAIL crc wrong, earlier valid TAIL exists (EXT4-CHK-FASTCOMMIT-041, 047) | STOP, earlier commits replayed, **no message**; wrong TAIL when none before: "Journal checksum error found" | no-change / fix-discards-data |
| HEAD tid != expected (stale area, EXT4-VAL-FASTCOMMIT-005, 2007) | `-EINVAL`, SCAN fails, even with earlier counted commits | fix-discards-data (the kernel stops silently, see record) |
| fc_features != 0 | `-EOPNOTSUPP` "Operation not supported while recovering journal" | fix-discards-data |
| area with no HEAD at its first block (EXT4-VAL-FASTCOMMIT-037) | STOP at once | no-change |
| second commit in the middle of a block (EXT4-VAL-FASTCOMMIT-026) | accepted: `cur` simply continues after the previous TAIL (the TAIL `fc_len` ends the block, so this only arises when `fc_len` ends before `bs`); a HEAD with the expected tid is accepted anywhere, `fc_crc` restarted by the previous TAIL | no-change |
| multi-block commit (EXT4-VAL-FASTCOMMIT-017) | one running `fc_crc` across blocks: block 2 is valid only if its `off` is `expected_off` (always) | no-change |
| the area filled to its last usable block (EXT4-VAL-FASTCOMMIT-002) | after block `s_maxlen - 1` the scan asks for block `s_maxlen` (`next_fc_block <= j_fc_last`, 247), `jread` refuses (`offset >= j_total_len`) -> `-EFSCORRUPTED`: SCAN fails, "Journal corrupted in %s", log not replayed | fix-discards-data |
| `fc` blocks stale after lazy init (EXT4-VAL-FASTCOMMIT-005) | first tag not HEAD: STOP; HEAD with a stale tid: `-EINVAL` | as above |

EXT4-DMG-FASTCOMMIT-042: TAIL `fc_tid` mismatch is the HEAD/TAIL tid test of rows 4 and 5: a TAIL with the wrong tid and no earlier TAIL = `-EFSBADCRC`; PAD/zero bytes after the last TAIL of a block = row 6. INV-FASTCOMMIT-2001 (`fc_ino` range): no test in the scan; see 8.1.

### 7.3 Replay entry (`ext4_fc_replay`, 860-957)
`pass == SCAN` -> scan. REPLAY: `fc_replay_num_tags == 0` -> `replay_done` -> returns STOP with nothing changed (874-875). First call of the pass: `EXT2_FLAG_IGNORE_CSUM_ERRORS` set on the fs, bitmaps read, **`s_state |= EXT2_ERROR_FS | EXT4_FC_REPLAY` and flushed to disk before any tag** (877-898). Each tag decrements `fc_replay_num_tags`; at 0 -> `replay_done` (907-908): summary counts, bitmaps and group checksums rewritten, `s_state = saved state`, flush (943-956). A negative return stops the loop and the end-of-replay work is **skipped**: the `ERROR_FS|FC_REPLAY` state flushed at the start stays on disk (restored only from the in-memory copy) [T]. After the replay's final TAIL the loop asks for the next area block when the TAIL was the last tag of its block (the return value of a block is CONTINUE), which fails with `EFSCORRUPTED` when that block is `s_maxlen` (so a commit in the last usable block is not finished) [T].

## 8. Fast commit replay, per tag (e2fsck)

### 8.1 Common
Tags of a commit are replayed in order, each reads `val` fields at fixed offsets **ignoring `fc_len`** (except names, 8.4). Extent edits are cached per inode (`ext4_fc_flush_extents`) and rewritten when the next tag names another inode or at TAIL (`journal.c:592-609`, 929-930) [T]. EXT4-VAL-FASTCOMMIT-027 (ranges then INODE): the order is the tag order; INODE last sets size/times after the mapping [T]. EXT4-VAL-FASTCOMMIT-024 (replay twice): the tags carry outcomes; e2fsck re-applies them to the current extent list (`ext4_modify_extent_list`, 493-567); equal ranges merge back to the same mapping [T by reading, run result U]. EXT4-GRD-FASTCOMMIT-045 (`fc_ino` 1..`s_inodes_count`): INODE tag: `ext2fs_read_inode_full` returns `EXT2_ET_BAD_INODE_NUM`, `errcode_to_errno` -> `-EFAULT`, `com_err` "while recovering journal" (771-774, 802); others not traced beyond the library calls [T/U].

### 8.2 ADD_RANGE / DEL_RANGE (808-853, 493-567)
`ext4_fc_read_extents` -> `e2fsck_read_extents` -> `ext2fs_read_inode` + `load_extents` (`extents.c:61-136, 320-347`); error returned = `-EFAULT` after `errcode_to_errno`. What `ext2fs_extent_open` does with a free inode's all-zero `i_block` was not read (EXT4-VAL-FASTCOMMIT-030 e2fsck side [U]). Decode: `e_pblk = ee_start + ee_start_hi << 32`, `e_len = ee_len`, `ee_len > 32768` -> `e_len - 32768` + UNINIT flag (`extent.c:1822-1831`): ee_len 32768 is a written 32768 (EXT4-VAL-FASTCOMMIT-008), 32769.. unwritten (EXT4-VAL-FASTCOMMIT-040); ee_len 0: `e_len 0` -> `ext4_modify_extent_list` removes the overlap and adds nothing (`if (add_ex.e_len && !del)`, 553) (EXT4-GRD-FASTCOMMIT-025, e2fsck: no mapping change but the overlap removal still runs with length 0: `ex_end(add) = e_lblk - 1`) [T]. `ee_start_hi` is used (EXT4-VAL-FASTCOMMIT-023). Overlap: remove/trim/split existing extents covering the range, then add (EXT4-VAL-FASTCOMMIT-027, 3705; freed blocks unmarked in the in-memory block bitmap `ext2fs_unmark_block_bitmap_range2`, 512-513, re-marked for the surviving list, 560-564) [T]. DEL_RANGE: `e_lblk`, `e_len` from the tag; len 0 -> nothing removed (a removed case: e2fsck passes `e_len 0` to the same function, the loop sees `ex_end = lblk - 1` and removes nothing past... exact behaviour on overlap with the previous extent: [U]). Long mappings = several tags (EXT4-VAL-FASTCOMMIT-029), each handled independently.

### 8.3 INODE (737-803)
`inode_len = 128`; when the fs inode size > 128: `extra_isize` from the **tag's** raw inode; `extra_isize < 4` or `> inode_size - 128` -> `EFSCORRUPTED` -> `-EFAULT` (750-761) [T]. Reads the on-disk inode (`inode_len` bytes), copies tag bytes `[0, 40)` and `[100, inode_len)` only (`i_block` kept from disk; `i_generation` onward from the tag), so **only `128 + extra_isize` bytes of the tag are used**, a longer tag (inline-data in-inode xattr area, EXT4-VAL-FASTCOMMIT-033) is not applied beyond that, the pre-5.16 short form (EXT4-VAL-FASTCOMMIT-011) behaves the same [T]. Fixup (716-735): inode has `EXTENTS_FL` and the on-disk `i_block` lacks the extent magic -> an empty header is written; `INLINE_DATA_FL` -> `i_block` copied from the tag. `i_blocks` recomputed by `ext2fs_count_blocks` (EXT4-VAL-FASTCOMMIT-015). Checksum: `ext2fs_inode_csum_set` returns 0 without touching fields when `metadata_csum` is off (`csum.c:701-702`) (EXT4-VAL-CSUM-001); with it, `i_checksum_lo`, and `_hi` when `i_extra_isize >= 4` are recomputed (`csum.c:704-712`) after the copy (EXT4-VAL-FASTCOMMIT-034: the tag's checksum bytes are overwritten) [T]. `i_links_count != 0` -> inode bitmap bit set, else cleared (793-796) (EXT4-FC-027). EXT4-VAL-FASTCOMMIT-010 (128-byte inode): `inode_len = 128`, no extra part [T].

### 8.4 CREAT / LINK / UNLINK (645-713, 619-643)
`tl_to_darg`: `dname_len = fc_len - 8` (**no lower bound**: `fc_len < 8` gives a negative length passed to `malloc/memcpy`), name copied and NUL-terminated (628-636) [T]. Names are not validated; `ext2fs_link`/`ext2fs_unlink` use `strlen(name)`, so a name with a NUL is cut there and a name with `/` is stored as is (`link.c:630`; `unlink.c:87`) (EXT4-VAL-FASTCOMMIT-021; EXT4-INV-FASTCOMMIT-006: pass 2 `check_name` flags `/` and NUL with `PR_2_BAD_NAME`, PROMPT_FIX, replacing them with `.`, `pass2.c:532-551`). Lengths 1 and 255 (EXT4-VAL-FASTCOMMIT-013, 038): no limit tested here.
- CREAT/LINK (`ext4_fc_handle_link_and_create`): flushes extents, reads inode `fc_ino`, picks the dirent type from `i_mode` (reg, dir, chr, blk, fifo, sock), **symlink: `return EXT2_FT_SYMLINK` (positive 7, no link made, no error, dname leaked)**, other (including mode 0, i.e. a free inode) -> `-EINVAL` (678-697) (EXT4-VAL-FASTCOMMIT-012 symlink left unattached; INV-FASTCOMMIT-2003: free `fc_ino` -> `-EINVAL`, out-of-range -> the read error, both `com_err "while recovering journal"`). Then `ext2fs_unlink(..., EXT2FS_UNLINK_FORCE)` (result ignored) and `ext2fs_link` (703-707): a same-named entry is removed first. A directory is only linked: **no `.`/`..` is created** (EXT4-VAL-FASTCOMMIT-012) [T].
- UNLINK: `ext2fs_unlink(dir, name, ino, 0)`: name compared by `strncmp` on exact bytes and the inode must match (`unlink.c:46-58`); **no match -> `EXT2_ET_DIR_NO_SPACE`, returned** (`unlink.c:98`; `journal.c:654-659` returns it despite the comment) -> `-EFAULT`, replay stops, "while recovering journal", valid cleared. So an UNLINK of a missing entry **aborts** e2fsck's replay (EXT4-VAL-FASTCOMMIT-013: not ignored as in the kernel) [T]. Byte comparison: casefold-different spelling does not match (EXT4-VAL-FASTCOMMIT-022), the ciphertext bytes of an encrypted directory match as plain bytes and the entry is removed (EXT4-FC-064). Hashed casefold link: `ext2fs_link` -> `dx_lookup` -> `ext2fs_dirhash2` (`link.c:91-130`, 408) — casefold folding in that hash not read [U].
- EXT4-VAL-FASTCOMMIT-028 (past form, CREAT/LINK in an encrypted directory with the plain name): e2fsck links the raw bytes with no key check; pass 2 `PR_2_BAD_ENCRYPTED_NAME` for a name shorter than 16 bytes (`pass2.c:557-559`, PROMPT_FIX) [T]; mount behaviour of the kernel is outside this reader.
- EXT4-VAL-FASTCOMMIT-013 (rename): three tags in order, each as above; a replaced name is a plain UNLINK that must exist (see UNLINK).

## 9. Orphan list (`release_orphan_inodes`, `super.c:509-583`)

### 9.1 Entry
Not run under N (`super.c:1297`). Returns 0 at once when `s_last_orphan == 0` and `orphan_present` clear (516-518) (a removed case no-change). Otherwise: `e2fsck_read_all_quotas` (loads usage **and limits** from the existing quota files, `super.c:266-292`); a failure -> `PR_0_QUOTA_INIT_CTX` (PROMPT_NULL, `PR_FATAL`) = abort (523-526). Then `s_last_orphan = 0` (always, "win or lose") (533-534). **`EXT2_ERROR_FS` set -> release the quota context and return 0 without touching the list or the orphan file** (542-546) (EXT4-ORPHAN-014: entries stay, `orphan_present` stays). Head `< EXT2_FIRST_INODE` or `> s_inodes_count` -> `PR_0_ORPHAN_ILLEGAL_HEAD_INODE` (message) and failure (548-552). Then the list loop, then the orphan file (`orphan_present && !orphan_file` -> failure, 565-567), then `e2fsck_write_all_quotas`. Failure of any step: `release_orphan_inodes` returns 1 and `check_super_block` clears `EXT2_VALID_FS` (1297-1300) [T]. The list is walked whether or not `has_journal` is set (EXT4-VAL-SUPER-004) and independent of `needs_recovery`. Journal replay (section 6) runs first, so a replayed superblock supplies `s_last_orphan` [T].
EXT4-ORPHAN-014 (list and file): list first (558-562), file second (564-570) [T].
Loop safety: after clearing an inode `i_dtime` holds the deletion time, a later revisit of it as a "next" reads a value `> s_inodes_count` and stops with `PR_0_ORPHAN_ILLEGAL_INODE` (no infinite loop on a cycle) [T, reasoning from 331-340, 351].

### 9.2 One inode (`release_orphan_inode`, 317-359)
Prints `PR_0_ORPHAN_CLEAR_INODE` ("Truncating" if `i_links_count` else "Clearing", PROMPT_NONE). `next_ino = i_dtime`; `next_ino != 0` and (`< EXT2_FIRST_INODE` or `> s_inodes_count`) -> `PR_0_ORPHAN_ILLEGAL_INODE`, return failure **before this inode is released** (333-340). `release_inode_blocks` (188-263):
- blocks: only `ext2fs_inode_has_valid_blocks2` inodes (fast symlink, inline data, empty regular files with no mapped blocks skip the walk, EXT4-VAL-SUPER-004, 964); `ext2fs_block_iterate3(BLOCK_FLAG_DEPTH_TRAVERSE)` with `release_inode_block` (82-181): out of fs range -> `PR_0_ORPHAN_ILLEGAL_BLOCK_NUM`, bit already clear -> `PR_0_ORPHAN_ALREADY_CLEARED_BLOCK`, both PROMPT_NONE, abort the walk and fail; one free per cluster (`last_cluster`, 106-109).
- `i_links_count != 0` = truncate: `truncate_block = ceil(i_size / bs)`, `truncate_offset = i_size % bs` (**32-bit `i_size` only**, 213), blocks at or past it freed and zeroed in the map (indirect blocks only when empty); the partial last block is **not** zeroed: it lies below `truncate_block` and is skipped (153), and the zeroing (159-165) only reaches block `truncate_block`, wholly past `i_size` and freed (audit wave 4) (EXT4-VAL-SUPER-005, 004: extents past `i_size`, written or not, are removed). `i_links_count == 0` = delete: all blocks freed in the bitmap, the mapping left as is.
- EA block: `ext2fs_adjust_ea_refcount3(-1)`; count 0 -> block freed; `i_file_acl` cleared (238-261), **for a truncate too**: a still-linked orphan loses its xattr block (EXT4-VAL-SUPER-004; audit wave 4); `EXT2_ET_BAD_EA_BLOCK_NUM` is treated as shared (count 1, 243-246). EA-inode references are **not** dropped here.
- Quota: each freed block (per cluster) `quota_data_sub(..., ctx->fs->blocksize)` (176-177, 254-255) — one **block**, not one cluster, per cluster; delete also `quota_data_inodes(-1)` (345-347) [T].
- links 0: `ext2fs_inode_alloc_stats2(-1)`, `ext2fs_set_dtime`, inode written; links > 0: `i_dtime = 0` (345-356). Then `*ino = next_ino`.
EXT4-VAL-SUPER-004/002/003/005/963/964: no PR code beyond the PROMPT_NONE message, state after = inode freed or truncated = fix-no-loss at the check level (an orphan with links 0 is the file the user deleted) [T].
Orphan list entries inside the orphan **file** call the same function (10.3).

## 10. Orphan file

### 10.1 Reading size and mapping
Pass 0 (`process_orphan_file`, 440-503): not read when `orphan_file` is clear (451-452). `ext2fs_read_inode(s_orphan_file_inum)`: the error test is `retval < 0` on an `errcode_t` (positive codes), so a read failure is **not caught** (459-465) [T, lead]. `EXT2_I_SIZE & (blocksize - 1)` -> `PR_0_ORPHAN_FILE_WRONG_SIZE` (message) and failure (466-470). **No maximum**: 513 blocks and more are accepted (EXT4-ORPHAN-014, 949); no minimum: size 0 -> `pd.blocks = 0`, the end-of-file callback (`blk 0`, `blockcnt == pd->blocks`) aborts quietly (397-399), nothing is processed, `orphan_present` cleared (EXT4-ORPHAN-014) [T]. `ext2fs_block_iterate3(DATA_ONLY | HOLE)` with `process_orphan_block`: reads via the block map or extents like any file; **unwritten extents** are reported like written (`block.c:467-469`) and the stored bytes are read (EXT4-ORPHAN-014); an interior hole (`blk == 0`, `blockcnt != pd->blocks`) -> `PR_0_ORPHAN_FILE_HOLE` (PROMPT_NONE) and abort — **extent-mapped files do not report interior holes at all** (`block.c:482-486`), so in an extent-mapped orphan file a missing block is skipped silently in pass 0 [T]. The orphan inode itself in pass 1: `ino == s_orphan_file_inum`: with the feature, non-regular -> `PR_1_ORPHAN_FILE_BAD_MODE` (PROMPT_CLEAR, PREEN_OK) sets `S_IFREG`; without the feature, nonzero links/blocks/`i_block[0]` -> `PR_1_ORPHAN_FILE_NOT_CLEAR` clears it (`pass1.c:1853-1878`) [T]. EXT4-ORPHAN-014 (not linked, ordinary number): `pass2.c:1461`, `pass4.c:213` exempt it [T]; EXT4-ORPHAN-014 (block-mapped): no difference.

### 10.2 Block layout
Entries per block `(blocksize - 8) / 4` (`ext2fs.h:2361-2365`), tail = last 8 bytes: `ob_magic` (le32) at `bs - 8`, `ob_checksum` at `bs - 4` (`ext2fs_orphan_block_tail`, 2367-2372) (EXT4-ORPHAN-014). `process_orphan_block` order: magic `!= EXT4_ORPHAN_BLOCK_MAGIC` -> `PR_0_ORPHAN_FILE_BAD_MAGIC` (message) + abort (410-414); then `ext2fs_orphan_file_block_csum_verify` (always true without `metadata_csum`, `orphan.c:276-277`): with it `crc32c(csum_seed, le32 ino, le32 generation, le64 blk, entries[0..n-1])` vs `ob_checksum` -> `PR_0_ORPHAN_FILE_BAD_CHECKSUM` + abort (415-419; `orphan.c:45-62`) (EXT4-ORPHAN-014; 011: nothing read when the feature is off, the stored value is left untouched) [T]. Abort = `pd->abort`, whole `process_orphan_file` returns 1 -> failure -> valid cleared; earlier blocks stay processed.

### 10.3 Entries
Each nonzero slot (`ino = le32(slot)`) -> `release_orphan_inode` (9.2); **`ino` is not range-checked** (the list head is, the file slots are not): `e2fsck_read_inode_full` of an invalid number fails with `fatal_error` = abort (`util.c:505-517`) [T]. After each block the slots are zeroed, `ob_checksum` recomputed **only with `metadata_csum`** (420-433) and the block written (EXT4-ORPHAN-014, 020, 2250: zero slots are skipped with `continue`, scanning goes on to every block, 421-423). When no block aborted: `orphan_present` cleared (497-498) (EXT4-ORPHAN-014: a file of zero entries clears the flag at once) [T].

### 10.4 Pass 6 check/reinit (`unix.c:1975-2037`, `super.c:585-712`)
Runs **also under N** (no READONLY test), but under N every question is answered no. When `orphan_file` is set:
1. `!has_journal` and `PR_6_ORPHAN_FILE_WITHOUT_JOURNAL` (PROMPT_CLEAR, PREEN_OK): `ext2fs_truncate_orphan_file`, clear `orphan_file`, mark dirty, `goto check_quotas` (skips 2-3). `s_orphan_file_inum` and `orphan_present` are not touched here (lead). Entries are processed earlier in the same run (9.1) (EXT4-ORPHAN-014: orphan file truncated = fix-discards-data of nothing live; the entries were released first unless `ERROR_FS` was set).
2. `check_init_orphan_file`: `EXT2_I_SIZE % bs != 0` -> `PR_6_ORPHAN_FILE_WRONG_SIZE` (message) return 1. Builds an expected **clean block** (zeros + `ob_magic`, + csum for that block with `metadata_csum`), iterates (`reinit_orphan_block`): a hole (not at the end) -> `PR_6_ORPHAN_FILE_HOLE` (message), abort -> return 1; for each block read and `memcmp` with the clean block **over the whole block**: differs -> `PR_6_ORPHAN_BLOCK_DIRTY` (PROMPT_CLEAR, PREEN_OK) once; yes: this block and **every later block** are overwritten with clean blocks (`pd->clear = 1`, 626-642); no: abort -> return 1. Return 2 when at least one block was rewritten (707-708).
3. `ret == 2` -> clear `orphan_present` (no prompt). `ret == 0` and `orphan_present` -> `PR_6_ORPHAN_PRESENT_CLEAN_FILE` (PROMPT_CLEAR, PREEN_OK|NO_OK|NOMSG) clears it. `ret == 1` -> `PR_6_ORPHAN_FILE_CORRUPTED` (PROMPT_RECREATE, PREEN_OK): truncate the orphan file and `ext2fs_create_orphan_file(ext2fs_default_orphan_file_blocks)`; refused when `ctx->invalid_bitmaps` (`PR_6_ORPHAN_FILE_BITMAP_INVALID`).
4. `orphan_file` clear but `orphan_present` set -> `PR_6_ORPHAN_PRESENT_NO_FILE` (PROMPT_CLEAR, PREEN_OK) clears the flag.
Consequences: a **wrong magic, wrong checksum (with `metadata_csum`), non-zero `ob_checksum` without `metadata_csum`, or any nonzero slot** = `PR_6_ORPHAN_BLOCK_DIRTY` (EXT4-ORPHAN-014, 931, 932). Entries still in a block at that point are dropped without being processed (pass 0 already reported magic/checksum problems and ended orphan processing at the bad block, 10.2) = fix-discards-data. Under `ERROR_FS` pass 0 skips the entries (9.1), pass 6 blank them (EXT4-ORPHAN-014) [T]. A block that is clean (all slots zero, valid tail) = no-change (EXT4-ORPHAN-014, 2504) [T].

### 10.5 `orphan_present` flag logic
`check_if_skip` does not skip when both `orphan_file` and `orphan_present` are set (`unix.c:374-376`) [T]. The compat feature value is accepted (`ext2fs.h:714`, `750`).

### 10.6 Orphan file without a journal (EXT4-ORPHAN-014)
10.4 step 1. The kernel part of the record is outside this reader.

### 10.7 Sizes e2fsck writes (EXT4-ORPHAN-014, 2500, 2501, 2502)
e2fsck only **creates** an orphan file in `PR_6_ORPHAN_FILE_CORRUPTED` via `ext2fs_default_orphan_file_blocks` (`orphan.c:224-234`): `num_blocks < 131072` -> 32; `< EXT4_DEFAULT_ORPHAN_FILE_SIZE` (`2 << 20`) -> `num_blocks / blocksize`; else `EXT4_DEFAULT_ORPHAN_FILE_SIZE / blocksize` = `2 << 20 / blocksize` = `2 << (20 / blocksize)` = 2; rounded up to cluster (`EXT2FS_CLUSTER_MASK`). `ext2fs_create_orphan_file` clamps with `num_blocks * blocksize > 8 << 20` -> `8 << 20 / blocksize` = `8 << (20/blocksize)` = 8 (`orphan.c:167-168`; `ext2fs.h:1822-1823`) [T, from the macro text]. Reading any size: 10.1.

## 11. Quota inodes and superblock fields

### 11.1 `e2fsck_validate_quota_inodes` (`quota.c:100-127`)
For each of the three `s_*_quota_inum`, regardless of the `quota` feature and of N: nonzero and in {1, 2, 5, 6, 7, 8, 9, 10} (`BAD`, `ROOT`, `BOOT_LOADER`, `UNDEL_DIR`, `RESIZE`, `JOURNAL`, `EXCLUDE`, `REPLICA`) or `> s_inodes_count` -> `PR_0_INVALID_QUOTA_INO` (PROMPT_FIX, flags 0: **P halts**); yes: field set to 0. **3 and 4 are never rejected in any slot** (user slot 4, group slot 3, project slot 3 or 4 all pass), nor are inodes 11 up to `s_inodes_count` [T] (EXT4-INV-QUOTA-001 first outcome). The second and third outcomes of that record (`PR_1_QUOTA_INODE_NOT_CLEAR`, `PR_5_BLOCK_RANGE_UNUSED`) belong to the inode left behind (pass 1, 11.3, and pass 5 releasing its blocks).

### 11.2 Quota feature and the fields
Quota feature clear: nothing in e2fsck zeroes the fields (`quota_sb_inump` users: `quota.c:85,92,110,123`, `pass1.c:1185`, `unix.c:2043`, `super.c:280`) [T]. Quota feature set: `qctx` dicts for nonzero fields (`mkquota.c:309-327`); a removed case (all fields 0): no dict, pass 6 loop skips each type (`unix.c:2043-2044`): no-change, no file created [T]. EXT4-QUOTA-001 (only user): one dict. EXT4-QUOTA-001/005 (project field): `quota_type2inum(PRJQUOTA)` = `s_prj_quota_inum` (`quotaio.c:60-61`): never "hidden" (11.4), never counted as a file (13.2). EXT4-VAL-INODE-019/007: project feature plays no part in e2fsck's quota code; project usage is accumulated whenever the inode is larger than 128 bytes (`mkquota.c:255-258`) and a project dict exists [T].
a removed case: first form (fields 3/4, feature clear, inodes zero): reserved-inode branch of pass 1 finds nothing to clear, validate passes: no-change. Second form (`s_prj_quota_inum` set, quota on, project off): the quota file for the project type is a normal dict/compare target; usage is computed from stored `i_projid` regardless of the project feature (`mkquota.c:260-275` `get_qid`) [T].

### 11.3 Pass 1 on reserved quota inodes (`pass1.c:1826-1852`, 1170-1205)
`quota_inum_is_reserved(ino)`: `ino` is 3, 4 or `s_prj_quota_inum` (any number, including an ordinary file) [T]. For such an inode:
- `quota` feature set **and** `quota_inum_is_super` (some `s_*_quota_inum == ino`): inode marked used; not regular -> `PR_1_QUOTA_BAD_MODE` (PROMPT_CLEAR, PREEN_OK) sets `i_mode = S_IFREG` (permission bits 0); `check_blocks` (usual size / `i_blocks` checks) and **`continue`**: no other inode test runs. Flags (IMMUTABLE, EXTENTS), link count, 0600, `i_size` vs the quota header are **not checked** (EXT4-QUOTA-001, 009, 014; EXT4-INV-QUOTA-002) [T].
- Else (feature clear, or not named): inode marked used; `i_links_count || i_blocks || i_block[0]` -> `PR_1_QUOTA_INODE_NOT_CLEAR` (PROMPT_CLEAR, PREEN_OK) `memset(inode, 0)` (**discards the file**); an all-zero inode: nothing (a removed case: links 1, no blocks -> still cleared, nothing lost; with a header/blocks -> blocks lost, freed in pass 5; EXT4-INV-QUOTA-015: same, plus `PR_5_BLOCK_RANGE_UNUSED` message lines (latch, PREEN_OK) when its blocks are released). A live ordinary file that `s_prj_quota_inum` names while the feature is clear is cleared the same way [T, lead].
a removed case (inode 3/4 zeroed, sb still names it): `PR_1_QUOTA_BAD_MODE` sets `S_IFREG`, `check_blocks` finds no blocks; pass 6 cannot open (`check_file` needs 8 header bytes, size 0): `PR_6_UPDATE_QUOTAS` (13.1) rewrites. Pass 4 does not complain about link count 0 (`pass4.c:212-213`) [T].
EXT4-INV-QUOTA-011 (file shorter than 32 bytes): pass 1 `PR_1_BAD_I_SIZE` (PROMPT_FIX, PREEN_OK) is raised only when `i_size < last_init_lblock * blocksize` (`pass1.c:3651-3655`, `3667-3672`: sets `i_size = (last_block+1)*bs`), i.e. not for a one-block file; otherwise pass 6 sees `v2_init_io` fail on the 24-byte info read (12.2) -> `PR_6_UPDATE_QUOTAS` [T].

### 11.4 Hiding visible quota files (`e2fsck_hide_quota`, `quota.c:19-98`)
Not under N; needs the `quota` feature. For each type `pctx.ino = s_*_quota_inum`; `ino != 0 && ino != quota_type2inum(qtype)` (3 user, 4 group, `s_prj_quota_inum` itself for project -> never differs) -> `PR_0_HIDE_QUOTA` (PROMPT_NONE, PREEN_OK) then `move_quota_inode`: reads bitmaps, reads the old inode, sets `links 1`, `mode S_IFREG|0600`, `flags = IMMUTABLE` plus **`EXTENTS_FL` whenever the fs has the extents feature even if the old inode is block-mapped** (`quota.c:41-45`), `ext2fs_write_new_inode(to_ino)` (`i_block` copied as is), then `ext2fs_unlink(root, "aquota.user"|"aquota.group", from_ino, 0)` and only then frees and zeroes the old inode; on unlink failure the function returns after `to_ino` was written (old inode, entry and the new reserved inode share blocks), the `continue` leaves the sb field unchanged (`quota.c:90-91`) [T]. Success: `s_*_quota_inum = 3/4` (92) = EXT4-QUOTA-001 (fix-no-loss), a removed case (the repeat of the move overwrites inode 3/4 from the still-valid old inode, then unlinks the entry that is still there). The names are fixed by `quota_get_qf_name(qtype, QFMT_VFS_V1)` = `aquota.user` / `aquota.group` (`quotaio.c:23-34, 71-79`): a file with any other name is moved but not unlinked (shared blocks, dup-block pass 1B follows) [T].
Before this, an orphan list (9.1) has already rewritten the quota files through the reserved inodes (`quota_write_inode` writes to `quota_type2inum`, sets the sb field to 3/4): with a visible file the old inode keeps its directory entry and is no longer named (lead).
EXT4-QUOTA-001/012/013 (visible journaled quota files, vfsold/v0 names `quota.user`, `aquota.*` outside the sb fields): e2fsck has no code for quota files that are not named by `s_*_quota_inum` (only the fixed `aquota.*` unlink name in 11.4): **not covered**.

### 11.5 Quota feature and project cases
EXT4-QUOTA-001 (user and group): two dicts; EXT4-QUOTA-001: three. Nothing checks the hidden inode numbers beyond 11.1 and 11.3.

## 12. Quota file contents (`quota_file_open`, `quotaio.c:188-269`; `quotaio_v2.c`, `quotaio_tree.c`)

### 12.1 Open path
`fmt == -1` -> `QFMT_VFS_V1` always (200-201). `ext2fs_read_bitmaps`; `ext2fs_file_open(qf_ino)` (any inode number; no mode test here); `v2_check_file` then `v2_init_io`; any failure -> `err = EIO` (248-259). Reads are through `ext2fs_file_read` (limited by `i_size`): a hole or an **unwritten extent reads as zeros** (`fileio.c:214-232`, 141-156 for write) and a block past `i_size` reads zero-padded (`quotaio_tree.c:62-72`) (EXT4-INV-QUOTA-014, EXT4-QUOTA-001: block-mapped file read the same) [T].

### 12.2 Header and info (`v2_check_file` 212-233, `v2_init_io` 238-293)
Order [T]: header 8 bytes read short -> fail; `be32(magic) == expected magic of the type` (i.e. the file is big-endian) -> fail ("wrong endianness"); `le32(version)` not 0 and not 1 -> fail. **The little-endian magic is never compared** (EXT4-INV-QUOTA-004: not-detected, any other magic accepted). Version 0 = 48-byte entries (`v2r0`), version 1 = 72-byte entries (`v2r1`) (`quotaio_v2.h`); **version 0 is accepted** (EXT4-INV-QUOTA-006: e2fsck reads it, no problem by itself; a rewrite converts to version 1). Info at offset 8, 24 bytes (`dqi_bgrace, dqi_igrace, dqi_flags, dqi_blocks, dqi_free_blk, dqi_free_entry`) short -> fail; `dqi_flags` masked with 0 (never examined). Sanity: `filesize > 2^31` (`1U << 31`, **strictly greater**: 2 GiB exactly passes, a removed case), or `dqi_blocks > (filesize + 1023) >> 10` (a longer file is fine, a removed case), or `dqi_free_blk >= dqi_blocks`, or `dqi_free_entry >= dqi_blocks` (so `dqi_blocks == 0` always fails) -> fail with a `log_err` text (273-290). EXT4-INV-QUOTA-007, 3452, 007: fail = `EIO` = 13.1 rewrite [T].

### 12.3 Tree walk (`qtree_scan_dquots`, `quotaio_tree.c:594-687`)
Depth 4 (`QT_TREEDEPTH`), root block 1 (`QT_TREEOFF`), 1024-byte blocks (`QT_BLKSIZE`), 256 slots per block (`le32`). Slots at non-leaf levels: nonzero -> `check_reference` (`blk >= dqi_blocks` -> fail, whole scan returns -1) and recurse; at the leaf level **every** slot is checked (zero passes because `dqi_blocks >= 1`), nonzero slots whose data block is not yet in a bitmap are reported once (a block named by two parents is read once; the recursion depth is fixed at 4, so a slot that names an ancestor is just read one level down, no infinite loop; EXT4-INV-QUOTA-009: not detected as such) (594-646). Data block: `dqdh_entries` is returned as a count and never used; entries `(1024 - 16) / entry_size` (21 for v0, 14 for v1), each skipped if all `entry_size` bytes are zero; `dqdh_next_free`, `dqdh_prev_free`, `dqdh_entries` limits and the free lists are **never read** (EXT4-INV-QUOTA-010, 4000: not-detected; a removed case..029 are writer-side layout: the reader sees only the entries). Entry id is the stored `dqb_id`, **not the tree path** (`v2r0/1_disk2memdqblk` 47, 109): an entry in the wrong branch with the right `dqb_id` is read as that id (EXT4-INV-QUOTA-013); the all-zero-fields-itime-1 pattern is mapped back to `itime 0` (a removed case; `quotaio_v2.c:62-65, 124-127`). Fail (-1) from the scan: `quota_compare_and_update` sets `*usage_inconsistent = 1`, `goto out_close_qh`, and its `err` is overwritten by the `quota_file_close` result: it returns **0 with `needs_writeout` = 1** (`mkquota.c:650-655, 669-675`) [T].
Block numbers in KiB units, not fs blocks (a removed case: `blk << 10` offsets). Limits above 32 bits in version 1 are read as 64-bit (a removed case, 4261: `dqb_ihardlimit` stored `le64`); version 0 entries are `le32` limits [T]. Tree depth/quota-4 shape (a removed case: `get_index` takes bytes of `id` from the top, `quotaio_tree.c:51-54`) is used by writers and by `find_dqentry`, not by the scan e2fsck uses to compare.

### 12.4 Records whose layout is writer-only
a removed case (v1 header + info: e2fsck's own writer writes magic `INITQMAGICS[type]`, version 1, flags 0, grace `MAX_DQ_TIME`/`MAX_IQ_TIME` = 604800, `dqi_blocks = QT_TREEOFF + 1`, `quotaio_v2.c:298-331`), 024, 025, 027, 028, 029, 031, 4262: how e2fsck reads them is 12.3; how they were produced is outside this reader.

## 13. Quota usage comparison and rewrite

### 13.1 Compare (`unix.c:2038-2059`, `mkquota.c:626-678`)
Only when `ctx->qctx && !ctx->invalid_bitmaps`; per type with `s_*_quota_inum != 0`. `quota_compare_and_update(qctx, qtype, &needs_writeout)`: `quota_file_open` fails (12.1/12.2) -> returns that error; else scan the file: for each on-disk entry `get_dq(dict, id)` (creates a zero entry when the id was not counted), sets `DQF_SEEN`; **inconsistent if `dqb_curspace` or `dqb_curinodes` differ** between the computed value and the file (stderr "[QUOTA WARNING] Usage inconsistent for ID"), limits (`ihard, isoft, bhard, bsoft`) copied **from the file** into the dict; afterwards every computed id never seen -> "Missing quota entry ID", inconsistent. Then `(retval || needs_writeout) && fix_problem(PR_6_UPDATE_QUOTAS)` (PROMPT_NULL, PREEN_OK): yes -> `quota_write_inode(1 << qtype)`; failure -> `PR_6_WRITE_QUOTAS` (PROMPT_NULL, flags 0). N: no write; the valid flag cleared by the declined question [T].
`quota_write_inode` (`mkquota.c:165-233`): `quota_file_create` (`quotaio.c:312-379`): inode number = `quota_type2inum` (a **new** ordinary inode only for a project type whose field is 0, 324-330); `quota_inode_init_new`: `EXT2_I_SIZE != 0` -> `quota_inode_truncate` (reserved numbers: `ext2fs_punch` all blocks, zero the inode, `quotaio.c:117-135`), then a fresh inode (links 1, `0600`, IMMUTABLE, EXTENTS if the feature, atime/ctime/mtime = now) (271-307); `v2_new_io` writes a **version 1** file with default grace times; every entry in the dict is committed (`write_dquots` -> `update_grace_times` -> `v2_commit_dquot`: an entry with zero usage and zero limits is **not written**, `quotaio_v2.c:361-371`); the sb field is set to the inode number (`quota_set_sb_inum`). So a rewrite: keeps limits only if the old file was readable (13.1), resets `dqi_bgrace/igrace` to one week, drops idle entries, recomputes `dqb_btime/itime` from limits (`quotaio.c:84-106`), always writes version 1 / 1 KiB blocks [T].
Classification by input: usage mismatch, missing/extra entries, entries written by a past writer (EXT4-INV-QUOTA-003; a removed case, 660, 743) = `PR_6_UPDATE_QUOTAS` with the file readable: limits kept, grace times and format rewritten = fix-no-loss; **unreadable file** (EXT4-INV-QUOTA-005, 009, 010, 3452, 8160 for blocks that carried tree/entry blocks) = same prompt, limits and grace lost = fix-discards-data. EXT4-INV-QUOTA-006 (version 0): accepted, no prompt unless usage differs. No other problem code exists for quota content.

### 13.2 What is counted (pass 1, `pass1.c:3598-3609`; `mkquota.c:389-470`)
`quota_data_add(inode, pb.num_blocks * EXT2_CLUSTER_SIZE)` and `quota_data_inodes(inode, ea_ibody_inodes + ea_block_inodes + 1)` for an inode with `i_links_count != 0` that reached `check_blocks` when: `ino != quota_type2inum(PRJQUOTA)` (= `s_prj_quota_inum`, which is 0 when the field is 0, so every inode passes that test), `ino != s_orphan_file_inum`, (`ino == EXT2_ROOT_INO` or `ino >= EXT2_FIRST_INODE`), and not `EXT4_EA_INODE_FL`. `pb.num_blocks` counts clusters of data + metadata + the EA block (+ in-inode EA-inode value blocks, `pass1.c:314-370, 3482-3509`) so **space is in clusters x cluster size, not `i_blocks`** (a removed case, 685: one byte on a 64 KiB cluster is 65536; extent-tree and xattr blocks counted). Reserved inodes below `s_first_ino` (including 3, 4, 7, 8) are not counted; the project quota inode and the orphan file inode are not (a removed case, 018); a removed case (the form where the project file was counted): a mismatch for its owner id. EA inodes: referencing inodes get `1 + EA inodes` inodes and the cluster-rounded value blocks per reference; the EA inode adds nothing (a removed case). Id: `inode_uid`, `inode_gid`, and `i_projid` only when `i_extra_isize` covers it, else **0**; PRJQUOTA is skipped altogether for 128-byte inodes (a removed case; `mkquota.c:260-275, 255-258, 404-405`). `i_projid = 0xffffffff` is charged to id 4294967295 with no special case (EXT4-VAL-INODE-027) [T]. (tune2fs/mke2fs's `quota_compute_usage`, `mkquota.c:472-524`, uses `i_blocks << 9` with the same exclusions; e2fsck does not call it.)
Orphan release adjusts the **loaded file usage** (not recomputed) and rewrites all quota files (9.1, 9.2); the later pass-6 compare then runs against that rewritten file [T].

### 13.3 Not checked
Quota file `dqi_flags`, entry `dqb_pad`, `dqdh_*` header fields, free lists (12.3), header magic (12.2), grace-time values on disk, inode number of the file against the fields beyond 11.1.

## 14. What this reader reads without a check (fields named by the inputs)
| Field / structure | Where used | Pointer |
|---|---|---|
| `s_head`, `s_first` range, `s_sequence`, `s_start` range | never read / used as is | 3.1, 5.1 |
| journal sb vs fs features, `s_nr_users == 1`, `s_users[]`, `s_uuid` | not compared | 3.1, 3.3 |
| `s_jnl_blocks[15]/[16]` vs inode size, `s_jnl_backup_type` other than 0/1 | not compared | `journal.c:1788-1790` |
| tag `t_blocknr` range, UUID bytes after a tag, revoke block numbers | used as is | 5.3, 5.7 |
| FC tag `fc_len`, name length, `fc_ino` ranges (except the INODE tag), TAIL `fc_len`, PAD content | used as is | 7.2, 8 |
| FC ADD_RANGE extent contents (length, start) | decoded, not range checked | 8.2 |
| orphan-file slot values | not range checked | 10.3 |
| orphan file `i_size` upper bound, `s_orphan_file_inum` validity | not checked (the inode read error is not caught) | 10.1 |
| quota header magic, `dqi_flags`, `dqdh_*`, free lists | not checked | 12.2, 12.3 |
| quota inode flags (IMMUTABLE/NOATIME/EXTENTS), mode bits, link count | not checked for named reserved inodes | 11.3 |

## 15. Index: record ID -> section

Sections refer to the numbered sections above. `not covered` = the e2fsck code read does not state the outcome or the record is about another program; the reason follows.

| ID | Section |
|---|---|
| EXT4-VAL-FASTCOMMIT-015 | 7.1 |
| EXT4-VAL-FASTCOMMIT-015 | 7.1 |
| EXT4-VAL-FASTCOMMIT-015 | 7.1, 2.3 |
| EXT4-VAL-FASTCOMMIT-039 | 7.1 |
| EXT4-VAL-FASTCOMMIT-015 | 7.1 |
| EXT4-VAL-FASTCOMMIT-015 | 7.1 |
| a removed case | 5 (head), 7.1 |
| EXT4-VAL-FASTCOMMIT-001 | 7.1 |
| EXT4-VAL-FASTCOMMIT-002 | 7.2 (last row) |
| EXT4-VAL-FASTCOMMIT-015 | 7.2 step 5 |
| EXT4-VAL-FASTCOMMIT-003 | 7.2 step 4, 8.1 |
| EXT4-VAL-FASTCOMMIT-015 | 7.2 step 4 |
| EXT4-VAL-FASTCOMMIT-004 | 7.2 |
| EXT4-VAL-FASTCOMMIT-005 | 7.2 step 5 and table |
| EXT4-VAL-FASTCOMMIT-017 | 7.2 |
| EXT4-VAL-FASTCOMMIT-006 | 7.2 |
| EXT4-VAL-FASTCOMMIT-007 | 7.2 |
| EXT4-VAL-FASTCOMMIT-027 | 8.2 |
| EXT4-VAL-FASTCOMMIT-040 | 8.2 |
| EXT4-VAL-FASTCOMMIT-008 | 8.2 |
| EXT4-VAL-FASTCOMMIT-029 | 8.2 |
| EXT4-VAL-FASTCOMMIT-009 | 8.2 |
| EXT4-VAL-FASTCOMMIT-015 | 8.3 |
| EXT4-VAL-FASTCOMMIT-010 | 8.3 |
| EXT4-VAL-FASTCOMMIT-033 | 8.3 |
| EXT4-VAL-FASTCOMMIT-011 | 8.3 |
| EXT4-FC-027 | 8.3 |
| EXT4-VAL-FASTCOMMIT-015 | 8.4 |
| EXT4-VAL-FASTCOMMIT-012 | 8.4 |
| EXT4-VAL-FASTCOMMIT-012 | 8.4 |
| EXT4-VAL-FASTCOMMIT-013 | 8.4 |
| EXT4-VAL-FASTCOMMIT-013 | 8.4 (UNLINK) |
| EXT4-VAL-FASTCOMMIT-013 | 8.4 |
| EXT4-VAL-FASTCOMMIT-013 | 8.4 |
| EXT4-VAL-FASTCOMMIT-014 | 8.4 |
| EXT4-VAL-FASTCOMMIT-027 | 8.1 |
| EXT4-VAL-FASTCOMMIT-037 | 7.2 |
| EXT4-VAL-FASTCOMMIT-015 | 7.2, 7.3 |
| EXT4-VAL-FASTCOMMIT-016 | 7.2 |
| EXT4-VAL-FASTCOMMIT-017 | 7.2 |
| EXT4-DMG-FASTCOMMIT-018 | 7.2 (table row 2) |
| EXT4-VAL-FASTCOMMIT-019 | 7.1 |
| EXT4-VAL-FASTCOMMIT-015 | 7.1 |
| EXT4-VAL-FASTCOMMIT-015 | 7.1, 3.1 row 15 |
| a removed case | not covered: the first read-write mount that adds the journal bit is a kernel action; e2fsck gating is in 7.1 |
| EXT4-VAL-FASTCOMMIT-020 | 5.1 (wrap) |
| EXT4-VAL-FASTCOMMIT-021 | 8.4 |
| EXT4-VAL-FASTCOMMIT-022 | 8.4 |
| EXT4-VAL-FASTCOMMIT-019 | 7.1 |
| EXT4-VAL-FASTCOMMIT-023 | 8.2 |
| EXT4-VAL-FASTCOMMIT-034 | 8.3 |
| EXT4-VAL-FASTCOMMIT-015 | 7.1 |
| EXT4-VAL-FASTCOMMIT-024 | 8.1 |
| EXT4-VAL-FASTCOMMIT-005 | 7.2 |
| EXT4-VAL-FASTCOMMIT-027 | 8.2 |
| EXT4-CHK-FASTCOMMIT-041 | 7.2 step 4 and table |
| EXT4-VAL-CSUM-001 | 8.3 |
| EXT4-GRD-FASTCOMMIT-025 | 8.2 |
| a removed case | 8.2 |
| EXT4-VAL-FASTCOMMIT-026 | 7.2 |
| EXT4-VAL-FASTCOMMIT-030 | 8.2 (open point) |
| EXT4-FC-062 | 7.1 |
| EXT4-VAL-FASTCOMMIT-027 | 8.2 |
| EXT4-FC-064 | 8.4 |
| EXT4-VAL-FASTCOMMIT-028 | 8.4 |
| EXT4-VAL-JOURNAL-001 | 2.2 |
| EXT4-VAL-JOURNAL-021 | 2.2 |
| EXT4-JOURNAL-003 | 4.5 |
| EXT4-VAL-JOURNAL-002 | 4.1 |
| EXT4-VAL-JOURNAL-049 | 2.3 |
| EXT4-VAL-JOURNAL-003 | 2.3 |
| EXT4-VAL-JOURNAL-004 | 2.3, 3.3 |
| EXT4-JOURNAL-083 | 3.3 |
| EXT4-VAL-JOURNAL-005 | 3.2 |
| EXT4-VAL-JOURNAL-006 | 3.1 |
| EXT4-VAL-JOURNAL-018 | 5.7 |
| EXT4-VAL-JOURNAL-011 | 5.3 |
| EXT4-VAL-JOURNAL-007 | 5.3 |
| EXT4-VAL-JOURNAL-008 | 5.6 |
| EXT4-VAL-JOURNAL-020 | 5.6 |
| EXT4-VAL-JOURNAL-009 | 5.4, 5.5, 5.6 |
| EXT4-JOURNAL-017 | 5.4, 5.5, 5.6 |
| EXT4-VAL-JOURNAL-010 | 5.3 |
| EXT4-VAL-JOURNAL-011 | 5.3 |
| EXT4-VAL-JOURNAL-052 | 5.3 |
| EXT4-VAL-JOURNAL-009 | 5.3 |
| EXT4-VAL-JOURNAL-012 | 5.3 |
| EXT4-JOURNAL-017 | 5.3 |
| EXT4-VAL-JOURNAL-010 | 5.3 |
| EXT4-VAL-JOURNAL-013 | 5.3 |
| EXT4-VAL-JOURNAL-014 | 5.3 |
| EXT4-VAL-JOURNAL-015 | 5.3 |
| EXT4-VAL-JOURNAL-039 | 5.7 |
| EXT4-VAL-JOURNAL-016 | 5.7 |
| EXT4-VAL-JOURNAL-018 | 5.7 |
| EXT4-VAL-JOURNAL-017 | 5.7 |
| EXT4-VAL-JOURNAL-018 | 5.7 |
| EXT4-VAL-JOURNAL-019 | 5.7 |
| EXT4-VAL-JOURNAL-045 | 5.2 |
| EXT4-VAL-JOURNAL-010 | 5.6 |
| EXT4-VAL-JOURNAL-020 | 5.6 |
| a removed case | 3.5 |
| a removed case | 3.5 |
| EXT4-VAL-JOURNAL-021 | 5.2 |
| EXT4-VAL-JOURNAL-021 | 5.2 |
| EXT4-VAL-JOURNAL-041 | 5.2 |
| EXT4-VAL-JOURNAL-022 | 5.1 |
| EXT4-VAL-JOURNAL-023 | 5 (head), 4.1 |
| EXT4-VAL-JOURNAL-051 | 4.4 |
| EXT4-VAL-JOURNAL-024 | 5.2 |
| EXT4-VAL-JOURNAL-033 | 5.1, 5.2 |
| EXT4-VAL-JOURNAL-021 | 2.2 step 4, 3.6 |
| EXT4-VAL-JOURNAL-025 | 3.6 |
| EXT4-VAL-JOURNAL-010 | 5.3 |
| EXT4-VAL-JOURNAL-044 | 6.2 |
| EXT4-VAL-JOURNAL-030 | 5.6 |
| EXT4-VAL-JOURNAL-031 | 5.6 |
| EXT4-VAL-JOURNAL-020 | 5.6 |
| EXT4-VAL-JOURNAL-032 | 5.6 |
| EXT4-VAL-JOURNAL-033 | 5.1, 5.2 |
| EXT4-VAL-JOURNAL-034 | 5.2 |
| EXT4-VAL-JOURNAL-002 | 4.1 step 1 |
| a removed case | 2.2 (backup absent), 4.2, 4.5 |
| EXT4-JOURNAL-083 | 3.3 |
| EXT4-VAL-JOURNAL-035 | 5.7 |
| EXT4-VAL-JOURNAL-037 | 5.3 |
| EXT4-VAL-JOURNAL-001 | 2.2 |
| EXT4-VAL-JOURNAL-006 | 2.5 |
| EXT4-VAL-JOURNAL-006 | 3.6, 4.2 |
| a removed case | 5.2 |
| EXT4-VAL-JOURNAL-051 | 4.4 |
| EXT4-VAL-JOURNAL-001 | 2.2 |
| EXT4-VAL-EXTENT-005 | 2.4 |
| EXT4-VAL-JOURNAL-038 | 2.2, 2.4 |
| EXT4-VAL-JOURNAL-025 | 2.5 |
| EXT4-VAL-JOURNAL-025 | 2.5 |
| EXT4-VAL-JOURNAL-025 | 2.2 step 5, 2.5 |
| EXT4-VAL-JOURNAL-042 | 4.6 |
| EXT4-VAL-EXTENT-001 | 4.6 |
| EXT4-VAL-JOURNAL-005 | 3.1 (not tested: journal format vs fs features) |
| EXT4-VAL-JOURNAL-005 | 3.1 (same) |
| EXT4-JOURNAL-083 | 3.3 |
| EXT4-VAL-JOURNAL-005 | 3.2 (V1 with nonzero `s_nr_users` is cleared; otherwise `s_num_fc_blks` ignored), 3.1 |
| EXT4-JOURNAL-099 | 3.6 |
| EXT4-VAL-JOURNAL-004 | 3.6, 2.3 |
| EXT4-VAL-JOURNAL-045 | 5.2, 5.7 |
| EXT4-VAL-JOURNAL-037 | 5.3 |
| a removed case | 5.4 |
| EXT4-VAL-JOURNAL-026 | 5.7 |
| EXT4-VAL-JOURNAL-014 | 5.3 |
| a removed case | 5.2 |
| a removed case | 5.2 |
| EXT4-VAL-JOURNAL-046 | 5.2 |
| EXT4-VAL-JOURNAL-021 | 5.2 |
| EXT4-VAL-JOURNAL-045 | 5.7 |
| EXT4-JOURNAL-099 | 3.5 |
| EXT4-CSUM-008 | 2.3 |
| EXT4-VAL-JOURNAL-004 | 3.3 |
| EXT4-VAL-JOURNAL-003 | 3.3 |
| EXT4-VAL-JOURNAL-042 | 4.5 |
| EXT4-VAL-JOURNAL-027 | 2.4 |
| a removed case | 3.6 |
| EXT4-BIGALLOC-001 | 2.5 |
| EXT4-VAL-JOURNAL-028 | 2.2 (`blk64_t` physical blocks via `ext2fs_bmap2`; `jbd2_journal_bmap` keeps 64 bits) |
| EXT4-VAL-JOURNAL-029 | 3.4 |
| EXT4-VAL-SUPER-004 | 9.2 |
| EXT4-VAL-SUPER-004 | 9.1, 9.2 |
| EXT4-VAL-SUPER-005 | 9.2 |
| EXT4-VAL-SUPER-005 | 9.2 |
| EXT4-VAL-SUPER-004 | 9.2 |
| EXT4-ORPHAN-014 | 9.1 |
| EXT4-ORPHAN-014 | 10.1 |
| EXT4-ORPHAN-014 | 10.1 |
| EXT4-ORPHAN-014 | 10.2 |
| EXT4-ORPHAN-014 | 10.2 |
| EXT4-ORPHAN-014 | 10.2 |
| EXT4-ORPHAN-014 | 10.1 |
| EXT4-ORPHAN-014 | 10.1 |
| EXT4-ORPHAN-014 | 10.3 |
| EXT4-ORPHAN-014 | 10.3 |
| EXT4-ORPHAN-014 | 10.3 |
| EXT4-ORPHAN-014 | 10.4 step 1, 10.6 |
| EXT4-ORPHAN-014 | 10.3 |
| EXT4-ORPHAN-014 | 10.7 |
| EXT4-ORPHAN-014 | 10.7 (the only size e2fsck writes is the v1.47.4 formula) |
| EXT4-ORPHAN-014 | 10.7 |
| EXT4-ORPHAN-014 | 10.1, 10.4 |
| EXT4-ORPHAN-014 | 10.1 |
| EXT4-ORPHAN-014 | 10.2, 10.4 |
| EXT4-ORPHAN-014 | 10.2, 10.4 |
| EXT4-ORPHAN-014 | 9.1, 10.4 |
| a removed case | 9.1 |
| EXT4-VAL-SUPER-004 | 9.1 |
| EXT4-ORPHAN-014 | 10.4 |
| EXT4-ORPHAN-014 | 10.1 |
| EXT4-ORPHAN-014 | 10.1 |
| EXT4-VAL-SUPER-004 | 9.2 |
| EXT4-VAL-SUPER-004 | 9.2 |
| EXT4-ORPHAN-014 | 10.7 (cluster rounding of the recreated file); reading: 10.1 |
| EXT4-QUOTA-001 | 11.2, 11.5 |
| EXT4-QUOTA-001 | 11.2 |
| EXT4-QUOTA-001 | 11.2, 11.4 |
| EXT4-QUOTA-001 | 11.5 |
| EXT4-VAL-INODE-019 | 11.2 |
| EXT4-QUOTA-001 | 11.2 |
| EXT4-QUOTA-001 | 11.3 |
| EXT4-QUOTA-001 | 11.3, 12.1 |
| EXT4-QUOTA-001 | 11.4 |
| EXT4-QUOTA-001 | not covered: no e2fsck code for quota files outside the `s_*_quota_inum` fields (11.4) |
| a removed case | not covered: same (vfsold format not read: `v2_check_file` accepts only versions 0/1 of the tree format, 12.2) |
| a removed case | not covered: same |
| a removed case | 11.3 |
| a removed case | 13.2 |
| a removed case | 13.2 |
| a removed case | 13.2 |
| a removed case | 13.2 |
| a removed case | 13.2 |
| a removed case | 12.2, 12.4 |
| a removed case | 12.3, 12.4 |
| a removed case | 12.3, 12.4 |
| a removed case | 12.3, 12.4 |
| a removed case | 12.3, 12.4 |
| a removed case | 12.3, 12.4 |
| a removed case | 12.3, 12.4 |
| a removed case | 12.3 |
| a removed case | 12.3 |
| a removed case | 12.3 |
| a removed case | 12.3 |
| EXT4-VAL-INODE-027 | 13.2 |
| a removed case | 12.2 |
| a removed case | 12.3 |
| a removed case | 12.3, 12.4 |
| a removed case | 13.2 |
| a removed case | 11.2 |
| a removed case | 11.2 |
| a removed case | 13.2 |
| a removed case | 11.3 |
| a removed case | 11.3 |
| a removed case | 11.4 |
| a removed case | 13.2 |
| a removed case | 12.2 |
| a removed case | 13.1 |
| EXT4-DMG-FASTCOMMIT-042 | 7.2 steps 4-5 |
| EXT4-CHK-FASTCOMMIT-043 | 7.2 step 5 |
| EXT4-GRD-FASTCOMMIT-046 | 7.2 step 3 |
| EXT4-CHK-FASTCOMMIT-044 | 7.2 step 6 |
| EXT4-GRD-FASTCOMMIT-045 | 8.1, 8.3 |
| EXT4-INV-FASTCOMMIT-006 | 8.4 |
| EXT4-INV-FASTCOMMIT-007 | 8.4 |
| EXT4-GRD-FASTCOMMIT-046 | 7.2 |
| EXT4-CHK-JOURNAL-053 | 3.1 row 1, 4.2 |
| EXT4-GRD-JOURNAL-054 | 3.1 row 13, 4.3 |
| EXT4-CHK-JOURNAL-057 | 3.1 rows 5-6, 3.4, 4.3 |
| EXT4-GRD-JOURNAL-054, EXT4-GRD-JOURNAL-055 | 3.1 rows 14-15, 3.6 |
| EXT4-GRD-JOURNAL-056 | 3.1 row 14, 4.3 |
| EXT4-INV-JOURNAL-006 | 3.1 (not tested) |
| EXT4-CHK-JOURNAL-057 | 3.1 row 7, 3.4 |
| EXT4-CHK-JOURNAL-057 | 3.1 row 8, 3.4 |
| EXT4-INV-JOURNAL-009 | 3.1 row 9, 4.3 |
| EXT4-INV-JOURNAL-010 | 3.1 row 10, 4.3 |
| EXT4-INV-JOURNAL-011 | 3.1 row 11, 4.3 |
| EXT4-CHK-JOURNAL-058 | 3.1 row 12, 4.3 |
| EXT4-INV-JOURNAL-013 | 3.2 |
| EXT4-GRD-JOURNAL-059 | 5.1 |
| EXT4-INV-JOURNAL-015 | 2.1 |
| EXT4-GRD-GROUP-039 | 2.2 |
| EXT4-INV-JOURNAL-017 | 2.2 |
| EXT4-GRD-BLOCKMAP-016 | 2.2 |
| EXT4-INV-JOURNAL-019 | 4.5 |
| EXT4-CHK-SUPER-021 | 2.3 |
| EXT4-CHK-CSUM-015 | 2.3 |
| EXT4-INV-JOURNAL-022 | 2.3 |
| EXT4-INV-JOURNAL-023 | 2.3 |
| EXT4-INV-JOURNAL-024 | 4.2 |
| EXT4-INV-JOURNAL-025 | 4.2 |
| EXT4-INV-JOURNAL-026 | 4.1 step 3 |
| EXT4-CHK-JOURNAL-060 | 5.4 |
| EXT4-CHK-JOURNAL-060 | 5.4 |
| EXT4-CHK-JOURNAL-061 | 5.5 |
| EXT4-CHK-JOURNAL-062 | 5.6 |
| EXT4-CHK-JOURNAL-063 | 5.6 |
| EXT4-GRD-JOURNAL-064 | 5.7 |
| EXT4-GRD-JOURNAL-054 | 3.2, 3.3 |
| EXT4-GRD-JOURNAL-065 | 5.3, 5.7 |
| EXT4-INV-JOURNAL-035 | 4.2 (pass 1 `PR_1_JOURNAL_INODE_NOT_CLEAR`) |
| EXT4-INV-QUOTA-001 | 11.1 |
| EXT4-INV-QUOTA-002 | 11.3 |
| EXT4-INV-QUOTA-003 | 13.1, 13.2 |
| EXT4-INV-QUOTA-004 | 12.2 |
| EXT4-INV-QUOTA-005 | 12.2, 13.1 |
| EXT4-INV-QUOTA-006 | 12.2, 13.1 |
| EXT4-INV-QUOTA-007 | 12.2, 13.1 |
| EXT4-INV-QUOTA-008 | 12.3, 13.1 |
| EXT4-INV-QUOTA-009 | 12.3 |
| EXT4-INV-QUOTA-010 | 12.3 |
| EXT4-INV-QUOTA-011 | 11.3, 12.2 |
| EXT4-INV-QUOTA-012 | 12.3 |
| EXT4-INV-QUOTA-013 | 12.3 |
| EXT4-INV-QUOTA-014 | 12.1, 13.1 |
| EXT4-INV-QUOTA-015 | 11.3 |
