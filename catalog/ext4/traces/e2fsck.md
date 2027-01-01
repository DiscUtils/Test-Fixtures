# Trace: e2fsck (e2fsprogs v1.47.4), builds of the quota and extent pilot records

Source tree: `e2fsprogs` = `$HOME/.cache/corpus-src/e2fsprogs/v1.47.4`. Pointers are `e2fsprogs:path:line symbol`.
Paths without a directory are in `e2fsck/` (`unix.c` = `e2fsck/unix.c`); `support/` = `lib/support/`; `ext2fs/` = `lib/ext2fs/`.
Marks: `traced` = followed in the code; `assumed` = not followed (reason given); `unobserved` = runtime state, Phase 2 must observe.
Inputs read: `.corpus-work/ext4/trace-pilot/inputs-e2fsck.jsonl` (18 lines, all build entries; no `recipe` line and no `base_layout` line).

## 0. Index: input record -> section

| record | e2fsck operation | section |
|---|---|---|
| EXT4-VAL-EXTENT-008 | `-f -E bmap2extent` (extent rebuild, split at 32768) | 4, 5 |
| EXT4-QUOTA-001 | hide a visible quota inode (inode to 3 / 4) | 3.2 |
| EXT4-QUOTA-001, -017 | rewrite of an existing project quota file | 3.3, 3.5, 3.6 |
| EXT4-QUOTA-001, -009 | quota file rewrite with / without `extent` | 3.4, 3.5 |
| a removed case, -019 | usage computation (what is charged) | 3.7 |
| a removed case | quota with `orphan_file` | 3.7, 3.9 |
| a removed case, -022, -024, -025, -027, -034 | quota file layout e2fsck writes | 3.5, 3.6 |
| a removed case | limits and grace timers on rewrite | 3.8 |
| a removed case | crash inside `move_quota_inode` | 3.2 |
| a removed case | `-f`, EA inode charging, rewrite on difference | 2, 3.7, 3.4 |
| `-f`, no option, `-y/-p/-n` | invocation, skip, answers | 1 |

## 1. Invocation of e2fsck (applies to every record)

**Path:** `main` -> `PRS` (option parse) -> open fs -> `check_super_block` -> `quota_init_context` -> `e2fsck_run` (passes 1..5, 1E) ->
`check_quotas` block -> cleanup (flush). Pointers: `e2fsck:unix.c:864 getopt`, `unix.c:1514-1531 open flags`, `unix.c:1885 check_super_block`,
`unix.c:1928-1936 quota_init_context`, `unix.c:1938 e2fsck_run`, `unix.c:2038-2059 check_quotas`, `unix.c:2074-2117 cleanup`. traced.

| item | behaviour | pointer |
|---|---|---|
| option letters | `panyrcC:B:dE:fvtFVM:b:I:j:P:l:L:N:SsDkz:`. No `-O`, no feature option: e2fsck cannot set a feature except through `-E bmap2extent` (4.3) and the repairs below | `unix.c:864` |
| `-p`/`-a`, `-n`, `-y` | at most one of them, else fatal | `unix.c:896-913` |
| `-n` | sets `E2F_OPT_NO` and then `E2F_OPT_READONLY`: nothing is written; hide-quota, orphan release, quota rewrite all skipped; every `fix_problem` answers no | `unix.c:1024-1025`, `unix.c:79` (`e2fsck_hide_quota`), `super.c:1297`, `problem.c:2558-2563` |
| `-p` | `def_yn` 1 unless the problem has `PR_PREEN_NO`; a problem without `PR_PREEN_OK` and with a prompt calls `preenhalt` (exit, nothing more is fixed) | `problem.c:2558-2563`, `2620-2621`, `2635-2637` |
| `-y` | answers yes to all prompts | `problem.c:2646`, `ask` |
| no `-p/-n/-y` | prompts on stdin for every `PROMPT_*` problem (interactive): a build must pass one of the three | `problem.c:2646` |
| `-f` | `E2F_OPT_FORCE`: skips the "clean, no check needed" exit in `check_if_skip`. Without `-f` a volume with `s_state` valid, no errors, no orphan_present, mount count and interval not due, is not checked at all (exit 0, nothing written, quota files untouched) | `unix.c:342-414`, force at `368`; orphan_file+orphan_present forces a check at `374-376` |
| `-E` tokens used | `bmap2extent` -> `E2F_OPT_CONVERT_BMAP`; `fixes_only` -> `E2F_OPT_FIXES_ONLY`; `no_optimize_extents`; `optimize_extents` | `unix.c:732-737`, `756-761` |
| mounted | refused (`Cannot continue, aborting`) in non-interactive mode when the device is mounted read-write; read-only runs only warn | `unix.c:237-287 check_mount` |
| `E2FSCK_FIXES_ONLY` env | same as `-E fixes_only` | `unix.c:1040-1041` |
| mutual refusal | `-n` with `-D`, `-c`, `-l/-L`; `-D` with `fixes_only`; `bmap2extent` with `fixes_only`: fatal | `unix.c:1008-1023`, `1042-1053` |
| final state | on a writable run with a valid fs: `s_state = VALID_FS`, `s_lastcheck`, `s_mnt_count = 0`, error info cleared, `ext2fs_set_gdt_csum`, superblock flush; this happens even when nothing else changed | `unix.c:2079-2097`, `2107-2117` |
| the quota loop runs only if | `ctx->qctx` non-NULL (feature `quota` set at open) and `!ctx->invalid_bitmaps` | `unix.c:1928`, `2039` |

Default: quota feature at open decides `qctx`; no other default is taken from `mke2fs.conf` (e2fsck reads `e2fsck.conf`, `unix.c:1055-1077`, only `no_optimize_extents`, `inode_count_fullmap`, report options). traced.

Writes when the run changes nothing: only the superblock fields of the final-state row (above). The block bitmaps/inode tables are untouched. A build that
needs "e2fsck did not change X" must still expect `s_lastcheck`, `s_mnt_count`, `s_state` and the superblock/group-descriptor checksums to change. traced.

## 2. `-f` (a removed case, and the options-less e2fsck runs)

`-f` alone has no code of its own besides `check_if_skip` (above). Everything below happens only because pass 1 and the end-of-run quota block run on every forced check. traced.
For a removed case see 3.7 (EA inode charging) and 3.4 (when the file is rewritten): the rewrite needs `needs_writeout` (usage differs from the file) AND an
answer yes to `PR_6_UPDATE_QUOTAS`; with `-f` alone and no `-y/-p` the run asks (interactive).

## 3. Quota

### 3.1 Data flow (all quota behaviour, one table)

| step | function | what it does | pointer |
|---|---|---|---|
| a | `check_super_block` | `e2fsck_validate_quota_inodes` (clears an invalid `s_*_quota_inum`), then `e2fsck_hide_quota` | `super.c:1361`, `1381`; `quota.c:69-127` |
| b | `release_orphan_inodes` | only if `s_last_orphan != 0` or `orphan_present`, not `READONLY`: loads quota usage and limits from the files (`QREAD_USAGE|QREAD_LIMITS`), applies orphan truncation/removal, rewrites ALL quota files | `super.c:509-583`, `1297`, `266-315` |
| c | `main` | `quota_init_context(&qctx, fs, 0)`: one in-memory dict per quota type whose `s_*_quota_inum != 0` | `unix.c:1931`; `support/mkquota.c:294-332` |
| d | pass 1 | per inode `quota_data_add` (bytes) and `quota_data_inodes` (+count) into the dicts | `pass1.c:3598-3609` |
| e | passes 1b, 1E, 2, 3, 4 | corrections: `quota_data_sub` / `quota_data_inodes(-1)` | `pass1b.c:714-751`, `extents.c:216,275`, `pass2.c:1949-1956`, `pass4.c:70`, `rehash.c:1105-1111` |
| f | end of `main` | per type with `s_*_quota_inum != 0`: `quota_compare_and_update` (reads the file, compares); if different or error AND `fix_problem(PR_6_UPDATE_QUOTAS)` yes: `quota_write_inode` (full rewrite) | `unix.c:2038-2059` |

Types: `USRQUOTA 0`, `GRPQUOTA 1`, `PRJQUOTA 2` (`support/quotaio.h:45-50`). Superblock field per type: `s_usr_quota_inum`, `s_grp_quota_inum`,
`s_prj_quota_inum` (`support/quotaio.h:250-265 quota_sb_inump`). Reserved inode per type (`quota_type2inum`): user 3 (`EXT4_USR_QUOTA_INO`), group 4
(`EXT4_GRP_QUOTA_INO`), project = whatever `s_prj_quota_inum` holds (`support/quotaio.c:52-66`). traced.

### 3.2 Hide a visible quota inode (EXT4-QUOTA-001, -693)

**Path:** `check_super_block` -> `e2fsck_hide_quota` -> `fix_problem(PR_0_HIDE_QUOTA)` -> `move_quota_inode`. `quota.c:69-98`, `19-67`. traced.

Guards (`quota.c:79-96`):
- skipped when `E2F_OPT_READONLY` (`-n`) or feature `quota` not set;
- per type: acts only if `s_*_quota_inum != 0` AND `!= quota_type2inum(type)`. For the project type `quota_type2inum` returns the superblock value itself,
  so a project quota inode is never moved. Only user and group files can be moved, and only to inode 3 / 4;
- `PR_0_HIDE_QUOTA` is `PROMPT_NONE`, `PR_PREEN_OK`: no question is asked, answer is `def_yn` (`problem.c:439-441`, `2626-2630`);
- an error in `move_quota_inode` makes the loop `continue` WITHOUT updating the superblock (`quota.c:90-91`).

`move_quota_inode(from, to, type)` (`quota.c:19-67`):
1. `ext2fs_read_bitmaps` (inode bitmap needed).
2. read inode `from` (128-byte `struct ext2_inode`: the extra fields are not read).
3. set `i_links_count = 1`, `i_mode = S_IFREG|0600`, `i_flags = EXT2_IMMUTABLE_FL`, plus `EXT4_EXTENTS_FL` if feature `extent` is set (flag is set from the
   feature, not from the real mapping type of the old inode: a block-mapped quota file on an extent volume gets `EXTENTS_FL` with a block-map `i_block`).
   All other fields (`i_uid`, `i_size`, `i_blocks`, `i_block[]`, times) come from the old inode.
4. `ext2fs_write_new_inode(to)`: unconditionally overwrites inode 3 or 4 (no check that it is free or cleared); sets `i_extra_isize = 32` (large inodes),
   `i_crtime = now`, fills zero atime/ctime/mtime with now (`ext2fs/inode.c:1038-1074`).
5. `ext2fs_unlink(ROOT, "aquota.user" | "aquota.group", from)`. Name built by `quota_get_qf_name(type, QFMT_VFS_V1)` = `"aquota" "." "user"|"group"` (`support/quotaio.c:71-79`, `28-34`).
   A failure here returns the error AFTER step 4: that is the crash/error state of a removed case (inode 3/4 written, old inode and root entry still there, superblock unchanged).
6. `ext2fs_inode_alloc_stats(from, -1)`; old inode zeroed (`memset` + `ext2fs_write_inode`). Blocks of the file are not freed and not copied: they stay referenced by `i_block` of the new inode.
7. back in the caller: `*quota_sb_inump = to`, `ext2fs_mark_super_dirty`.

The inode bitmap bit of `to` (3 or 4) is not touched here (that reserved inodes are marked in use by mke2fs: `assumed`, mke2fs not traced here). The root directory entry is removed; the link count of the root and
the inode link counts are repaired in later passes if needed. Inodes 3/4 and the old inode need pass-1 treatment: see 3.3. traced.

Preconditions a build must create (not made by mke2fs 1.47.4, see 3.5): a superblock `s_usr_quota_inum` (or group) that is non-zero and not 3 (4), pointing at a regular inode with the file, and a root entry `aquota.user` (`aquota.group`) linking it. `mke2fs -O quota` here writes 3 and 4
(`support/quotaio.c:323` takes `quota_type2inum`), so plain `mke2fs -t ext4 -O quota` followed by e2fsck gives hide = no-op. EXT4-QUOTA-001's `how` as written produces no move. unobserved for the old-tool route (needs tune2fs 1.42.x, outside the sources).

### 3.3 Validation of the quota inode numbers and of the inodes (EXT4-QUOTA-001, -017, -001)

`e2fsck_validate_quota_inodes` (`quota.c:100-127`, called at `super.c:1361`): for each type, if `s_*_quota_inum` is non-zero and is one of
bad(1), root(2), boot loader(5), undel dir(6), resize(7), journal(8), exclude(9), replica(10) or `> s_inodes_count`, and `PR_0_INVALID_QUOTA_INO` is answered yes
(`PROMPT_FIX`, no `PR_PREEN_OK`: `-p` halts, `problem.c:514-516`), the field is set to 0. Inode 3 and 4 and numbers 11..`s_first_ino-1` are accepted (the check at `quota.c:112-121` does not test `< first_ino`).
No check that feature `project` is set when `s_prj_quota_inum != 0`, or that feature `quota` is set at all (nothing in `super.c` refers to either except the lines above). traced.

Pass 1 (`pass1.c:1725-1879` if-chain over inode numbers, `quota_inum_is_reserved` at `1826`):
- `quota_inum_is_reserved(ino)` is true for 3, 4 and for the number in `s_prj_quota_inum` (any value, since `quota_type2inum(PRJQUOTA)` is the field), `pass1.c:1196-1205`.
  A project quota inode of ordinary number (>= `s_first_ino`) therefore goes through the quota branch, not the regular-file branch.
- if feature `quota` is set and the number equals one of the three superblock fields (`quota_inum_is_super`, `pass1.c:1180-1189`): not a regular file -> `PR_1_QUOTA_BAD_MODE`
  (`PROMPT_CLEAR`, `PREEN_OK`) sets `i_mode = S_IFREG` (no permission bits); then `check_blocks` (mapping check, quota not charged: see 3.7), `continue` (`pass1.c:1828-1841`).
- otherwise (a reserved quota inode not named by the superblock): if `i_links_count || i_blocks || i_block[0]`, `PR_1_QUOTA_INODE_NOT_CLEAR` (`PREEN_OK`) zeroes the inode (`pass1.c:1842-1852`). This is what happens to inode 3/4 on a volume whose superblock names another inode.
- pass 4 skips the project inode, orphan file inode, bad inode and 2 < ino < first_ino (`pass4.c:212-215`): no link count repair for them.
- `PR_1_QUOTA_INODE_NOT_HIDDEN` exists (`problem.c:1073`) but no use was found in `unix.c`, `super.c`, `pass1.c`, `pass1b.c`, `pass2.c`, `pass4.c`, `extents.c`, `quota.c` (grep of those files for `quota`): the hide is done in `e2fsck_hide_quota` only. traced for those files, other files `assumed`.

e2fsck never creates a quota inode: with `s_*_quota_inum == 0` no dict exists (`support/mkquota.c:315`), the loop at `unix.c:2043` skips the type, so a missing project inode stays missing,
and `quota_file_create`'s branch that allocates a project inode (`support/quotaio.c:324-330`) is unreachable from e2fsck (`quota_write_inode` skips types without dict, `support/mkquota.c:195-197`). That
matches the record text "does not create the inode". traced.

### 3.4 When e2fsck rewrites a quota file (EXT4-QUOTA-001, -009, -016, -7062)

Two routes, both call `quota_write_inode(qctx, 1 << type)`:

**Route A, end of run** (`unix.c:2042-2057`): per type with `s_*_quota_inum != 0` (`unix.c:2043`):
1. `quota_compare_and_update(qctx, type, &needs_writeout)` (`support/mkquota.c:626-678`): opens the existing file (`quota_file_open`, ino 0 = take the superblock number), scans every
   entry (`qtree_scan_dquots`), and per entry: creates the dict entry when e2fsck did not count that id (`get_dq`), marks it SEEN, flags inconsistency when `curspace` or `curinodes` differ
   (`scan_dquots_callback`, `mkquota.c:534-575`), copies the four limit fields from the file into the dict (`update_limits = 1`), does not copy usage (`update_usage = 0`) and does not copy
   the timers `dqb_btime`/`dqb_itime`. After the scan, any dict entry not SEEN (e2fsck counted usage for an id absent from the file) sets inconsistent (`mkquota.c:657-666`).
2. `needs_writeout` or a non-zero return (file unreadable, see Guards) -> `fix_problem(PR_6_UPDATE_QUOTAS)` (`PROMPT_NULL`, `PR_PREEN_OK`, `problem.c:2288-2290`): `-y`, `-p` yes; `-n` never gets here (`READONLY`: `fix_problem` answers 0); interactive asks.
3. `quota_write_inode`. A failure prints `PR_6_WRITE_QUOTAS` and the run goes on.

Guards on route A:
- `ctx->invalid_bitmaps` set (bitmaps unreadable/invalid) -> whole quota block skipped (`unix.c:2039`).
- unreadable file: `quota_file_open` fails (checks in 3.5 `v2_check_file`, `v2_init_io`) -> returns error -> rewrite is attempted without comparison.
- **a consistent file is not rewritten**: usage equal and no id missing -> the file keeps whatever bytes its creator wrote (tree shape, free-entry list, padding, grace periods, version 0 vs 1, i_size, mapping type, block placement). e2fsck is then not the writer of that form.
- usage equal and the file holds ids that e2fsck did not count: those entries were added to the dict with the file's usage; they differ from e2fsck's zero only if the file's usage is non-zero. Entries with all-zero usage and limits are invisible (`qtree_entry_unused`, `quotaio_tree.c:35-43`; scan skips them, `quotaio_tree.c:581`).
- the comparison covers usage only: a changed limit, grace period, `dqi_flags` or padding never triggers a rewrite.

**Route B, orphans** (`super.c:509-583`): when `s_last_orphan != 0` or feature `orphan_present` is set (and not `READONLY`, not `EXT2_ERROR_FS`), `e2fsck_read_all_quotas` loads usage AND limits from each file (`quota_read_all_dquots` with `QREAD_USAGE|QREAD_LIMITS`, `mkquota.c:581-619`); orphans are truncated/deleted with
`quota_data_sub` / `quota_data_inodes(-1)` (`super.c:176-177`, `254-255`, `346-347`); then `e2fsck_write_all_quotas` rewrites EVERY type that has a dict, unconditionally, without comparing. The context is released and a fresh one is made at `unix.c:1931`, so route A afterwards still runs. If `EXT2_ERROR_FS` is set the context is dropped and nothing is written (`super.c:542-546`). Quota-write failure leaves the volume marked not valid (`super.c:1297-1300`). traced.

Other rewrite triggers inside passes that change usage: pass 1B duplicate block cloning/deletion (`pass1b.c:714-751`), pass 2 deleting a bad inode (`pass2.c:1949-1956`), pass 4 clearing an unreferenced inode (`pass4.c:70`), rehash shrinking a directory (`rehash.c:1104-1111`), extent rebuild freeing tree blocks (`extents.c:216,275`; see 4.4). Each only changes the dict; the file is rewritten by route A because usage then differs. traced.

### 3.5 What `quota_write_inode` writes (the quota file as e2fsck leaves it)

**Path:** `quota_write_inode` (`mkquota.c:165-233`) -> per requested type with a dict: `quota_file_create` (`quotaio.c:312-379`) -> `quota_inode_init_new` (`quotaio.c:271-307`) -> `v2_new_io` (`quotaio_v2.c:298-331`) -> `write_dquots` (`mkquota.c:149-163`) per dict entry in ascending id order (dict ordered by `dict_uint_cmp`, `mkquota.c:239-253`) -> `v2_commit_dquot` (`quotaio_v2.c:361-371`) -> `qtree_write_dquot` (`quotaio_tree.c:315-351`) -> `quota_file_close` (`quotaio.c:384-399`) -> `quota_set_sb_inum` -> `ext2fs_write_bitmaps`.

Guards:
- `qctx == NULL` -> returns 0, nothing (`mkquota.c:174-175`).
- `ext2fs_read_bitmaps` failure -> returns error (`mkquota.c:185-189`).
- type has no dict -> skipped (`mkquota.c:195-197`).
- `quota_file_create`: `qf_inum = quota_type2inum(type)`; 0 and type project -> allocates a new inode (not reached from e2fsck, 3.3); 0 otherwise -> `EXT2_ET_BAD_INODE_NUM` (`quotaio.c:323-333`).
- `quota_inode_init_new`: if `EXT2_I_SIZE(inode) != 0` -> `quota_inode_truncate` first (`quotaio.c:283-287`). Truncate of a reserved/superblock inode (`ino == quota_type2inum(any type)`): sets dtime, returns immediately if the inode has no valid blocks, else `ext2fs_punch` of all blocks, then zeros the whole inode (`quotaio.c:108-135`). So every rewrite frees all old blocks and allocates new ones; physical placement may change (unobserved, allocator goal: `ext2fs_find_inode_goal`, `ext2fs/bmap.c:251,373`).
- `v2_new_io` fails unless `fmt == QFMT_VFS_V1` (always, `quotaio.c:319-320`).
- `qtree_write_dquot` with `dqb_off == 0` inserts a new tree entry. The dict entries never get `dqb_off` from the scan callback, so a rewrite re-inserts every entry into the fresh file. traced.
- `v2_commit_dquot`: an entry with curspace, curinodes and all four limits zero is deleted instead of written (`quotaio_v2.c:365-367`; `qtree_delete_dquot` returns at once when `dqb_off == 0`, `quotaio_tree.c:439-440`): zero entries do not appear.

**Defaults taken from elsewhere:** magic from `INITQMAGICS` by type (`quotaio.h:73-77`); version always R1 (=1): the 72-byte entry; grace times `MAX_DQ_TIME = MAX_IQ_TIME = 604800` (`quotaio.h:95-96`, `quotaio_v2.c:315-316`); `dqi_flags = 0` (`V2_DQF_MASK = 0`, `quotaio_v2.h:25`); never from `mke2fs.conf`. traced.

**Inode as written** (`quota_inode_init_new`, `quotaio.c:289-306`, then `ext2fs_write_new_inode`, `ext2fs/inode.c:1038-1074`): all zero except `i_atime = i_ctime = i_mtime = fs->now or time(0)`, `i_links_count = 1`, `i_mode = 0100600`, `i_flags = IMMUTABLE_FL (0x10)` | `EXTENTS_FL (0x80000)` if feature `extent`, `i_blocks = 0` until data is written. `i_uid, i_gid, i_generation, i_file_acl, i_dtime` = 0. Large inodes: `i_extra_isize = 32`, `i_crtime = now` (fs->now or time), other extra fields 0, `i_projid = 0`. `i_size` and `i_blocks` are set by the writes (below). With `extent`: header (magic 0xF30A, `eh_max` 4, depth 0) created by `ext2fs_extent_open2` on first write (`ext2fs/extent.c:250-263`). Without `extent`: block map (direct/indirect). The inode checksum is computed on the inode write (metadata_csum). traced.

**File content** (4 tree levels, `QT_TREEDEPTH 4`, 1024-byte tree blocks `QT_BLKSIZE` regardless of the fs block size, `quotaio_tree.h:12-15`):

| 1 KiB block | content | pointer |
|---|---|---|
| 0, offset 0 | `dqh_magic` (le32) by type, `dqh_version = 1` | `quotaio_v2.c:307-311` |
| 0, offset 8 (`V2_DQINFOOFF = sizeof header`) | `v2_disk_dqinfo` 24 bytes: `dqi_bgrace 604800`, `dqi_igrace 604800`, `dqi_flags 0`, `dqi_blocks`, `dqi_free_blk 0`, `dqi_free_entry` | `quotaio_v2.h:14,28-38`; `quotaio_v2.c:314-328` |
| 1 (`QT_TREEOFF`) | root: 256 le32 refs, slot `id>>24` | `quotaio_tree.h:12`, `quotaio_tree.c:51-54 get_index` |
| 2, 3 | tree levels 1 and 2 (slots `id>>16 & 255`, `id>>8 & 255`) | `quotaio_tree.c:252-302` |
| 4 | level 3, slot `id & 255` -> data block number | |
| 5 | data block: 16-byte header (`next_free`, `prev_free`, `dqdh_entries` le16, pad1 le16, pad2 le32), then 72-byte `v2r1_disk_dqblk` entries | `quotaio_tree.h:22-30`; `quotaio_v2.h:54-67` |

Block numbers 2..5 are allocated in order of first use by `get_free_dqblk` (`quotaio_tree.c:89-117`): for the first id the path root(1) -> 2 -> 3 -> 4 -> data 5, `dqi_blocks = 6`, `dqi_free_entry = 5`, `i_size = 6144` (last write is block 5 of 1024 bytes; no `end_io` op exists so `i_size` comes only from `ext2fs_file_write`, `quotaio_v2.c:33-42`, `ext2fs/fileio.c:529-532`). Each further id with a new path prefix adds tree blocks (up to 3 more) and, when the current data block is full, a data block. traced.

`v2r1_disk_dqblk` (72 bytes, `quotaio_v2.h:54-67`): `dqb_id` le32 @0, `dqb_pad` le32 @4 (written 0 because `ddquot` is zeroed first, `quotaio_tree.c:333`), `ihardlimit` @8, `isoftlimit` @16, `curinodes` @24, `bhardlimit` @32 (1 KiB units), `bsoftlimit` @40, `curspace` @48 (bytes), `btime` @56, `itime` @64 (le64 each). Data block entries per block: `(1024-16)/72 = 14` (`quotaio_tree.c:45-49`). Header `dqdh_pad1/2` are 0 in a file e2fsck writes. traced.

Free-entry list when filling: a new data block becomes `dqi_free_entry`; when the 14th entry goes in (`entries + 1 >= 14`, `quotaio_tree.c:227-229`) the block is removed from the list (`dqi_free_entry` = its `next_free` = 0, `next_free = prev_free = 0` written into the block). The 15th id makes a second data block (`dqi_free_entry` = new block, `dqdh_entries` 1). Placement inside a data block is first free slot, by insertion order = ascending id, not by tree path. So:
- 1 id (typical, id 0 = root, lost+found): one data block, `dqdh_entries = 1`, `dqi_free_entry = 5` (partly filled block, a removed case usual state). traced.
- 14 ids (a removed case): one full data block 14 x 72 + 16 = 1024 bytes, `dqi_free_entry = 0`; tree blocks depend on the ids' prefixes. traced.
- 15 ids (a removed case): two data blocks; `dqi_free_entry` names the second. traced.
- ids that share no prefix each need up to 3 more tree blocks (e.g. an id above 2^24 starts a second branch at the root). The record's "dqi_blocks 6" holds only for ids that share the whole path with id 0 (all ids below 256 share the path). traced.
- deleting entries (free-entry reinsert at `quotaio_tree.c:354-393`) is only exercised if `v2_commit_dquot` deletes a zero entry that already has `dqb_off` (never in the rewrite flow: `dqb_off == 0`). The "partly filled block with zeroed slots" and "block one entry short re-inserted" variants of a removed case cannot be made by e2fsck's rewrite. traced.

File length per fs block size (`i_size` 6144 for one id; the same tree blocks are packed into fs blocks):

| fs block size | allocated fs blocks for the 6 tree blocks (one id) | `i_blocks` (512-byte units) | note |
|---|---|---|---|
| 1024 | 6 | 12 | one tree block per fs block (a removed case) |
| 2048 | 3 (blocks 0-1, 2-3, 4-5) | 12 | |
| 4096 | 2 (blocks 0-3, 4-5), i_size 6144 not a multiple of 4096 | 16 | |
| 65536 | 1 | 128 | 64 tree blocks per fs block, i_size 6144 |

(`i_blocks` includes extent-tree blocks: none here, the mapping is in `i_block`; bigalloc multiplies by cluster ratio: assumed, not followed.) The write order is header/info (block 0), then tree blocks 2,3,4,5 as `get_free_dqblk` zero-writes them, then the data; hole-free. traced for the packing, `unobserved` for the physical block numbers.

Reading side checks of the file e2fsck opens (a file failing them is rewritten, route A returns an error, 3.4):
- `v2_check_file` (`quotaio_v2.c:212-233`): fails when the header cannot be read, or when `be32(magic) == expected magic` (wrong endianness), or when `version` is neither 0 nor 1. **The little-endian magic is not compared with the type's magic**: a file with the wrong-type magic passes.
- `v2_init_io` (`quotaio_v2.c:238-293`): version 0 (48-byte entries) and 1 (72-byte) are accepted. Fails (`EIO`) if `file size > 2^31`, or `dqi_blocks > ceil(size/1024)`, or `dqi_free_blk >= dqi_blocks`, or `dqi_free_entry >= dqi_blocks`. A zero-entry freshly created file (32 bytes, `dqi_blocks = 2`) would fail the second test: the files e2fsck reads always hold at least the entries of root and lost+found (id 0). traced.
- `qtree_scan_dquots` (`quotaio_tree.c:659-687`) fails on any tree reference `>= dqi_blocks`.
- A version-0 file that is consistent is left as is; one that is rewritten becomes version 1 (`v2_new_io` always R1). a removed case variant "21 entries of 48 bytes" is therefore not made by e2fsck. traced.

### 3.6 Project quota (EXT4-QUOTA-001, -017, -019)

- Context: the project dict exists only if `s_prj_quota_inum != 0` at `quota_init_context` (`mkquota.c:315-317`). Not driven by the `project` feature bit.
- Charging: `quota_data_add/sub/inodes` skip the project type when `EXT2_INODE_SIZE(sb) <= 128` (`project_quota_valid`, `mkquota.c:255-258`, `404-405`, `433-434`, `461-462`). So `-I 128` volumes with a project inode never get project usage (and with the dict empty, `quota_compare_and_update` sees "missing entries"). `-I 256` in the records is consistent.
- Project id of an inode: `get_qid` returns `i_projid` only when `128 + i_extra_isize` covers `i_projid` (`ext2fs_inode_includes(inode_size, i_projid)`), else 0 (`mkquota.c:269-273`). Inodes with `i_extra_isize < 32` (offset of `i_projid` is at 128 + 28..32, so `i_extra_isize >= 32` is needed) are charged to project id 0 (a removed case). The pointed code takes `i_extra_isize` straight from the inode with no validation here; pass 1 `check_inode_extra_space` may have already repaired a wrong `i_extra_isize` (`pass1.c:1967`). traced; the exact `i_projid` offset not followed here (struct `ext2_inode_large`, assumed).
- The project quota inode is excluded from charging (`pass1.c:3598`, `mkquota.c:512`, `rehash.c:1105`, `pass2.c:1949`) and skipped in pass 4. Its own blocks are therefore not in any dquot. It is an ordinary inode number: written by `quota_file_create` using the number in the superblock, so the rewrite keeps the same number (`quotaio.c:323`) and resets its inode as in 3.5. traced.
- e2fsck's mke2fs analogue creates the project inode inside `quota_write_inode` (`quotaio.c:324-330`) from `mke2fs` (`misc/mke2fs.c:3149-3167`, `3720-3721`); e2fsck cannot.

### 3.7 What pass 1 charges (a removed case, -018, -019, -7062)

Per inode, `check_blocks` end (`pass1.c:3598-3609`): charged only if ALL of
- `ino != quota_type2inum(PRJQUOTA)` (the project inode),
- `ino != s_orphan_file_inum` (orphan file, a removed case),
- `ino == EXT2_ROOT_INO || ino >= EXT2_FIRST_INODE(sb)` (so inodes 3-10, including 3 and 4 quota files, resize 7, journal 8 are never charged; inodes from `s_first_ino` up are; with a non-default `s_first_ino` the boundary moves),
- `!(i_flags & EXT4_EA_INODE_FL)` (EA inodes are not charged themselves).
Space: `pb.num_blocks * EXT2_CLUSTER_SIZE` bytes, where `num_blocks` (in clusters) counts data blocks, indirect blocks, extent tree blocks, the EA block (`pass1.c:3506-3510`, one fs block per referencing inode even when shared) and the EA-inode value space of this inode (`ea_ibody_quota->blocks`, `pass1.c:3483`; block EA: `pass1.c:2688-2701`). Inode count `+1` plus the number of EA inodes it references (`3605-3608`). It is computed from the walk, not from `i_blocks`, so a wrong stored `i_blocks` does not affect the charge (it is repaired later in `check_blocks`). traced.

Per EA inode reference (`check_large_ea_inode`, `pass1.c:328-379`): referenced inode number must be in `[first_ino, inodes_count]`; `e_value_size` must be non-zero and equal the EA inode's `i_size`; the entry hash must match (or the legacy Lustre test: `i_mtime == referencing ino` and equal generation, charge 0) else `PR_1_ATTR_VALUE_*`/`PR_1_ATTR_HASH` fire and the reference is cleared. The charge is `size_to_quota_blocks(e_value_size)` = value size rounded up to a cluster (`pass1.c:316-322`), not the EA inode's `i_blocks`. If feature `ea_inode` is missing, `PR_1_EA_INODE_FEATURE` sets it (`pass1.c:556-559`, `2690-2694`). traced.
a removed case: with "several referencing inodes sharing one EA inode" each referencing inode is charged the value size and +1 inode; the EA inode is not charged. A volume written by an ext4 driver that uses the same rule gives equal usage and e2fsck would not rewrite; the rewrite happens only for a volume with different usage (tune2fs `quota_compute_usage` route: `mkquota.c:472-524` counts every inode with `i_links_count != 0` from `s_first_ino` up by `i_blocks << 9`, the EA inode on its own ids, referencing inodes without the EA inode data). Note that route differs on two more points: it counts `i_links_count == 0` inodes as unused (e2fsck counts by used-map), and uses `i_blocks`. traced.

Mount-state precondition recorded as `{"mount": "user_xattr"}` for 7062: e2fsck does not look at mount options. unobserved for the driver's side.

### 3.8 Limits and timers on a rewrite (a removed case)

- Limits (`dqb_isoftlimit`, `dqb_ihardlimit`, `dqb_bsoftlimit`, `dqb_bhardlimit`): copied from the old file into the dict by the compare scan (`mkquota.c:562-567`) and written back. Kept. But only if the rewrite comes from route A. On route B the limits come from `quota_read_all_dquots` with `QREAD_LIMITS` (`super.c:284`). Both kept. traced.
- Timers (`dqb_btime`, `dqb_itime`): never read from the old file into the dict; recomputed on write by `update_grace_times` (`quotaio.c:84-106`, called at `mkquota.c:159`): if `bsoftlimit != 0` and `toqb(curspace) > bsoftlimit` then `btime = now + dqi_bgrace` (604800), else 0; same for inodes with `isoftlimit`/`curinodes`. A timer value in the file is replaced by `now + 604800` (over soft limit) or 0 (not over). The record's "grace timers set: ... nonzero absolute epoch seconds" survives only if the file is NOT rewritten, or equals `rewrite time + 604800`. traced.
- Info-block grace periods: not read from the old file for the rewrite: always 604800 / 604800 after a rewrite (new_io), so a volume with other `dqi_bgrace/igrace` (set by quotactl) loses them when e2fsck rewrites it. traced (a removed case variant 2 is consistent only for an unrewritten file).
- `dqb_pad` / `dqdh_pad*` / `dqi_flags`: written 0 (3.5) on a rewrite; a non-zero value survives only without rewrite. traced.
- A setquota entry with limits and zero usage: kept (limits non-zero, the entry is not "all zero"). A usage-only entry stays. An entry with limits 0 and usage 0 vanishes (3.5). traced.

### 3.9 Quota with `orphan_file` (a removed case) and with the journal inode

Nothing in e2fsck's quota code depends on `orphan_file` except: the orphan file inode is not charged (`pass1.c:3599`, `mkquota.c:513`, `rehash.c:1106`), and `unix.c:374-376` forces a check when `orphan_present` is set. With `orphan_file` and a non-empty file, `release_orphan_inodes` (route B, 3.4) runs and rewrites every quota file. traced.

## 4. Extent rebuild: `-E bmap2extent` and `fixes_only` (EXT4-VAL-EXTENT-008)

### 4.1 Option parsing and global effects

- `-E bmap2extent` -> `E2F_OPT_CONVERT_BMAP` (`unix.c:756-758`). Refused together with `-E fixes_only` (`unix.c:1048-1053`). It does NOT imply `-f` (only `unshare_blocks` sets `E2F_OPT_FORCE`, `unix.c:762-765`): on a clean volume without `-f` the run exits in `check_if_skip` with no work (`unix.c:342-414`, force test at `368`). traced.
- `check_super_block` then sets feature `extent` in the superblock unconditionally and marks it dirty (`super.c:1086-1089`): `-O extent` at mkfs is not required for the conversion to start. Under `-n` the edit stays in memory and is never flushed (`unix.c:2107` flush skipped). traced.
- `E2F_OPT_NO` (`-n`): `e2fsck_rebuild_extents_later` and `e2fsck_rebuild_extents` return 0 without doing anything (`extents.c:32-35`, `388-391`). traced.
- `fixes_only` (`E2F_OPT_FIXES_ONLY`): in `scan_extent_node` the per-level statistics are not collected (`pass1.c:2953-2955`) and in `e2fsck_check_rebuild_extents` the scan stops after the depth check (`extents.c:514-515`); with `check_blocks_extents` the call to `e2fsck_should_rebuild_extents` still runs (`pass1.c:3412`) on empty statistics, which decides nothing. Only a tree deeper than the maximum is rebuilt (`PR_1_EXTENT_BAD_MAX_DEPTH`, `force_rebuild`, `pass1.c:3376-3380`). traced.
- `no_optimize_extents` / `e2fsck.conf [options] no_optimize_extents`: `e2fsck_should_rebuild_extents` returns 0 unless `force_rebuild` (`extents.c:578-582`; `unix.c:732-737`, `1069-1072`); does not stop `bmap2extent` (that path calls `e2fsck_rebuild_extents_later` directly, `pass1.c:3409-3410`). traced.

### 4.2 Which inodes are scheduled

**Path:** pass 1 `check_blocks` (`pass1.c:3467`) -> for a block-mapped file with `CONVERT_BMAP` (`pass1.c:3550-3557`) -> `e2fsck_rebuild_extents_later`; for an extent file `check_blocks_extents` end (`pass1.c:3404-3412`); directories via `rehash.c:1113`; `e2fsck_check_rebuild_extents` (`extents.c:468-566`, used by rehash) schedules block-map files at `extents.c:480-484`.

Guards (`e2fsck_rebuild_extents_later`, `extents.c:28-51`):
1. feature `extent` set (it is, by `super.c:1086`);
2. not `-n`;
3. `ino == ROOT || ino >= s_first_ino` (system inodes never converted);
4. if `E2F_FLAG_ALLOC_OK` (set at the end of pass 1, `pass1.c:2184`): rebuild at once; else mark in `inodes_to_rebuild` and rebuild in pass 1E (`extents.c:405-465 rebuild_extents`, run by `e2fsck_pass1e`, `extents.c:620-623`).
5. Pass 1E drops the whole list when the fs is not valid or `invalid_bitmaps` (`extents.c:416-422`).
6. Directories that pass 2 will rehash (`e2fsck_dir_will_be_rehashed`) are skipped by pass 1 (`pass1.c:3554-3556`, `3405-3407`), `rehash.c:1113` handles them.
7. In `rebuild_extent_tree` (`extents.c:349-380`): skipped (returns 0) when `i_links_count == 0` or `EXT4_INLINE_DATA_FL` (`extents.c:362-365`). Inline-data files are not converted.
8. Bigalloc volumes: block-mapped regular files and directories are scheduled regardless of the option (`pass1.c:3706-3712`).
9. `PR_1E_PASS_HEADER` (`PROMPT_NONE`, `PREEN_NOMSG`) and the optimize problems 1E: see 4.5 for prompts. traced.

### 4.3 Rebuild (`rebuild_extent_tree` -> `rewrite_extent_replay`)

1. Collect the mappings: extent file -> `load_extents` (`extents.c:61-139`); block-mapped file -> `ext2fs_block_iterate3(BLOCK_FLAG_READ_ONLY)` with `find_blocks` (`extents.c:141-197`, `375-376`).
   - `load_extents`: walks the tree; internal-node blocks are freed immediately (`ext2fs_block_alloc_stats2(-1)`, `blocks_freed++`, `extents.c:81-89`); a leaf extent is merged into the previous list entry when `last.pblk + last.len == pblk`, `last.lblk + last.len == lblk`, same uninit flag, and the sum `< 2^32` (`extents.c:93-110`). So adjacent extents (including the kernel's 32768-block pieces) are merged into one run longer than 32768 before writing.
   - `find_blocks`: data block by block; indirect blocks (`blockcnt < 0`) are freed and counted, **not** part of any run (`extents.c:148-156`); merge when `lblk` and `pblk` are both consecutive and `len + 1 < 2^32` (`extents.c:159-173`). A physical block taken by an indirect block between data blocks therefore ends the run: a block-mapped file written by an allocator that interleaves indirect blocks with data (data block 12 follows the single-indirect block, and so on) has a physical break at every indirect block (`unobserved`: depends on the allocator that wrote it).
2. `rewrite_extent_replay` (`extents.c:199-287`): clears `EXT4_EXTENTS_FL` and `i_block[]` (`extents.c:212-213`), `quota_data_sub(blocks_freed * blocksize)` and `ext2fs_iblk_sub_blocks`, then `ext2fs_extent_open2` on the zeroed `i_block` (re-creates the header, sets `EXTENTS_FL`: `ext2fs/extent.c:250-263`, header `eh_magic 0xF30A`, `eh_max 4`, `eh_depth 0`), then inserts every run in order with `ext2fs_extent_insert(INSERT_AFTER)` + `ext2fs_extent_fix_parents` (`extents.c:231-270`).
3. Split rule (`extents.c:232-254`): flags masked to `UNINIT` only; a run with `UNINIT` and `len > EXT_UNINIT_MAX_LEN (32767)` is written as 32767 blocks and the remainder (pblk, lblk advanced by 32767) is processed again; a run without `UNINIT` and `len > EXT_INIT_MAX_LEN (32768)` is written as 32768 and the remainder processed again (`extents.c:246-253`; constants `ext2fs/ext3_extents.h:99-100`). So a contiguous initialized run of N blocks becomes `floor(N/32768)` full extents (len 32768) followed by one extent with the remainder, in lblk order; an unwritten run splits at 32767 (the input text says only "initialized runs over 32768").
4. Quota: `quota_data_add(delta << 9)` with delta = `i_blocks` change from allocating new tree blocks (`extents.c:272-275`).
5. Write: `e2fsck_write_inode` (`extents.c:281`); `i_blocks` is adjusted by `ext2fs_iblk_sub_blocks` (step 2) and by the allocations inside `ext2fs_extent_insert` (`extents.c:218`). The separate `e2fsck_rewrite_extent_tree` (`extents.c:289-318`, recounts with `ext2fs_count_blocks`) is not on this path. traced.
6. Tree shape produced: up to 4 extents in the inode (`i_block` holds 4); more than 4 extents -> `ext2fs_extent_insert` splits the root into a leaf block allocated by `ext2fs_extent_node_split` (new extent tree block, allocated near the goal; `unobserved` physical position). A 40000-block contiguous file gives 2 extents (32768 + 7232), depth 0, inside the inode. traced.

For a file bigger than 4 x 32768 blocks (> 512 MiB at 4 KiB blocks, and contiguous) the rebuild needs one tree block (depth 1). traced for the rule, tree block placement unobserved.

### 4.4 Quota side effect (record sets with `quota`)

Rebuild frees indirect/extent-tree blocks and allocates new tree blocks: `quota_data_sub`/`quota_data_add` change the dict (`extents.c:216`, `275`); the quota files are then different from the dict (the old usage counted the freed indirect blocks via `pb.num_blocks`), so the file is rewritten at the end of the run (route A, 3.4). A `bmap2extent` run on a quota volume rewrites the quota files. traced.

### 4.5 Prompts and exit

- `bmap2extent` scheduling does not call `fix_problem`; only `PR_1E_PASS_HEADER` (`PROMPT_NONE`, `problem.c:1427-1429`) and `PR_1E_OPTIMIZE_EXT_ERR` on failure (`PROMPT_NONE`, `1432-1435`) are printed.
- the shape optimisation (no `bmap2extent`) asks `PR_1E_CAN_COLLAPSE_EXTENT_TREE`/`PR_1E_CAN_NARROW_EXTENT_TREE` (`PROMPT_OPTIMIZE`, flags `NO_OK|PREEN_NO|PREEN_OK|NOT_A_FIX`, `problem.c:1458-1465`): under `-p` the default is no (`PR_PREEN_NO`, `problem.c:2560-2563`), under `-y` yes, under `-n` not asked (`e2fsck_rebuild_extents_later` refuses under `-n`). So an optimisation rebuild needs `-y` or interactive; `bmap2extent` works under `-p` too.
- "rebuild" decision rule when not converting (`e2fsck_should_rebuild_extents`, `extents.c:569-618`): rebuild when the tree can lose a level (`num_extents` of level i < `max_extents` of a shallower level j < i) or a level has more than one block's worth of free entry slots (`max_extents - num_extents > (blocksize - 12) / 12`), or `max_depth > 4` (`MAX_EXTENT_DEPTH_COUNT`: assumed 5, defined in `e2fsck.h`, not followed). A tree already minimal (inline, 4 extents or fewer, depth 0) is never rewritten. A file with depth 0 and 2 extents is not touched. traced.

### 4.6 Does EXT4-VAL-EXTENT-008 produce its form from the build in the record?

- Premise "run longer than the limit" exists only in memory: on disk an initialized extent is at most 32768 blocks, so the pre-state never contains an over-limit entry; the rebuild re-splits what `load_extents` merged. The on-disk result of the rebuild equals the kernel's usual split (32768 + remainder). A reader test of "extent of exactly 32768 initialized blocks" is produced by any writer; what only e2fsck adds is the re-merge and re-split. traced.
- A block-mapped input needs a physically contiguous data run across the indirect blocks, which an indirect-mapped file normally lacks (4.3 step 1). With `-E bmap2extent` on such a file the result is many extents of at most one indirect-block span (about 12, then 256 or 1024 per piece for 1 KiB/4 KiB blocks) and does not reach 32768. Build the premise from an extent file (the kernel or an `fs->now` writer wrote 32768-block extents; e2fsck merges and re-splits them to the same shape) or with a non-extent file whose run was created contiguous by direct block writes (debugfs/field edits). unobserved.
- To exercise the split of an unwritten run: 32767 (4.3 step 3).
- The input's `requires extent` is not what makes the rebuild possible (e2fsck sets the feature, 4.1), but a volume without the `extent` flag at mke2fs has block-mapped files by default: that is how a block-mapped premise is obtained (`mke2fs -O ^extent`, then e2fsck sets the feature). traced.

## 5. Base layouts

None. The input file has no `base_layout` line and no `recipe` line (all 18 lines are build entries; `how` text of EXT4-QUOTA-001/-004/-008/-009/-017/-018 names `mke2fs`, which has its own trace unit).
For the check units: the quota files that e2fsck leaves (when it rewrites) are laid out in 3.5; the inode it leaves in 3.5; the moved inode in 3.2; the extent root it leaves in 4.3. Layout of the volume itself (superblock, descriptors, bitmaps, inode table, journal) is produced by `mke2fs`, not by e2fsck, and is not traced here.

e2fsck changes, on any writable run: superblock `s_state`, `s_lastcheck`, `s_mnt_count`, `s_kbytes_written` (unchanged), error fields, `s_checksum`; every group descriptor checksum and, where flags are recomputed, `bg_flags` (`ext2fs_set_gdt_csum`, `unix.c:2093`); bitmaps are rewritten by `e2fsck_write_bitmaps` (`unix.c:2108`), unchanged content when nothing is wrong. traced for the call, bitmap bytes `assumed`.

## 6. Traps

1. **A consistent quota file is not rewritten** (3.4). Builds that need "the file as e2fsck writes it" (layout 3.5, grace 604800, version 1, free-entry list, 14 entries per block) must first make the file differ in usage (or have orphans, route B). `-f` alone on a correct volume leaves the creator's bytes.
2. **Limits survive, timers and info grace periods do not** (3.8): a removed case's timer variants and a removed case's grace-period variant are not preserved by a rewrite.
3. **e2fsck never creates a quota inode** and cannot set `-O quota` or `-O project`; with `s_prj_quota_inum == 0` the project file is ignored (3.3).
4. **Hide only moves user and group files to 3 and 4** and only when the superblock holds another number (3.2); plain `mke2fs -O quota` already uses 3 and 4: EXT4-QUOTA-001's `how` yields no hide. A step that makes a visible quota inode needs a field edit of `s_usr_quota_inum` plus a regular inode and an `aquota.user` entry in the root.
5. **`move_quota_inode` sets `EXTENTS_FL` from the feature, not from the file's mapping**, and overwrites inode 3/4 blindly (3.2).
6. **Wrong magic type is accepted** by `v2_check_file`; version 0 accepted for reading but only version 1 written (3.5).
7. **Quota charge uses the pass-1 walk, not `i_blocks`; inodes 3..10 never charged; `s_first_ino` moves the boundary; orphan file, project inode, EA inodes excluded; EA inode references charge the referencing inode by value size** (3.7).
8. **Project usage needs inode size > 128 and `i_extra_isize` covering `i_projid`**; otherwise charged to project id 0 / skipped (3.6).
9. **`-p` halts on `PR_0_INVALID_QUOTA_INO`**; `PR_6_UPDATE_QUOTAS`, `PR_0_HIDE_QUOTA`, `PR_1_QUOTA_*` are `PREEN_OK` (3.3, 3.4). `-n` writes nothing at all.
10. **No `-f`, no check**: a clean volume exits before pass 1 (1). `orphan_file` + `orphan_present` forces a check.
11. **`-E bmap2extent` does not imply `-f`, sets feature `extent` itself, refuses `-n` silently (nothing is converted), skips inodes below `s_first_ino`, inline files, zero-link inodes, and directories that will be rehashed** (4.1, 4.2).
12. **bmap2extent on a quota volume rewrites the quota files** (4.4), so the result shows 3.5's layout.
13. **A block-mapped file rarely holds a physically contiguous run across indirect blocks**, so "run over 32768" cannot come from a block-mapped file written normally (4.3, 4.6). Merging of adjacent kernel extents is the realistic route.
14. **Every rewrite of a quota file frees and reallocates its blocks and resets the inode** (`i_uid`, `i_generation`, times, `i_crtime` set to the rewrite time): physical block numbers and inode times change between runs (3.5).
15. Under `-p`, extent optimisation (not `bmap2extent`) defaults to no (`PR_PREEN_NO`) (4.5).

<!-- trace round 2026-12-11 -->
# Trace round (whole catalog), 2026-12-11

## Round 2 (trace round): options, operations and bases not covered above

Source tree: `e2fsprogs` = `$HOME/.cache/corpus-src/e2fsprogs/v1.47.4`. Pointers `e2fsprogs:path:line symbol`; `lib/` = `lib/ext2fs/`.
Marks: `traced` = followed in the code; `documented` = stated in a comment or header only; `unobserved` = runtime state, kernel, host or a path not followed (reason given).
Inputs: `.corpus-work/ext4/trace-round/inputs/e2fsck.jsonl` (48 lines), `e2fsck.options.tsv`, `bases.jsonl`.

### R0. Index: input record -> section

| record(s) | e2fsck operation | section |
|---|---|---|
| EXT4-VAL-HTREE-004/-003/-004/-006/-010/-015/-016/-959/-2000/-2001/-2300/-941, EXT4-VAL-CSUM-010 r1, EXT4-VAL-DIR-009, EXT4-VAL-CASEFOLD-002/-007/-012/-013/-024/-2000 | `-D` and automatic directory rehash (pass 3A) | R2-R6 |
| EXT4-VAL-CSUM-010 r4 | `ext2fs_link` into an htree directory | R7 |
| EXT4-VAL-EXTENT-001, EXT4-INODE-002 | pass 3 `/lost+found` creation | R8 |
| EXT4-VAL-LINK-002 | pass 4 link count of a directory | R9 |
| a removed case | `e2fsck_clear_inode` / `deallocate_inode` | R10 |
| EXT4-VAL-JOURNAL-002, EXT4-VAL-SUPER-004 base | journal checks, `-E journal_only`, journal recreation | R11 |
| EXT4-VAL-FASTCOMMIT-024, EXT4-VAL-SUPER-020 | fast-commit replay state | R12 |
| EXT4-VAL-SUPER-003, EXT4-VAL-SUPER-003 | MMP start/stop/repair | R13 |
| EXT4-SPECIAL-002, EXT4-SPECIAL-002/-7101 | `-c`, `-l`, `-L` (bad blocks inode) | R14 |
| EXT4-ALLOC-009, EXT4-ALLOC-009 | `-E discard`, `ext2fs_set_gdt_csum`, bitmap writing | R15 |
| EXT4-SB-025/-040/-041/-046/-081/-085/-086/-089/-092, a removed case | final superblock state, backups | R16 |
| EXT4-VAL-CSUM-012 | EA block rewrite | R17 |
| `-f`, `-y` rows of the options file | invocation order, skip path | R1, Corrections |
| `-E` (`discard`), `-c`, `-l`, `-L`, `e2fsck.conf indexed_dir_slack_percentage` | options | R15, R14, R5 |
| `mkfs.ext4:*`, `tune2fs:*` rows of the options file | mke2fs/tune2fs options named by e2fsck routes; not e2fsck options | mke2fs and tune2fs traces |

## Corrections

1. **"Without `-f` a clean volume ... is not checked at all (exit 0, nothing written, quota files untouched)"** (section 1, row `-f`; trap 10 repeats the idea). Wrong in four ways.
   - `check_super_block` runs BEFORE `check_if_skip` (`e2fsprogs:e2fsck/unix.c:1885` then `:1888`). Everything in it happens without `-f`: orphan release (`e2fsck/super.c:1297 release_orphan_inodes`), the journal-inode backup (`super.c:1366 e2fsck_move_ext3_journal`, `journal.c:1788-1800`), the dirhash hint (`super.c:1376`, `850-872`), quota hide (`super.c:1381`), future-time repairs (`super.c:1336-1359`), `extent` feature set by `bmap2extent` (`super.c:1086-1089`). Journal replay also precedes it (`unix.c:1788-1824`).
   - `check_if_skip` itself writes: it sets `s_free_inodes_count` and `s_free_blocks_count` to the group-descriptor sums when they differ (`unix.c:432-449`; `PR_0_FREE_INODE_COUNT`/`PR_0_FREE_BLOCK_COUNT` are `PROMPT_NONE`, `problem.c:429-436`), except under `-E journal_only` (`goto skip`, `unix.c:371-372`).
   - Both exits go through `ext2fs_close_free` (`unix.c:483`), which flushes a dirty superblock (`lib/closefs.c:508-512`): so those edits reach the disk (primary superblock and primary descriptors only, `MASTER_SB_ONLY` is set, `unix.c:1672`; `closefs.c:390-404`). traced.
   - A yes answer to any problem that has a prompt and is not `PR_NOT_A_FIX`, given inside `check_super_block`, sets `E2F_FLAG_PROBLEMS_FIXED` (`problem.c:2669-2672`) and `check_if_skip` returns at once (`unix.c:355`): the full check runs without `-f`. `PROMPT_NONE` problems (`PR_0_HIDE_QUOTA`, `PR_0_BACKUP_JNL`, `PR_0_DIRHASH_HINT`) do not set it. traced.
   - Also: `-c`, `-l`, `-L` skip `check_if_skip` (`unix.c:368`), `orphan_file` + `orphan_present` forces the check (`unix.c:374-376`). `-D` does not force it (no reference to `COMPRESS_DIRS` in `check_if_skip`). traced.
2. **Section 4.1: "`-E bmap2extent` ... on a clean volume without `-f` the run exits in `check_if_skip` with no work"**. True for the conversion, but the superblock edit is not lost: `ext2fs_set_feature_extents` + `ext2fs_mark_super_dirty` happen in `check_super_block` (`super.c:1086-1089`), and the skip exit flushes (`unix.c:483`, `closefs.c:508-512`). A run without `-f` leaves feature `extent` set on disk and converts nothing. (With `-n` the fs is opened read-only and the existing statement stands.) traced.

## R1. Order of one run (facts the later sections rely on)

| step | what | pointer | mark |
|---|---|---|---|
| 1 | `PRS`; clock: `ctx->now` = env `E2FSCK_TIME` if set, else `time(0)`; `E2FSCK_TIME` leaves `E2F_FLAG_TIME_INSANE` clear, an unset env with a clock before 2010-01-01 sets it | `e2fsck/e2fsck.c:38-45` | traced |
| 2 | open: flags `SKIP_MMP|THREADS|NOFREE_ON_ERROR|64BITS`, plus `RW|EXCLUSIVE` unless `-n` | `unix.c:1500-1522` | traced |
| 3 | MMP check, close, reopen with MMP started (R13) | `unix.c:1753-1764` | traced |
| 4 | `e2fsck_check_ext3_journal` (R11), then replay if `needs_recovery`, close, restart | `unix.c:1773-1824` | traced |
| 5 | `fs->flags |= MASTER_SB_ONLY` (only primary superblock and primary descriptors are written unless something clears it) | `unix.c:1672` | traced |
| 6 | `check_super_block`, `check_if_skip`, `check_resize_inode`, `read_bad_blocks_file` (R14) | `unix.c:1885-1895` | traced |
| 7 | `fs->now = ctx->now`: every `ext2fsP_get_time(fs)` in library calls (`write_new_inode`, `ext2fs_flush2` `s_wtime`, `update_bb_inode`) returns `ctx->now` | `unix.c:1709`; `lib/ext2fsP.h:29-34` | traced |
| 8 | `e2fsck_run`: passes 1, (1B-1E), 2, 3 (+3A), 4, 5 | `unix.c:1938` | traced |
| 9 | journal recreation (R11), orphan file checks, quota (existing trace 3.4) | `unix.c:1941-2059` | traced |
| 10 | final state (existing trace section 1 row `final state`), `e2fsck_write_bitmaps`, `ext2fs_flush` | `unix.c:2074-2117` | traced |

## R2. `-D` and the other triggers of pass 3A (directory rebuild)

**Which directories are rebuilt.**

| trigger | condition | pointer | mark |
|---|---|---|---|
| `-D` | every directory in the in-memory directory map (`all_dirs`), whether or not `dir_index` is set; `-D` with `-n` is fatal, `-D` with `-E fixes_only` (or env `E2FSCK_FIXES_ONLY`) is fatal | `rehash.c:1140,1150-1152,1173`; `unix.c:1008-1013,1040-1047` | traced |
| pass 1, no option needed | feature `dir_index` set, not `-n` (the list `dirs_to_hash` exists), inode is a directory, not the lost+found found at the start of pass 1, no `INDEX_FL`, and `i_size / blocksize >= 3` | `pass1.c:1248-1252,3717-3721,1426,2201` | traced |
| pass 2 | a duplicate entry (`PR_2_REPORT_DUP_DIRENT`), a bad htree (`parse_int_node` `clear_and_exit` calls `clear_htree` which clears `INDEX_FL` and schedules), a leaf without a checksum tail on `metadata_csum`, a modified leaf that cannot take a tail | `pass2.c:766,1283,1701,1765`; `1969-1978` | traced |
| gate | `-D` alone does not make e2fsck run: without `-f` (and no other reason) the check is skipped (Corrections 1). `-D` with `-p`: `PR_3A_PASS_HEADER` is `PROMPT_NONE`, `PR_PREEN_NOMSG`; the duplicate-name prompts of R3 are not `PREEN_OK` | `problem.c:2044-2046,1776-1783,1869-1871` | traced |

**Path.** `e2fsck_pass3` -> `e2fsck_get_lost_and_found(ctx, 1)` (creates `/lost+found` first, R8) -> `e2fsck_rehash_directories` -> per directory `e2fsck_rehash_dir` -> `fill_dir_block` (via `ext2fs_block_iterate3`) -> sort -> `duplicate_search_and_fix` -> `copy_dir_entries` -> `calculate_tree` (if not compressed) -> `write_directory` (`e2fsck_expand_directory`, `write_dir_block`, `ext2fs_punch`) -> quota/extent follow-ups. `pass3.c:117,123`; `rehash.c:1126-1204,985-1124`. traced.

**Guards in `e2fsck_rehash_dir` (`rehash.c:985-1124`).**
- directory has `EXT4_INLINE_DATA_FL` and feature `inline_data`: returns 0 at once, nothing written (`1003-1005`). traced.
- not in `inode_dir_map` (cleared inodes): skipped (`1173`). traced.
- `compress` (linear rewrite, no index): feature `dir_index` missing OR `i_size / blocksize < 2` (`1022-1025`). A directory of 2 or more blocks on a `dir_index` volume starts as hashed.
- hashed run: if the live non-dot entries total less than `blocksize - 24` bytes of `rec_len` (`fd.dir_size`, each entry counted as `ext2fs_dir_rec_len(name_len, extended)`), the whole read is redone as `compress` (`1045-1050`). A directory of N blocks with at least `blocksize - 24` bytes of live entries is indexed, however sparse the blocks were.
- `-n`: after sorting and duplicate repair `retval = 0` and nothing is written (`1072-1075`); `-n` with `-D` cannot reach it (fatal at option parse); other schedules (pass 1/2) under `-n` do not exist (`dirs_to_hash` is not created, `pass1.c:1248-1249`).
- block with `*block_nr == 0` read as an empty block (`fill_dir_block:144-147`); `offset + blocksize > i_size` -> `EXT2_ET_DIR_CORRUPTED`, the directory is left alone and `PR_3A_OPTIMIZE_DIR_ERR` prints (`138-141`, `rehash.c:1185-1188`). A name_len of 0 on a live entry, an entry running past the block, `rec_len` not a multiple of 4, or too short for name + header (+ 8 hash bytes when extended): `DIR_CORRUPTED` (`175-188`). traced.
- csum errors on read are ignored (`fs->flags |= IGNORE_CSUM_ERRORS` around the read, `149-154`). traced.
- holes in the block map of the directory: not followed (`ext2fs_block_iterate3` flags 0; what `write_dir_block` does for the logical positions): unobserved.

**Parameter rules.** `-D` + `-n`, `-D` + `fixes_only`: fatal. `-D` + `bmap2extent`: allowed; every rehashed directory ends with `e2fsck_rebuild_extents_later` (`rehash.c:1113-1114`), otherwise `e2fsck_check_rebuild_extents` (`1116`) which can still rebuild by the shape rule (existing trace 4.5). `-D` does not need `-E`. traced.

## R3. Reading and sorting (what survives a rebuild)

- Entries with `inode == 0` are dropped (`fill_dir_block:183-184`). In a hashed run `.` and `..` are not entries: `..`'s inode is remembered as `fd.parent`, which feeds the new root's `..` (`189-196`, `set_root_node:677`); `.` is rewritten with `ino` itself. If there was no `..`, `parent` is 0. traced.
- Hash per entry: `hash_alg = s_def_hash_version`, `+3` (the unsigned variant) when `s_flags & EXT2_FLAGS_UNSIGNED_HASH` and the version is 0..2 (`fill_dir_block:160-163`). `ext2fs_dirhash2(hash_alg, name, len, fs->encoding, EXT4_CASEFOLD_FL of the inode, s_hash_seed, &hash, &minor)`. The seed: used only when not all four words are zero, else the built-in MD4 constants (`dirhash.c:211-225`). The returned hash is `hash & ~1` (`dirhash.c:266`); the minor hash is unmasked. No remapping of `0xFFFFFFFE`: the kernel's `0xFFFFFFFC` remap does not exist here (EXT4-VAL-HTREE-016). traced.
- Legacy hash: `dx_hack_hash` (`dirhash.c:126-146`); half_md4: 32-byte chunks, `hash = buf[1]`, `minor = buf[2]` (`237-247`); tea: 16-byte chunks, `hash = buf[0]`, `minor = buf[1]` (`251-261`). `str2hashbuf` computes its pad word from the length of the REMAINING string (`pad = len | len<<8 | ...`, `148-179`) before clamping to `num*4`, so name lengths 15/16/17 (tea) and 31/32/33 (half_md4) cross the chunk boundary at `while (len > 0)` (EXT4-VAL-HTREE-010). traced.
- Casefold: when the inode has `CASEFOLD_FL` and `fs->encoding` is loaded, the name is passed through the table's `casefold` (NFD + full casefold); `-EINVAL` (invalid UTF-8, e.g. `0xC3 0x28`) falls to the raw name (`dirhash.c:287-306`, `nls_utf8.c:892-921`); any other negative return aborts the rebuild of that directory with that error. The `strict` flag (`s_encoding_flags`) is NOT read by rehash (only pass 2 reads it, `pass2.c:1084-1087`). If the feature is set but the table did not load, `unix.c:1853-1857` stops before any of this. traced.
- Sort key: `(hash, minor_hash, then name)`; name compare is `memcmp` over the shorter length, then length, then inode DESCENDING (`rehash.c:260-283`); casefold directories compare with `ext2fs_casefold_cmp` first (`285-308`). A `compress` run sorts by hash from index 2 up (assuming `.` and `..` are the first two entries read), then re-sorts those by inode number (`1058-1064,1078-1080`): a linear rewrite is ordered by inode number, not by creation order. traced.
- Duplicates: adjacent same name (casefold-aware) -> `PR_2_DUPLICATE_DIRENT` (`PROMPT_CLEAR`, flags 0, not `PREEN_OK`) when the inode is the same; otherwise for an encrypted directory `PR_2_NON_UNIQUE_FILE_NO_RENAME` drops the later entry; otherwise the later name is mutated (`mutate_name`: append `~0`, increment the digit run) and `PR_2_NON_UNIQUE_FILE` (`PROMPT_NULL`, flags 0) renames it and recomputes its hash (`455-535,399-453`). Under `-p` these halt. traced.

## R4. Writing the leaves (`copy_dir_entries`, `rehash.c:538-653`)

| item | value | pointer |
|---|---|---|
| slack percentage | `e2fsck.conf [options] indexed_dir_slack_percentage`, default 20, read once on first use; a value above 100 becomes 20; the file is `e2fsck.conf` (env `E2FSCK_CONFIG` overrides the path) | `rehash.c:555-562`; `unix.c:1055-1058` |
| usable bytes per leaf | `blocksize - csum_size`, `csum_size` = 12 (`struct ext2_dir_entry_tail`) when `metadata_csum` | `564-565,581` |
| `slack` | compress: 12 (20 when entries carry hashes); hashed: `usable * pct / 100` (integer), never below 12 (20) | `582-585` |
| leaf numbering | hashed: block 0 is the root, leaves start at block 1; compress: first output block is block 0 | `572,576` |
| placing an entry | `rec_len = ext2fs_dir_rec_len(name_len, extended)`; if `rec_len > left` the leaf is closed: its last entry's `rec_len` is extended by `left` (`left += prev_rec_len`), the tail is initialised (`ext2fs_initialize_dirent_tail`), a new zeroed block starts | `590-608` |
| closing by slack | after an entry is placed, if `left < slack` the leaf is closed at once, the entry's `rec_len` grows by `left` | `633-642` |
| `outdir->hashes[block]` | hash of the leaf's first entry, with bit 0 set (`\| 1`) when it equals the hash of the previous leaf's last entry (a continued hash chain) | `611-616` |
| entry fields | `inode`, `name_len`, `file_type` copied; `rec_len` as computed; name bytes copied; with hashes (below) the two hash words follow the name at the next 4-byte boundary | `617-632` |
| last leaf | `rec_len + left` on the last entry, tail initialised | `645-650` |
| checksum | not computed here: `ext2fs_write_dir_block4` computes the tail crc at write (R6) | `rehash.c:930` |

Leaf capacity for an entry of `rec_len` r in a leaf of `U` usable bytes with slack `S`: entries are added while `r <= left`; the leaf closes after the entry that leaves `left < S`. Worked, no extra bytes of overhead:

| block size, csum | `U`, `S` (20 %) | 255-byte names (`r = 264`): per leaf | 4-byte names (`r = 12`): per leaf |
|---|---|---|---|
| 1024, no csum | 1024, 204 | 3 (left 232 after the third, the fourth needs 264) | 69 (left 208 after 68, 196 after 69) |
| 1024, csum | 1012, 202 | 3 (left 220) | 68 (left 196) |
| 4096, no csum | 4096, 819 | 13 (left 664; 928 after 12) | 274 (4096 - 12n < 819 first at n = 274) |
| 4096, csum | 4084, 816 | 13 (left 652; 916 after 12) | 273 (4084 - 12n < 816 first at n = 273) |
| 65536, no csum | 65536, 13107 | 199 (left 13000; 13264 after 198) | 4370 (65536 - 12n < 13107 first at n = 4370) |
| 65536, csum | 65524, 13104 | 199 (left 12988; 13252 after 198) | 4369 (65524 - 12n < 13104 first at n = 4369) |

All values traced; per-leaf counts are exact for equal-length names only. The last leaf of a directory is not extended by slack, it takes the rest (`645-650`).

## R5. Writing the index (`calculate_tree`, `set_root_node`, `set_int_node`, `rehash.c:656-881`)

Let `L` = number of leaves, `nblks = L + 1` (root counted). `c1` = root limit.

| item | value | pointer |
|---|---|---|
| root block (block 0) | `.` entry: `inode = ino`, name `.`, `file_type = 2` if feature `filetype` else 0, `rec_len 12` (raw store). `..` entry at 12: `inode = fd.parent`, `rec_len = blocksize - 12` (raw store), type as above. `dx_root_info` at 24: `reserved_zero 0`, `hash_version = s_def_hash_version` (NOT the `+3` form; `6` = siphash when the inode is encrypted and casefolded), `info_length 8`, `indirect_levels` 0/1/2, `unused_flags 0`. `countlimit` at 32 (overlays `dx_entry[0].hash`), entries from 32. | `set_root_node:656-703` |
| root `limit` | `(blocksize - (32 + csum)) / 8`, `csum` = 8 (`struct ext2_dx_tail`) with `metadata_csum` | `697-699` |
| interior node | fake dirent `{inode 0, rec_len = blocksize}` stored through `ext2fs_set_rec_len` (plain value below 65536; `EXT4_MAX_REC_LEN` = 65535 for a 64 KiB block), `countlimit` at 8, limit `(blocksize - (8 + csum)) / 8`. In a 64 KiB leaf without csum the last entry's `rec_len` is likewise stored as 65535 | `set_int_node:706-726`; `lib/dir_iterate.c:42-60` |
| shape rule | `L <= c1`: root only, `indirect_levels 0`, entry i -> block i, hash of leaf i for i > 1 (entry 0 has no hash) | `793-803` |
| | `L <= c1 * interior_limit` (`ext2fs_htree_intnode_maxrecs(fs, c1)`, `ext2fs.h:2240`): `indirect_levels 1`; interior nodes are filled to their limit one after another; only the last is partial | `804-827` |
| | otherwise `indirect_levels 2` (three levels), with NO test of feature `large_dir`; `ENOSPC` when the root, level-1 and level-2 are all exhausted | `828-875`, `809,835` |
| block numbers | leaves are `1..L`; interior nodes are appended after the leaves in the order they are allocated (root's `block` = `outdir->num` at allocation) | `728-766` |
| counts | an interior node's `count = limit` when full (set when the next one is allocated), the last gets `limit - c2`; root `count = limit - c1` | `739-741,826,869-877` |
| directory size | `i_size = outdir->num * blocksize` where `num = 1 + L + interior nodes` | `write_directory:976` |

Worked, 1 KiB blocks (limits: root 124 / 123 with csum; interior 127 / 126 with csum):

| case | names | leaves L | tree | pointer |
|---|---|---|---|---|
| EXT4-VAL-HTREE-005 (csum, 255-byte names) | 369 | 123 (3 per leaf) | root only, `count = limit = 123`, `indirect_levels 0`, `i_size = 124 * 1024`. 370 names give 124 leaves and two levels | `793` |
| EXT4-VAL-HTREE-005 (no csum, 255-byte names) | 400 | 134 (3 per leaf, last has 1) | two levels: interior 1 holds leaves 1-127 (`count = limit = 127`), interior 2 holds leaves 128-134 (`count 7`), root `count 2`, root entry 1 hash = hash of leaf 128; blocks 0, leaves 1-134, interior 135 and 136, `i_size = 137 * 1024` | `804-827` |
| EXT4-VAL-HTREE-007 (three levels) | `L > c1 * interior_limit` = 124*127 = 15748 leaves (no csum) / 123*126 = 15498 (csum) | >= 15749 / 15499 | `indirect_levels 2` (the route text "more than 124 * 127 = 15748 leaf blocks" is the same bound, no csum) | `828-833` |
| 4 KiB limits | root 508 / 507, interior 511 / 510 | two levels above 508 (507) leaves; three above 508*511 = 259588 (507*510 = 258570) | | |
| 64 KiB limits (EXT4-VAL-DIR-009) | root 8188 / 8187, interior 8191 / 8190 | two levels above 8188 (8187) leaves = 512 MiB of 64 KiB leaf blocks | | |

Parameter rules: the leaf slack percentage is the only knob; `-D` has no option for the hash version (it takes `s_def_hash_version`; EXT4-VAL-HTREE-019's route sets that field with `tune2fs -E hash_alg=` or `mke2fs.conf hash_alg`, `mke2fs.c:3402-3407`, default `half_md4`).

## R6. Writing the directory (`write_directory`, `write_dir_block`, `rehash.c:894-983`)

1. `e2fsck_expand_directory(ctx, ino, -1, outdir->num)` (`pass3.c:861-917`): allocates and zero-initialises extra blocks if the directory has fewer than `outdir->num` blocks, near the last block (`ext2fs_new_block2(fs, last_blk, block_found_map)`, `ext2fs_block_alloc_stats2`), writes inode size `(last_block + 1) * blocksize`, `i_blocks`. traced.
2. `ext2fs_block_iterate3` over the directory's mapped blocks: logical block `b < outdir->num`: its output block is written in place (the physical blocks do not move); for the lost+found directory every further block is rewritten as an empty directory block (`ext2fs_new_dir_block(fs, 0, 0)`) and counted into `outdir->num`; for any other directory the tail is left for the punch. `ext2fs_write_dir_block4` computes the checksum (leaf tail crc32c over seed, inode number, `i_generation`, the entries; interior/root `dx_tail` over seed, inode, generation, the entries up to `count`, the first 4 bytes of the tail, 4 zero bytes). `lib/csum.c:192-235,254-293,366-408,452-466`. traced.
3. Re-read the inode (the expansion may have changed it); `INDEX_FL` cleared when compressed, set when hashed; `ext2fs_inode_size_set(outdir->num * blocksize)`; `ext2fs_punch(fs, ino, inode, NULL, outdir->num, ~0)` frees blocks past `num` (and writes the inode). So a directory that shrinks gets its tail blocks released and its `i_blocks`/`i_size` reduced; one that grows has been expanded in step 1. `rehash.c:942-983`. traced.
4. Times are NOT touched: `i_mtime/i_ctime/i_atime` stay as they were (no `now` store in this path), unlike the kernel. traced for the code on the path; `ext2fs_write_inode` does not set times (`lib/inode.c`, not followed in full): unobserved for the rest of the library.
5. Quota: `quota_data_sub` of the freed bytes when `osize > new size` (`1104-1111`). Extents: `e2fsck_rebuild_extents_later` / `e2fsck_check_rebuild_extents` (`1113-1117`). traced.
6. Group descriptors and superblock: only through block alloc/free statistics and the final `ext2fs_set_gdt_csum` (R15). traced.

## R7. `ext2fs_link` into an htree directory (EXT4-VAL-CSUM-010 route 4; e2fsck uses it for lost+found links and `.journal` moves)

- `ext2fs_link` -> `INDEX_FL` set -> `dx_link` (`lib/link.c:609-626,557-600`). `dx_lookup` accepts only root `hash_version` 0, 1 or 2 (siphash from R5 gives `EXT2_ET_DIRHASH_UNSUPP`), adds 3 for `s_flags UNSIGNED_HASH`, refuses `indirect_levels >= ext2_dir_htree_level(fs)` (`91-169`). A leaf with room takes the entry via `link_proc` (the entry that follows an empty one is absorbed; a used entry is split when its `rec_len` exceeds its need by the new `rec_len`).
- No room: `dx_grow_tree`. It appends one block (`ext2fs_fallocate` with `FORCE_INIT|ZERO_BLOCKS`, size + 1 block). If the lowest tree level that has a free slot is the leaf level, `dx_split_leaf` splits the leaf by sorted hash: from the highest hash downwards entries move to the new block while `move_size + size/2 <= blocksize/2`; the new index entry's hash is the first moved hash, `+1` when it equals the previous hash. A full interior node is split in two halves (`count/2`); a full root grows the tree by one level (root count 1, `indirect_levels + 1`). `dx_move_dirents` repacks both leaves (entries at `EXT2_DIR_REC_LEN`, last entry stretched to the block end minus the tail). `lib/link.c:374-555`. traced.
- Unlike pass 3A there is no slack: a split leaf is about half full; leaves from `-D` are filled to `100 - slack` percent. traced.

## R8. Pass 3: creating `/lost+found` (EXT4-VAL-EXTENT-001, EXT4-INODE-002)

Path: `e2fsck_pass3` -> `e2fsck_get_lost_and_found(ctx, 1)` (`pass3.c:116-117,391-595`).
- Skipped when `-n` (`READONLY`, `pass3.c:116`). Found: `ext2fs_lookup(ROOT, "lost+found")`; kept when it is a directory (not inline, not encrypted); a non-directory, an inline-data or an encrypted entry is unlinked after a prompt (`PR_3_LPF_NOTDIR`, `PR_3_LPF_INLINE_DATA`, `PR_3_LPF_ENCRYPTED`, all `PROMPT_*` with flags 0), which restarts the run if it was a directory (`E2F_FLAG_RESTART`). traced.
- Missing: `PR_3_NO_LF_DIR` (`PROMPT_CREATE`, `PREEN_OK`, `problem.c:1902-1904`): answered yes under `-y` and `-p`.
- Block: the one reserved at the end of pass 1 (`pass1.c:950-967,2086`: `ext2fs_new_block2(fs, 0, block_found_map)` = the first block not in use in the found map, goal 0, only if the lookup failed), marked used by `ext2fs_block_alloc_stats2(blk, +1)` (clears `BLOCK_UNINIT` of its group, adjusts counts). If none was reserved, the same call is made now (`pass3.c:491`). traced.
- Inode: `ext2fs_new_inode(fs, ROOT, 040700, inode_used_map)` = first free inode at or above `max(first_ino, first inode of the group of ROOT)`, i.e. `s_first_ino` (11) when free (`lib/alloc.c:88-141`); `ext2fs_inode_alloc_stats2(.., +1, isdir=1)` (`bg_used_dirs_count + 1`, clears `INODE_UNINIT`, updates `bg_itable_unused`). traced.
- Inode contents (`pass3.c:530-538`, then `ext2fs_write_new_inode`, `lib/inode.c:1038-1074`): `i_mode 040700`, `i_uid/i_gid 0`, `i_size = blocksize`, `i_atime = i_ctime = i_mtime = ctx->now` (32-bit store, see below), `i_links_count 2`, `i_blocks = blocksize/512` (`ext2fs_iblk_set(1)`), `i_block[0] = blk`, `i_block[1..14] = 0`, **`i_flags = 0`: block-mapped, no `EXTENTS_FL`, even when feature `extent` is set**. `write_new_inode` copies the first 128 bytes and writes `i_extra_isize = 32` and `i_crtime = fs->now` for records above 128 bytes; every `_extra` time field (`i_ctime_extra`, `i_mtime_extra`, `i_atime_extra`, `i_crtime_extra`) is 0 (the local struct had `i_extra_isize 0`, so `ext2fs_inode_xtime_set` stored the plain 32-bit form; and the 128-byte copy drops the rest anyway), `i_projid 0`; `i_checksum_lo/hi` computed on write (`has_hi` since `i_extra_isize >= 4`). traced.
- Data: `ext2fs_new_dir_block(fs, ino, ROOT, &block)`: `.` (inode, rec_len 12) and `..` (ROOT, rec_len `blocksize - 12 - 12` with csum), `file_type 2` when `filetype`; with `metadata_csum` the 12-byte tail at `blocksize - 12`. Written after the inode (the csum needs it). traced.
- Link: `ext2fs_link(ROOT, "lost+found", ino, EXT2_FT_DIR | EXT2FS_LINK_EXPAND)` (R7 when root is indexed; else the first entry that fits, expanding the root directory by one block if full). `e2fsck_adjust_inode_count(ROOT, +1)` rewrites root's `i_links_count + 1` on disk (`pass3.c:651-690`). Quota: `quota_data_add(cluster size)`, `+1` inode. traced.
- Size: one block. It grows only when `e2fsck_reconnect_file` needs room (`pass3.c:628`). A `mke2fs` lost+found is larger (`misc/mke2fs.c:550-586`: expand until 16 KiB, at least 2 blocks, at most 11 expansions: 12 blocks at 1 KiB, 8 at 2 KiB, 4 at 4 KiB, 2 at 64 KiB). traced.

## R9. Pass 4: directory link counts (EXT4-VAL-LINK-002)

`e2fsck_pass4`, `pass4.c:153-309`:
- skipped inodes: the project quota inode, the orphan file, the bad blocks inode, and `2 < ino < s_first_ino` (`212-215`).
- `link_counted` = number of directory entries pass 2 saw, saturated at 65500 by `ext2fs_icount` (`lib/icount.c:74 icount_16_xlate`), so a counted value above `EXT2_LINK_MAX` (65000) is visible (`ext2_fs.h:97`). A directory with `link_counted > 65000`: if feature `dir_nlink` is missing, `PR_4_DIR_NLINK_FEATURE` (`PROMPT_FIX`, flags 0: halts under `-p`) sets `dir_nlink` in the superblock (`pass4.c:254-260`); then `link_counted = 1` regardless of the answer.
- compare `link_counted` with the stored `i_links_count` (`link_count`); on a difference: `PR_4_BAD_REF_COUNT` (`PROMPT_FIX`, `PREEN_OK`) writes `i_links_count = link_counted` (`263-301`). So the form "directory counted above 65000, `i_links_count == 1`" is produced only when the stored count was NOT already 1; with 1 stored nothing is written.
- a directory with `INDEX_FL`, stored count 1 and counted `> 1` (not above 65000): `PR_4_DIR_OVERFLOW_REF_COUNT` (`PREEN_OK`) rewrites the stored 1 to the exact counted value (`283-291`). A volume built so that e2fsck leaves `i_links_count = 1` must hold more than 65000 subdirectories (or the check is `-n`).
- `i_links_count` is 16 bits: pass 4 never stores above 65500. unobserved for e2fsck's behaviour on counts above 65500 beyond the saturation above.
Defaults: none from `mke2fs.conf`. traced.

## R10. `e2fsck_clear_inode` and `deallocate_inode` (a removed case)

- Callers: pass 1 clears (`e2fsck_clear_inode`, `pass1.c:2860-2896`), pass 2 `e2fsck_process_bad_inode` -> `deallocate_inode` after a `PR_2_BAD_MODE` (`PROMPT_CLEAR`, flags 0: halts under `-p`), bad device/fifo/socket/symlink codes (`pass2.c:2008-2039,1882-1964`). Pass 4 `PR_4_ZERO_LEN_INODE` also (`pass4.c:59-73`). traced.
- On the inode (the disk record, 128-byte `struct ext2_inode` written with `ext2fs_write_inode`, the extra part of a large inode is left as it was): `i_flags = 0`, `i_links_count = 0`, `i_dtime = ctx->now & 0xffffffff` raised to `s_inodes_count` when smaller (`lib/ext2fs.h:2400-2411`: values below the inode count are orphan-list links); when `ino < s_first_ino` also `i_block[]` zeroed; the bad blocks inode is zeroed whole. The checksum is recomputed. `i_size`, `i_blocks`, `i_block[]` (for `ino >= first_ino`), `i_mode`, `i_uid`, times other than dtime, and **`i_file_acl`** stay: `deallocate_inode` zeroes `i_file_acl` only in its local copy (`pass2.c:1920`), then re-reads the inode from disk (`1962`) and clears that copy, so the zero is lost. With `i_flags = 0` the extent header in `i_block` is no longer flagged. traced.
- Bitmaps and counts (in memory, flushed at the end): `ext2fs_inode_alloc_stats2(-1)` (inode bitmap bit, group free count, `bg_used_dirs_count` for a directory, `bg_itable_unused` through the final `set_gdt_csum`), data blocks `ext2fs_block_alloc_stats2(-1)` per cluster through `ext2fs_block_iterate3` (not for inline data or when no valid blocks), the EA block refcount `-1` and the block freed when it reaches 0 (the freed EA block is why `i_file_acl` is dangling), quota subtracted. The directory entry that named the inode is cleared in pass 2 in the same run. traced.
- The inode's data blocks stay readable on disk until reused. unobserved (allocator).

## R11. Journal: checks, `-E journal_only`, backup, recreation

`e2fsck_check_ext3_journal` (`journal.c:1503-1628`):
- Nothing to do when there is no `has_journal`, no `needs_recovery`, `s_journal_inum == 0`, `s_journal_dev == 0` and a null `s_journal_uuid` (`1514-1517`): a volume after `tune2fs -O ^has_journal` is left alone by this function (EXT4-VAL-JOURNAL-002's tune2fs form is not touched or repaired by e2fsck). traced.
- `e2fsck_get_journal` (`959-1226`): the journal inode must exist, be a regular file with links, not encrypted, at least `JBD2_MIN_JOURNAL_BLOCKS` (1024) long, all blocks mapped (`process_journal_block`); on `EXT2_ET_BAD_INODE_NUM|BAD_BLOCK_NUM|JOURNAL_TOO_SMALL|NO_JOURNAL` -> `e2fsck_journal_fix_bad_inode`. If `s_jnl_backup_type == EXT3_JNL_BACKUP_BLOCKS` the backup in `s_jnl_blocks` is tried first (`1025-1060`), and if it works and the volume is writable the journal inode is rewritten from it (`1061-1066`). traced.
- `e2fsck_journal_fix_bad_inode` (`1228-1258`): when `has_journal` or `s_journal_inum != 0`, `PR_0_JOURNAL_BAD_INODE` (`PROMPT_CLEAR`, `PREEN_OK`): clears feature `has_journal`, `s_journal_inum = 0`, zeroes `s_jnl_blocks[17]`, sets `E2F_FLAG_JOURNAL_INODE`, clears `MASTER_SB_ONLY`, calls `e2fsck_clear_recover(ctx, 1)` (clears `needs_recovery`, sets `s_state` not valid). **Not touched: `s_jnl_backup_type`, `s_journal_dev`, `s_journal_uuid`.** The result is the EXT4-VAL-JOURNAL-002 form (`has_journal` clear, inum 0, blocks zero, `s_jnl_backup_type` still 1) if the journal is then not recreated. traced.
- Recreation: `unix.c:1941-1963`: after the passes, if `E2F_FLAG_JOURNAL_INODE` and not `invalid_bitmaps`, `PR_6_RECREATE_JOURNAL` (`PROMPT_NULL`, `PREEN_OK|NO_OK`, `problem.c:2283-2285`); on yes: size from `journal_size` computed BEFORE the passes from the backup (`unix.c:1921-1926`: `(s_jnl_blocks[15] << 12) | (s_jnl_blocks[16] >> 20)`, which is in MiB; it is 0 after the zeroing above), `jparams.num_journal_blocks = journal_size` when `>= 1024` (a MiB count used as a block count), else `ext2fs_get_journal_params` default (`ext2fs_default_journal_size`: 1024 blocks below 32768 fs blocks, 4096 below 262144, then 8192, 16384, ...; fast_commit adds `/64`), then `ext2fs_add_journal_inode3(fs, &jparams, ~0ULL, 0)`: goal = start of the group with the most free blocks among the middle group and its neighbours (`lib/mkjournal.c:248-272`), extents flag when feature `extent`, `i_mode 0100600`, `i_links_count 1`, `i_mtime = i_ctime = now`, size = blocks * blocksize, new journal superblock written, `s_jnl_blocks[0..14] = i_block`, `[15] = i_size_high`, `[16] = i_size`, `s_jnl_backup_type = 1` (`write_journal_inode:277-350`). The run with `-n` or answer no leaves the 1058 form. traced; the physical journal location is unobserved (allocator state).
- `-E journal_only` (`unix.c:720-725`): `check_if_skip` goes to `skip` right after replay and the journal checks (`371-372`): nothing after the journal is checked, `s_last_orphan`, orphans and the free counts are left (the EXT4-VAL-SUPER-004 route), the superblock and group descriptors written by recovery/`flush` stay. traced.
- `e2fsck_move_ext3_journal` (`1756-1870`): if `s_jnl_backup_type == 0` or `s_jnl_blocks` differs from the inode's `i_block` (when the type is 1), `PR_0_BACKUP_JNL` (`PROMPT_NONE`, flags 0) copies `i_block` and size into `s_jnl_blocks` and sets type 1, marks the superblock dirty and clears `MASTER_SB_ONLY` (`1788-1800`): an old volume with no backup gets one from e2fsck, without `-f`. A visible journal file (`.journal`, `journal`, `.journal.dat`, `journal.dat` in root, link count 1, inode not 8) is moved to inode 8 (`1805-1870`, rest not followed). traced for the backup part.
- `needs_recovery` with `-n`: warning only (`unix.c:1789-1793`).

## R12. Fast-commit replay state (EXT4-VAL-FASTCOMMIT-024, EXT4-VAL-SUPER-020)

- The replay callback is installed only when the volume has feature `fast_commit` (`journal.c:1203-1206`). Replay: `ext4_fc_replay` (`860-957`). At the start of the replay pass (`fc_current_pass != pass`, `874-898`) it sets `IGNORE_CSUM_ERRORS`, reads the bitmaps, saves `s_state`, sets `s_state |= EXT2_ERROR_FS | EXT4_FC_REPLAY` (0x0002 | 0x0020) and calls `ext2fs_flush`. Primary superblock only (`MASTER_SB_ONLY` is set from open): the flush writes `s_state` as it is in memory (`closefs.c:427-428`), with `VALID_FS` as the saved state had it. At `replay_done` (`943-956`): summary stats recomputed (`ext2fs_calculate_summary_stats(fs, 0)`), bitmaps and super written, `ext2fs_set_gdt_csum`, `s_state = fc_super_state`, `ext2fs_flush`. A handler returning a negative value (`default: -ECANCELED`, `934-936`; the other handlers' errors) leaves the flushed `ERROR_FS|FC_REPLAY` state on disk and stops the run's replay. traced.
- What survives a stop in between (killed process): the journal superblock is cleaned only in `e2fsck_journal_release(reset=1)` after replay (`1685`); so a stop before it leaves `needs_recovery` set, journal `s_start != 0`, the superblock with `ERROR_FS|FC_REPLAY` and the tag effects already applied on disk (each handler writes as it goes). Timing dependent: unobserved.
- After a replay error: `e2fsck_run_ext3_journal` reopens the volume, so `s_state` comes from disk with `FC_REPLAY` still in it, re-adds `ERROR_FS` (`journal.c:1719,1736`) and calls `e2fsck_clear_recover(ctx, 1)` (the volume is marked not valid). If the run then completes with a valid result, the cleanup assignment `sb->s_state = EXT2_VALID_FS` (`unix.c:2084`) clears `FC_REPLAY`. Whether the later passes leave the volume valid: unobserved.

## R13. MMP (EXT4-VAL-SUPER-003, EXT4-VAL-SUPER-003)

- First open uses `EXT2_FLAG_SKIP_MMP`; with feature `mmp`, `e2fsck_check_mmp` (`unix.c:1223-1311,1753-1764`) reads the MMP block and checks `mmp_seq`: `EXT4_MMP_SEQ_CLEAN` ok; `EXT4_MMP_SEQ_FSCK` -> `EXT2_ET_MMP_FSCK_ON` (message, fatal); above `EXT4_MMP_SEQ_MAX` -> `UNKNOWN_SEQ` (fatal); wrong magic -> `PR_0_MMP_INVALID_MAGIC` (`PROMPT_FIX`, `PREEN_OK|NO_OK`) -> `ext2fs_mmp_clear` (rewrites the block with `mmp_magic`, `mmp_seq = CLEAN`, `mmp_time 0`, `nodename = gethostname`, `bdevname = device name`, `check_interval = max(s_mmp_update_interval, 5)`); bad checksum -> `PR_0_MMP_CSUM_INVALID` likewise; `s_mmp_block <= s_first_data_block` or `>= blocks_count` -> `PR_0_MMP_INVALID_BLK` (`PROMPT_CLEAR`, `PREEN_OK`) -> `s_mmp_block = 0`, `mark_super_dirty`, returns 0 (`lib/mmp.c:44-124`). traced.
- Then the fs is closed (flushing the repaired superblock) and reopened without `SKIP_MMP`: `ext2fs_open2` runs `ext2fs_mmp_start` for `RW|EXCLUSIVE` opens (`lib/openfs.c:516-525`). `ext2fs_mmp_start` (`mmp.c:296-391`): reads the block; if clean: writes a fresh random `mmp_seq` (`<= EXT4_MMP_SEQ_MAX`) + nodename + bdevname + `mmp_time`, sleeps `min(2*interval+1, interval+60)` seconds (interval = `max(s_mmp_update_interval, 5)`; or the MMP block's `mmp_check_interval` if larger), reads again, requires the seq unchanged, then writes `mmp_seq = EXT4_MMP_SEQ_FSCK` (0xE24D4D50). A run that dies while the fs is open leaves that value. `ext2fs_mmp_stop` (from `ext2fs_close2`) writes `CLEAN` back only if the block is unchanged (`399-439`); `ext2fs_mmp_update2` refreshes `mmp_time` at most every 60 s (`446-485`). All MMP writes use the checksum of `ext2fs_mmp_csum_set` (metadata_csum) and set `mmp_time = now()` (`126-163`). traced; the delay is real wall time: unobserved for the time stamps.
- After `PR_0_MMP_INVALID_BLK` the reopen runs `ext2fs_mmp_start` on `s_mmp_block == 0`, which fails with `EXT2_ET_MMP_BAD_BLOCK` (`mmp.c:50-52`): the open fails (`openfs.c:519-523`) and e2fsck exits with "while trying to open" (`unix.c:1596-1599`). The superblock with `s_mmp_block 0`, feature `mmp` kept, `s_mmp_update_interval` unchanged is on disk (flushed by the close before the reopen). A second run repeats the same. traced for the path; the exit code and message text: unobserved. The EXT4-VAL-SUPER-003 record states the on-disk effect; it does not say the run ends in an open error.
- The MMP block position is `s_mmp_block`, allocated by `ext2fs_mmp_init` (`ext2fs_alloc_block2(fs, 0, ...)`, first free block) at mke2fs; e2fsck never moves it. traced.

## R14. `-c`, `-l <file>`, `-L <file>` (EXT4-SPECIAL-002, EXT4-SPECIAL-002/-7101)

- Option parse: `-l file` appends, `-L file` replaces (`replace_bad_blocks`), `-c` runs `badblocks`, `-c -c` adds `-n` (non-destructive write test, `E2F_OPT_WRITECHECK`); `-k` keeps the old list for `-c` (`unix.c:926-930,964-971,995-997,1890-1893`). `-n` with any of them, `-c` with `-l/-L`: fatal (`1014-1023,1114-1118`). They bypass `check_if_skip` (`368`). traced.
- `read_bad_blocks_file` (`badblocks.c:27-119`), after `check_super_block` and before pass 1: reads bitmaps; clears impossible block numbers in inode 1 (`check_bb_inode_blocks`); unless replacing, reads the current list; reads the numbers from the file (`ext2fs_read_bb_FILE`: out-of-range numbers print "Bad block N out of range; ignored.") or from `badblocks -b <blocksize> -X [-s] [-n] <device> <blocks_count - 1>` through `popen` (an external program: not available to this trace; unobserved); calls `ext2fs_update_bb_inode`.
- `ext2fs_update_bb_inode` (`lib/bb_inode.c:57-146`): (1) walks inode 1 with `BLOCK_FLAG_DEPTH_TRAVERSE`, frees every mapped block (`ext2fs_block_alloc_stats2(-1)`), remembers the old indirect blocks; (2) walks again with `BLOCK_FLAG_APPEND`, assigning the sorted list: a data block is the next list entry; an indirect block is the first remembered indirect block that is free, else `ext2fs_new_block(fs, 0, 0, &blk)` = the first free block in the in-memory bitmap; each indirect block is first written as a zero block (`io_channel_write_blk64`, direct to disk, before pass 1); every block gets `ext2fs_block_alloc_stats2(+1)` in memory (the bitmaps reach the disk at the end of the run); (3) inode 1: `i_atime = i_mtime = now`, `i_ctime = now` if it was 0, **`i_blocks = bad_block_count * blocksize/512` (data blocks only; the indirect blocks are not counted)**, `i_size = bad_block_count * blocksize`, `ext2fs_write_inode`. `i_mode`, `i_links_count` stay as mke2fs left them (0), `i_flags` 0: block-mapped. The block pointers: 12 direct, then single, double, triple indirect in the usual order. traced.
- Interrupt windows (EXT4-SPECIAL-002/-7101): inode 1 and the new indirect blocks reach the disk before pass 1; the bitmaps, pass 1/2 repairs and the clearing of directory entries do not. A list naming the block that `ext2fs_new_block` would pick for an indirect block, or an inode-table block that holds in-use inodes, therefore exists on disk until the run ends. A deterministic interrupt needs a harness: unobserved.
- Blocks named in the list are not moved or copied by e2fsck here; files using them are handled by pass 1's `process_bad_block` (not followed). unobserved.

## R15. `-E discard`, group flags, bitmaps (EXT4-ALLOC-009, EXT4-ALLOC-009)

- `-E discard` sets `E2F_OPT_DISCARD`; `nodiscard` clears it; `-n` clears it (`unix.c:726-731,1093-1096`). traced.
- **Correction to the record text** ("an image file on a host without discard does not do it; not buildable on an image file"): for a regular file `unix_open` sets `CHANNEL_FLAGS_DISCARD_ZEROES` (it assumes punch-hole will zero; only a real block device must answer `BLKDISCARDZEROES`) (`lib/unix_io.c:949-969`), and `unix_discard` on a regular file uses `fallocate(PUNCH_HOLE|KEEP_SIZE)` (`1559-1572`). So with `-E discard` on an image file the pass 5 branch can run. traced; whether the host file system supports punch-hole (`EOPNOTSUPP` sets `NODISCARD` and `E2F_OPT_DISCARD` is cleared by the first failed `e2fsck_discard_blocks`) is host state: unobserved.
- Pass 5 inode loop (`pass5.c:616-762`): free inodes in a group are discarded in whole inode-table blocks (`e2fsck_discard_inodes`, `217-265`, skipped unless `E2F_OPT_DISCARD` and discard-zeroes). At the end of each group, **if `E2F_OPT_DISCARD` is still set**, discard-zeroes is true and the group lacks `INODE_ZEROED`: `ext2fs_bg_flags_set(group, EXT2_BG_INODE_ZEROED)` and `ext2fs_group_desc_csum_set` (`735-742`). The flag is set whether or not any block was actually discarded. Any bitmap difference found by this pass (`704`), any change to the filesystem made earlier (`pass5.c:203-204`, `ext2fs_test_changed`), or a failed discard clears the option first, and no flag is set. The flag is set on every group of a clean run, not only on groups that had no flag. The `INODE_ZEROED` bit is written even when feature `uninit_bg`/`metadata_csum` is off (no feature test around `bg_flags_set`; `ext2fs_set_gdt_csum` and `group_desc_csum_set` return early without the feature, so nothing clears it): the form "ZEROED without a group checksum" is reachable. traced for the code; the bit's survival without `uninit_bg` is unobserved (nothing else in the read path was followed).
- `ext2fs_set_gdt_csum` (`lib/csum.c:823-870`), called by every writable run at the end (`unix.c:2093`) and after fast-commit replay: only with `uninit_bg`/`metadata_csum`; per group: `BLOCK_UNINIT` is SET when `bg_free_blocks_count == s_blocks_per_group` and the group is not the last one (never cleared here); if `bg_free_inodes_count == s_inodes_per_group`: set `INODE_UNINIT`, `bg_itable_unused = s_inodes_per_group`; else clear `INODE_UNINIT` and set `bg_itable_unused = s_inodes_per_group - (index of the last inode in use in the group, 1-based)`; then the descriptor checksum. So `bg_itable_unused` is 0 exactly when the last inode of the group is in use. The mark of EXT4-ALLOC-009 ("`bg_itable_unused` zero") needs the group's last inode used after the run. traced.
- Bitmaps are written at the end by `e2fsck_write_bitmaps` (`unix.c:2108`): `lib/rw_bitmaps.c:79-150`: groups flagged `BLOCK_UNINIT` / `INODE_UNINIT` (with the checksum feature) are not written; the others get the bitmap block, the padding after the last valid bit set to 1, and `bg_*_bitmap_csum` (metadata_csum); descriptor checksum after. traced.

## R16. Final superblock state and backups (EXT4-SB-025/-040/-041/-046/-081/-085/-086/-089/-092, a removed case)

All at `unix.c:2074-2117` on a writable run whose `ext2fs_test_valid(fs)` holds (else `VALID_FS` is cleared instead):

| field | e2fsck writes | pointer |
|---|---|---|
| `s_state` | `EXT2_VALID_FS` (error bit and `FC_REPLAY` bit cleared); `exit_value |= NONDESTRUCT` if it was not valid | `2081-2084` |
| `s_lastcheck`, `s_lastcheck_hi` | `ctx->now` (skipped when `E2F_FLAG_TIME_INSANE`), 40-bit split: low 32 in `s_lastcheck`, `(t >> 32) & 3` in `s_lastcheck_hi`; `ctx->now` is `E2FSCK_TIME` when set (the record's route names `E2FSPROGS_FAKE_TIME`: that variable does not set e2fsck's clock, only library calls with `fs->now` unset; here `fs->now = ctx->now`) | `2089-2090`; `lib/ext2fs.h:635-656`; `e2fsck.c:38-45`; `unix.c:1709` |
| `s_mnt_count` | 0 | `2091` |
| error info | `memset` of bytes `EXT4_S_ERR_START` .. `EXT4_S_ERR_END` (0x194-0x1FF) to 0 (counts, times, ino, block, func, line, `s_first_error_*`, `s_last_error_*`); the `_hi` bytes (0x274-0x279) and `s_first/last_error_errcode` (0x27A-0x27B) are outside the range and keep their values | `2092`; `lib/ext2_fs.h` `EXT4_S_ERR_START/END` |
| `s_wtime`, `s_wtime_hi` | `ext2fsP_get_time(fs)` = `ctx->now` at every `ext2fs_flush2` | `closefs.c:304` |
| `s_mtime` | not written, except the "future time" repairs (`s_mtime`/`s_wtime` above `now`, set to `now` when within 24 h fudge or confirmed) | `super.c:1336-1359` |
| `s_kbytes_written` | only if already non-zero (mke2fs sets 1 when `flex_bg`, `huge_file`, `gdt_csum`, `dir_nlink`, `metadata_csum` or `extra_isize` is set, `mke2fs.c:3360-3366`): at close, `+= (bytes_written >> 10) + (desc_blocks + 1) / (blocksize / 1024)` (integer division) | `closefs.c:496-507` |
| group descriptors, `s_free_*` | `ext2fs_set_gdt_csum`, summary counts corrected in passes 5 and `check_if_skip` | R15, Corrections 1 |
| `s_flags` hash signedness | set to `SIGNED_HASH` (when `(char)255 == -1`, i.e. x86, Windows/MSVC builds: unobserved) or `UNSIGNED_HASH` only when `dir_index` is set and neither bit is set | `super.c:850-872` |
| `MASTER_SB_ONLY` | only the primary superblock and, for group 0, the descriptor blocks are written; the other groups' superblock and descriptor copies are written only when the flag is cleared: by any of `PR_0_BACKUP_JNL`, journal fix (R11), `PR_0_FS_REV_LEVEL`, test-fs flag, hurd filetype, or at the end when `check_backup_super_block` returns non-zero | `unix.c:1672,2085-2086`; `closefs.c:390-404`; `super.c:1259,1273,1291,1411-1477` |
| backup test | the first group above 0 that has a backup (`ext2fs_bg_has_super`) is compared with the primary: a difference in `s_feature_compat`, `s_feature_incompat` (ignoring `extents`, `needs_recovery`), `s_feature_ro_compat` (ignoring `large_file`, `dir_nlink`, `orphan_present`), `s_blocks_count(_hi)`, `s_inodes_count` or `s_uuid` makes e2fsck rewrite ALL backups; only that one group is read (`break` after the first) | `super.c:1405-1477` |
| backup content when written | each backup: `s_block_group_nr = group` (clamped to 65535), `s_state` without `VALID_FS`, `needs_recovery` cleared, `s_wtime`, checksum recomputed; the primary keeps `s_state` and the features as saved (`fs_state`, `feature_incompat` restored after the loop) | `closefs.c:253-271,301-305,322-329,427-429` |

All traced. Observation traps: a run that writes only the primary leaves older backups (EXT4-BG-001's "backups keep an older feature set" holds after e2fsck unless the listed fields differ).

## R17. EA block rewrites (EXT4-VAL-CSUM-012)

e2fsck rewrites an extended attribute block only for a refcount repair (`PR_1_EXTATTR_REFCOUNT`, `PROMPT_FIX`, flags 0; `pass1.c:2476-2486`) or when only the checksum fails (`PR_1_EA_BLOCK_ONLY_CSUM_INVALID`, `PROMPT_FIX`, flags 0; `2717-2723`), both through `ext2fs_write_ext_attr3` (which recomputes the checksum with the block number, `lib/csum.c ext2fs_ext_attr_block_csum`). It never creates an EA block or a value: the record's route ("set an extended attribute too large for the inode body") is a driver or `debugfs ea_set` build, e2fsck only repairs a given block. traced for pass 1; other paths that write EA blocks (pass 2 deallocate's refcount decrement `ext2fs_adjust_ea_refcount3`, `pass2.c:1901-1918`) also rewrite the header and checksum. traced.

## R18. Base layouts (bases whose last writer is e2fsck)

Common volume layout, left by `mke2fs` (traced in the mke2fs unit) and then touched by e2fsck. Formulas first, then two worked sizes. Pointers: `lib/initialize.c:88-596`, `lib/alloc_tables.c:38-255`, `lib/alloc_sb.c:44-105`, `misc/mke2fs.conf.in`, `misc/mke2fs.c:1489-1499,2801-2878`.

Defaults taken from `mke2fs.conf.in` at v1.47.4: base features `sparse_super, large_file, filetype, resize_inode, dir_index, ext_attr`; `ext4` adds `has_journal, extent, huge_file, flex_bg, metadata_csum, metadata_csum_seed, 64bit, dir_nlink, extra_isize, orphan_file`; `default_mntopts acl,user_xattr`; `inode_size 256`; `blocksize 4096`, `inode_ratio 16384`; size types: below 3 MiB `floppy` (1024, ratio 8192), below 512 MiB `small` (**1024, ratio 4096**), then `default`. Without `-b` an ext4 image under 512 MiB therefore has 1 KiB blocks. `flex_bg_size 16` (`mke2fs.c:2803-2813`), `hash_alg half_md4`, `enable_periodic_fsck 0` (`s_max_mnt_count -1`, `s_checkinterval 0`, `mke2fs.c:3402-3442`). documented/traced.

| item | formula (bs = block size, `first` = `s_first_data_block` = 1 when bs = 1024 else 0) | pointer |
|---|---|---|
| blocks per group | `8 * bs` | `initialize.c:266` |
| groups | `ceil((blocks - first) / bpg)` | `294-296` |
| inodes | `blocks * bs / inode_ratio`, then `ipg = ceil(inodes / groups)` rounded up so the table fills whole blocks and to a multiple of 8; `s_inodes_count = ipg * groups` | `mke2fs.c:2877-2878`; `initialize.c:323-385` |
| inode table blocks per group | `ipg * 256 / bs` | `349-367` |
| descriptor size, blocks | 64 bytes (`64bit`), `desc_blocks = ceil(groups / (bs / 64))` | `302-307` |
| reserved GDT blocks (`resize_inode`) | `min(ceil(ceil((min(blocks*1024, 2^32-1) - first) / bpg) / (bs/64)) - desc_blocks, bs/4)`; `meta_bg` replaces the resize inode if `rsv + desc_blocks > bpg * 3 / 4` | `58-86,392-407` |
| group 0 | superblock at byte 1024 (block `first`... block 1 for 1 KiB, inside block 0 for larger), descriptors at block `first + 1`, reserved GDT after, then (flex_bg) the 3 bitmap/table runs of the flex group | `alloc_sb.c:44-80` |
| backups | `sparse_super`: groups 0, 1 and powers of 3, 5, 7: each has superblock copy at the group's first block (`s_block_group_nr` = group), descriptor copy, reserved GDT copy | `closefs.c:253-271,382-413` |
| flex_bg run (flex group of F = 16 groups, `R` = groups in it) | group 0 of the flex group: block bitmaps start at the first free run of `min(R, bpg/4)` blocks after the group-0 metadata (block `first + 1 + desc_blocks + rsv_gdt`), group g follows at `bb(g-1) + 1`; inode bitmaps start at `bb(0) + table_offset`, group g at `ib(g-1) + 1`; inode tables start at `ib(0) + table_offset`, group g at `itable(g-1) + inode_blocks_per_group`. `table_offset = F` except for the last flex group, where it is `(last_grp & (F-1))`, plus 1, or `F` when that is 0 | `alloc_tables.c:123-139,166-217` |
| root, lost+found, resize inode data, journal, orphan file, quota | allocated after the tables, first-fit from the goal: root block and `lost+found` (`misc/mke2fs.c:550-586`) next to the first free blocks, journal at the first free block of the group with most free blocks in the middle (`mkjournal.c:248-272`), orphan file `ext2fs_default_orphan_file_blocks` blocks (32 below 128 Ki blocks, `orphan.c:224-234`); exact block numbers depend on allocation order: unobserved without running | |
| journal blocks | `ext2fs_default_journal_size(blocks)`: 1024 below 32768 blocks, 4096 below 262144, 8192 below 524288, 16384 below 4194304; bytes = blocks * bs | `mkjournal.c:359-378` |
| `lost+found` blocks | 12 at 1 KiB, 8 at 2 KiB, 4 at 4 KiB, 2 at 64 KiB | `mke2fs.c:573-585` |
| inode record | 256 bytes: `i_extra_isize 32`, `i_checksum_hi` at 0x82, extra times 0x84-0x8F, `i_crtime` 0x90, `i_crtime_extra` 0x94, `i_version_hi` 0x98, `i_projid` 0x9C; inode N is at `itable + (N-1) * 256` | `initialize.c:215-219`; `inode.c:1038-1074` |

Worked, two sizes (derived with the formulas; block numbers of the data-area objects are `unobserved`):

| | 16 MiB image, no `-b` (a size chosen here to show a 2-group case; the smallest size mke2fs accepts is not traced in this unit) | 64 MiB image, `-b 4096` (chosen) |
|---|---|---|
| blocks, bs, `first` | 16384, 1024, 1 | 16384, 4096, 0 |
| bpg, groups | 8192, 2 | 32768, 1 |
| inodes, ipg, itable blocks | 4096 (ratio 4096), 2048, 512 | 16384 (ratio 4096 from the `small` type), 16384, 1024 |
| desc blocks, rsv GDT | 1 (16 per block), `ceil(2048/16) - 1 = 127` | 1, `ceil(512/64) - 1 = 7` |
| superblock, descriptors, reserved GDT (group 0) | block 1 (byte 1024), block 2, blocks 3-129 | byte 1024 of block 0, block 1, blocks 2-8 |
| block bitmaps (g0, g1) | 130, 131 | 9 |
| inode bitmaps (g0, g1) | 132, 133 | 25 (= 9 + 16) |
| inode tables | g0 134-645, g1 646-1157 | 41-1064 (= 25 + 16, then 1024 blocks) |
| backups | group 1: superblock block 8193, descriptors 8194, reserved GDT 8195-8321 | none (1 group) |
| journal | 1024 blocks (1 MiB), goal = first block of group 1 (more free blocks than group 0) | 1024 blocks (4 MiB), goal group 0 |
| `lost+found`, orphan file | 12 blocks, 32 blocks | 4 blocks, 32 blocks |

(The 16 MiB column: `alloc_tables.c` with `flexbg_size 16`, `last_grp = 1 = groups - 1`, `table_offset = 2`. The 64 MiB column: one group, `table_offset = 16` because `last_grp & 15 == 0`.) traced for the arithmetic; the file sizes follow from the image size.

**Group R2/R4/R5: directory bases built by `-D`** (EXT4-VAL-HTREE-004/-003/-004/-010, EXT4-VAL-CSUM-010 route 1, EXT4-VAL-CASEFOLD-004). Share writer `e2fsck`, option `-D` (EXT4-VAL-CASEFOLD-006 adds `casefold` + `encrypt`); layout = the common volume above plus the rebuilt directory:

| structure | offset | size | content |
|---|---|---|---|
| directory inode | `itable + (ino - 1) * 256` | 256 | `i_flags` with `EXT2_INDEX_FL` (0x1000) set, `EXTENTS_FL` kept as it was; `i_size = (1 + L + interior) * bs`; `i_blocks` adjusted by punch/expand; times unchanged; checksum recomputed |
| root block (logical 0) | block of lblk 0 | bs | `.` entry (12), `..` entry (bs - 12), `dx_root_info` at 24, `countlimit` at 32, `dx_entry`s from 32 (first entry's hash field is `limit`/`count`), `dx_tail` at `32 + limit * 8` with `metadata_csum` (`dt_reserved 0`, `dt_checksum`) |
| interior nodes | lblk `L+1..` | bs | `{inode 0, rec_len bs}` at 0, countlimit at 8, entries from 8, `dx_tail` at `8 + limit * 8` with csum |
| leaves | lblk `1..L` | bs | entries sorted by `(hash, minor, name)` across leaves; the last entry of a leaf stretched to the block end (minus the 12-byte tail `{0, 12, 0, 0xDE, crc}` at `bs - 12` with csum); no entry past the tail |
| superblock / group descriptors | R16 / R15 | | `s_state`, `s_lastcheck`, `s_wtime`, `s_mnt_count`, group flags/unused/checksums rewritten; backups unchanged |
| file length | `blocks * bs` | | image length is unchanged by e2fsck |
For EXT4-VAL-CASEFOLD-006 (encrypted + casefolded directory, `hash_in_entry`): root `hash_version 6`; every non-dot entry has `rec_len = ((name_len + 8 + 3) & ~3) + 8` with `{hash, minor_hash}` (little-endian u32 each) at `name + ((name_len + 3) & ~3)`; hashes are copied from the existing entries, never computed (e2fsck has no key); leaf entries are placed with `min_rec_len 20` as the slack floor. A linear (compress) rewrite of such a directory writes `.` and `..` through the same loop with hashes as well (`rehash.c:590-632` has no exception for the two dot entries when they are array members): unobserved whether pass 2 accepts that form. traced.

**Group R7 base** (EXT4-VAL-CSUM-010 route 4, last writer `ext2fs_link`/`dx_link`): same structures, leaves about half full, interior growth by `dx_grow_tree`; no slack rule. traced (R7).

**Group quota bases** (EXT4-QUOTA-001/-008/-016/-020/-022/-027, writer e2fsck, options none or `-f -y`): volume as above with `quota` (+ `extent` for -008); quota inodes 3 (user), 4 (group), project = the number in `s_prj_quota_inum`; inode record per existing trace 3.5 (`i_mode 0100600`, `i_links_count 1`, `IMMUTABLE_FL`, `EXTENTS_FL` iff `extent`, `i_size 6144` for one id); file content per 3.5; `EXT4-QUOTA-001` additionally moves the inode per 3.2. Block numbers of the quota data: unobserved.

**Group bad-blocks base** (EXT4-SPECIAL-002, `-l <file>`): inode 1 at `itable(0)` byte offset 0 (inode index 0 of group 0), 256 bytes: `i_mode 0`, `i_links_count 0`, `i_flags 0`, `i_size = n * bs`, `i_blocks = n * bs / 512` (data blocks only), `i_block[0..11]` the first 12 numbers (sorted ascending), `i_block[12]` single indirect (first free block unless an old indirect block is reused), `i_block[13]`, `[14]` when more than 12 + bs/4 (+ (bs/4)^2) entries; indirect blocks are arrays of `u32` block numbers with the unused tail 0; times set to `ctx->now` (`i_ctime` only if it was 0). Group bitmap bits for the listed blocks and indirect blocks set; `bg_free_blocks_count` and `s_free_blocks_count` lowered by their number (`ext2fs_block_alloc_stats2`). traced; physical numbers of the indirect blocks unobserved (first free block).

**Group INODE-002 base** (record built by `e2fsck_get_lost_and_found`): the `/lost+found` inode (R8) is the only inode e2fsck creates; it sits at the first free inode number >= 11; 256-byte record with `i_extra_isize 32`. The base record's other 'inode kinds' are made by other writers. traced.

## R19. Traps (guards or defaults a build written from what an option is for would miss)

1. **A full check can happen without `-f`, a "skipped" run still writes** (Corrections 1, 2). To keep a volume byte-identical, use `-n` (and then nothing is repaired).
2. **Any e2fsck run on a `dir_index` volume turns linear directories of 3 or more blocks into htrees** (R2, `pass1.c:3717-3721`), and `-D` rewrites every directory (compacting `.`/`..`, sorting by inode number, dropping deleted entries and tail blocks). Builds that need a linear multi-block directory must not pass through a full e2fsck run on a `dir_index` volume.
3. **`-D` rewrites a directory of 2+ blocks as an index only if its live entries total `>= blocksize - 24`**; a smaller one becomes one packed linear block (EXT4-VAL-HTREE-006's claim holds only for that threshold, R2).
4. **Leaf fill is a percentage, default 20 % slack**, set by `e2fsck.conf` (`indexed_dir_slack_percentage`), not by an option; per-leaf counts follow the table in R4: 3 names of 255 bytes at 1 KiB, 69 four-byte names at 1 KiB without csum (the "68 per leaf" in the EXT4-VAL-HTREE-005 route holds only with `metadata_csum`).
5. **The three-level tree needs no `large_dir`**; a root of `limit` entries is the largest single-level tree (R5).
6. **`s_def_hash_version` goes into the root unchanged**; the unsigned variant is chosen at hash time from `s_flags`, not stored. `0xFFFFFFFE` is not remapped; entries' hash low bit is cleared and the `| 1` mark goes only into the interior entry.
7. **Encrypted + casefolded directories** are rebuilt with the hashes found in the entries; a directory made without them (e.g. by `debugfs write`) gets garbage hashes from the 8 bytes after the name; the root gets `hash_version 6`.
8. **A recreated `lost+found` is a one-block, block-mapped (`i_flags 0`), mode 0700 directory** even on an extent volume, and carries no extra-time bits (R8).
9. **`e2fsck_clear_inode` keeps size, blocks, mapping and `i_file_acl`** and writes `i_dtime` of at least `s_inodes_count` (R10).
10. **`s_jnl_backup_type` survives `has_journal` removal by e2fsck** and a recreated journal rewrites it (R11); a volume with the journal removed by tune2fs is not examined by e2fsck at all.
11. **MMP repair of the block number ends in an open error**, with the repaired superblock on disk (R13).
12. **`-E discard` can be run on an image file**; the `INODE_ZEROED` bit is set on every group of a clean run (R15).
13. **Only the primary superblock and primary descriptors are written** unless a repair or a backup mismatch clears `MASTER_SB_ONLY` (R16).
14. **`ext2fs_set_gdt_csum` changes `bg_itable_unused` and `INODE_UNINIT` of every group on every writable run** (R15): a build that stores a hand-edited `bg_itable_unused` is overwritten on the next e2fsck run, with or without `-f` when the run writes.
15. **The e2fsck clock is `E2FSCK_TIME`**, not `E2FSPROGS_FAKE_TIME` (R16); a bad-blocks update or a new inode written during the run uses it too.
16. **`-c` needs the external `badblocks` program**; `-l`/`-L` need only a file (R14).
