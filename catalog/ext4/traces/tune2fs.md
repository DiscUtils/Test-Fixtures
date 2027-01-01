# Trace: tune2fs (e2fsprogs v1.47.4)

Sources: `e2fsprogs` v1.47.4 only (no older e2fsprogs tree is on this machine). Pointers are `e2fsprogs:path:line symbol`.
Marks: `traced` = followed in code; `assumed` = not followed (reason given); `unobserved` = runtime state, Phase 2 must observe.
Inputs: 25 build lines of EXT4-QUOTA-* records (writer `tune2fs`). The inputs file has **no `recipe` line and no `base_layout` line**
(checked all 25 lines); the "Base layouts" section therefore gives the layouts tune2fs leaves for the bases the build lines imply (section 10).

Option groups (one section each): 1 main flow and common guards; 2 `-O quota`; 3 `-O ^quota`; 4 `-O project` / `-O ^project` and
`-O quota,project`; 5 `-Q`; 6 quota file writer (inode, tree, blocks); 7 usage computation (`quota_compute_usage`);
8 `-I`; 9 other features the inputs use (`orphan_file`, `ea_inode`, `extent`); 10 base layouts; 11 records the code cannot serve; 12 traps.

## 1. Main flow and common guards (every option below passes through this)

Order of work in `main`, each step only if its flag was given (all traced):

| # | Step | Pointer |
|---|---|---|
| 1 | parse argv; `-O`, `-Q`, `-I`, `-E`, `-z` each set `open_flag = EXT2_FLAG_RW`; `-O` and `-o` once only | e2fsprogs:misc/tune2fs.c:1986 optstring; :2140-2155 case 'O','Q'; :2202-2220 case 'I' |
| 2 | exactly one device argument, else usage | e2fsprogs:misc/tune2fs.c:2227-2230 |
| 3 | `ext2fs_open2` with RW, 64BITS; external journal device refused | e2fsprogs:misc/tune2fs.c:3245-3276 |
| 4 | `-I` pre-checks (section 8) | e2fsprogs:misc/tune2fs.c:3279-3312 |
| 5 | `ext2fs_check_mount_point` fills `mount_flags` | e2fsprogs:misc/tune2fs.c:3338-3346 |
| 6 | journal with `needs_recovery`, RW, not mounted/busy: **replays it first** (`ext2fs_run_ext3_journal`); on failure exit 1. With `NO_RECOVERY` defined only a warning | e2fsprogs:misc/tune2fs.c:3348-3376 |
| 7 | `fs->flags |= EXT2_FLAG_SUPER_ONLY` (only the primary superblock is written unless a step clears it) | e2fsprogs:misc/tune2fs.c:3379 |
| 8 | `-o`, then `-O` (`update_feature_set`), then `-E`, journal add, orphan-file create, then **`-Q`/quota (`handle_quota_options`)**, then `-U`, then `-I`, then checksum rewrite | e2fsprogs:misc/tune2fs.c:3494-3554, :3556, :3697-3741 |
| 9 | close: `ext2fs_close_free` writes bitmaps, group descriptors (if SUPER_ONLY cleared), backup superblocks (MASTER_SB_ONLY was cleared at :3329), then the primary superblock | e2fsprogs:misc/tune2fs.c:3329, :3783; e2fsprogs:lib/ext2fs/closefs.c:483-512 ext2fs_close2 |

Close-time writes (all `traced`):
- `s_wtime` = now. e2fsprogs:lib/ext2fs/closefs.c:304.
- `fs->write_bitmaps` runs before group descriptors are written (bitmap checksums live in the descriptors). :316-320.
- Backup superblocks (`i` > 0, with a superblock) are written with `EXT2_VALID_FS` cleared and `needs_recovery` cleared, `s_block_group_nr` per group
  (`write_backup_super`); the primary gets `s_state` restored. :327-328, :390-395, :427-435.
- With SUPER_ONLY cleared, `old_desc_blocks` descriptor blocks are written at every group that has a copy (all groups when MASTER_SB_ONLY is clear). :396-412.
- `s_kbytes_written` is increased only if it was already nonzero. e2fsprogs:lib/ext2fs/closefs.c:496-507.

Common guards (apply to every section):

| Guard | Condition | Effect | Pointer |
|---|---|---|---|
| mounted/busy | `-Q` given, or quota changed through `-O`, and `mount_flags & (EXT2_MF_BUSY \| EXT2_MF_MOUNTED)` | message, exit 1, nothing written by the quota step | e2fsprogs:misc/tune2fs.c:3544-3550 |
| no fsck needed for quota | quota steps call neither `check_fsck_needed` nor clear `EXT2_VALID_FS` | `s_state`, `s_lastcheck`, `s_mtime` untouched | e2fsprogs:misc/tune2fs.c:1779-1896 (no call); the callers of `check_fsck_needed` are :1370,:1409,:1451,:1660,:3303,:3574 |
| dirty journal | `needs_recovery` set | replayed before any edit (step 6) | e2fsprogs:misc/tune2fs.c:3361-3375 |
| feature not in `ok_features` | any `-O name` outside the list | `Setting filesystem feature '%s' not supported.`, exit 1 | e2fsprogs:misc/tune2fs.c:1177-1195 |
| feature not in `clear_ok_features` | any `-O ^name` outside the list | `Clearing filesystem feature ... not supported.`, exit 1 | e2fsprogs:misc/tune2fs.c:1184-1189 |
| rc != 0 | any earlier step failed | `exit(1)` at `closefs`, **no close, nothing flushed** except what was already written to the device | e2fsprogs:misc/tune2fs.c:3773-3778 |

Feature lists (`traced`):
- `ok_features` (set allowed) includes: compat `has_journal`, `dir_index`, `fast_commit`, `stable_inodes`, `orphan_file`; incompat `filetype`,
  `extent`, `flex_bg`, `ea_inode`, `mmp`, `64bit`, `encrypt`, `metadata_csum_seed`, `largedir`, `casefold`; ro_compat `large_file`, `huge_file`,
  `dir_nlink`, `extra_isize`, `uninit_bg`(gdt_csum), `sparse_super`, **`quota`**, `metadata_csum`, `read-only`, **`project`**, `verity`. e2fsprogs:misc/tune2fs.c:182-212.
- `clear_ok_features` (clear allowed) includes: `has_journal`, `resize_inode`, `dir_index`, `fast_commit`, `orphan_file`; `filetype`, `flex_bg`, `mmp`, `64bit`,
  `metadata_csum_seed`, `casefold`; `large_file`, `huge_file`, `dir_nlink`, `extra_isize`, `uninit_bg`, **`quota`**, **`project`**, `metadata_csum`, `read-only`.
  **Not clearable:** `extent`, `ea_inode`, `encrypt`, `largedir`, `sparse_super`, `verity`, `stable_inodes`. e2fsprogs:misc/tune2fs.c:214-238.
- `FEATURE_ON(type,mask)` = bit absent in the saved old word and present after `e2p_edit_feature2`; `FEATURE_OFF` the reverse. Setting a bit that is already
  set, or clearing one already clear, is **not** a change: no branch below runs. e2fsprogs:misc/tune2fs.c:1166-1171.

## 2. `-O quota` (EXT4-QUOTA-001, 007, 008, 009, 016, 018, 019, 020, 022, 024, 025, 027, 031, 034, 660, 688, 7062)

**Path.** `parse_tune2fs_options` (`-O` stored in `features_cmd`) -> `update_feature_set` -> `e2p_edit_feature2` sets the quota bit in `sb` ->
`FEATURE_ON(quota)` branch (sets defaults, **clears the bit again in memory**) -> `handle_quota_options` -> `quota_init_context` ->
`quota_compute_usage` -> per type: `quota_file_exists`/`quota_read_all_dquots` -> `quota_write_inode` -> `quota_file_create` -> `quota_inode_init_new`
-> `v2_new_io` -> `write_dquots` -> `quota_set_sb_inum`; then the quota bit is set again.
Pointers: e2fsprogs:misc/tune2fs.c:1548-1565 (FEATURE_ON quota); :1779-1896 handle_quota_options; e2fsprogs:lib/support/mkquota.c:294 quota_init_context, :472
quota_compute_usage, :165 quota_write_inode; e2fsprogs:lib/support/quotaio.c:312 quota_file_create, :271 quota_inode_init_new; e2fsprogs:lib/support/quotaio_v2.c:298 v2_new_io.

**Guards.**

| # | Condition | Effect | Pointer |
|---|---|---|---|
| G1 | quota bit already set on the volume | `FEATURE_ON` false: **no-op, exit 0** (does not add a missing project/usr/grp file) | e2fsprogs:misc/tune2fs.c:1548 |
| G2 | `-Q` also given (so `Q_flag` already 1) | the "enable usr and grp by default" loop is **skipped**; only the types named in `-Q` are enabled | e2fsprogs:misc/tune2fs.c:1554-1563 vs :2150 |
| G3 | `-Q` not given | `quota_enable[USR]=quota_enable[GRP]=QOPT_ENABLE`, **`quota_enable[PRJ]=QOPT_DISABLE`** | e2fsprogs:misc/tune2fs.c:1556-1562 |
| G4 | the quota bit is cleared in memory at :1564 and set again only at :1857-1860, after the first file is written | a failure before that leaves the bit **off** on disk | e2fsprogs:misc/tune2fs.c:1564, :1857 |
| G5 | `quota_enable[PRJ]==ENABLE` and `s_inode_size == 128` | `Cannot enable project quota; inode size too small.`, return 1, **nothing created** (also checked in the feature branch :1569) | e2fsprogs:misc/tune2fs.c:1795-1800 |
| G6 | for each type: enable requested but `s_*_quota_inum != 0` | that type is skipped (no rewrite of an existing file) | e2fsprogs:misc/tune2fs.c:1803-1805, :1834-1835 |
| G7 | all requested types already match (enable with inum set, disable with inum 0) | `return 0` before `quota_init_context` | e2fsprogs:misc/tune2fs.c:1802-1817 |
| G8 | type is usr/grp: file goes to inode **3 / 4 whatever the superblock holds** (`EXT4_USR_QUOTA_INO`, `EXT4_GRP_QUOTA_INO`); type prj with `s_prj_quota_inum==0`: new inode from `ext2fs_new_inode` | see section 6 | e2fsprogs:lib/support/quotaio.c:52-66, :323-333; e2fsprogs:lib/ext2fs/ext2_fs.h:68-69 |
| G9 | existing regular file `aquota.user` / `aquota.group` / `aquota.project` in the root directory (name from `quota_get_qf_name(type, QFMT_VFS_V1)`) | its **limits** are read (`QREAD_LIMITS`) and merged into the new file; usage is recomputed; the file itself is not removed or touched | e2fsprogs:misc/tune2fs.c:1836-1848; e2fsprogs:lib/support/mkquota.c:72-89, :581-619; e2fsprogs:lib/support/quotaio.c:71-79 |
| G10 | `quota_file_open` of that file: wrong endianness, version not 0 or 1, bad size, `dqi_free_blk`/`dqi_free_entry >= dqi_blocks` | `EIO`, tune2fs prints `while updating quota limits (%d)`, **exit 1**, nothing created | e2fsprogs:lib/support/quotaio_v2.c:212-233, :238-293; e2fsprogs:lib/support/quotaio.c:248-259 |
| G11 | `ext2fs_read_bitmaps` fails | error, exit 1 | e2fsprogs:lib/support/mkquota.c:185-189; e2fsprogs:lib/support/quotaio.c:203 |
| G12 | volume too full for the quota blocks | `ext2fs_new_block` fails -> `quota_file_close` error path calls `quota_inode_truncate`, tune2fs exit 1 | e2fsprogs:lib/support/mkquota.c:207-215 |

**Defaults.**

| Value | Default | Pointer |
|---|---|---|
| quota types when only `-O quota` | usr and grp (not prj) | e2fsprogs:misc/tune2fs.c:1556-1562 |
| file format | `QFMT_VFS_V1` -> quota tree **version 1** (`V2_VERSION_R1`), 72-byte entries; v0 is read but never written | e2fsprogs:lib/support/mkquota.c:172; e2fsprogs:lib/support/quotaio_v2.c:304-312 |
| `dqi_bgrace`, `dqi_igrace` | `MAX_DQ_TIME` = `MAX_IQ_TIME` = 604800 | e2fsprogs:lib/support/quotaio.h:95-96; e2fsprogs:lib/support/quotaio_v2.c:315-316 |
| `dqi_flags` | 0; every value is masked with `V2_DQF_MASK` (0) | e2fsprogs:lib/support/quotaio_v2.c:317; e2fsprogs:lib/support/quotaio_v2.h:25 |
| inode mapping | extents if the `extent` feature is set **at this moment**, else block map | e2fsprogs:lib/support/quotaio.c:298-299 |
| block size, inode size | those of the existing volume (tune2fs never reads `mke2fs.conf`) | traced: no profile call in e2fsprogs:misc/tune2fs.c |
| volume timestamps in the quota inode | `now = fs->now ? fs->now : time(0)` | e2fsprogs:lib/support/quotaio.c:291 |

**Writes.** Inode 3 and/or 4 (and the project inode), their data blocks, block bitmap + group descriptor counts, `s_usr_quota_inum` (0x240) /
`s_grp_quota_inum` (0x244) / `s_prj_quota_inum` (0x26C) via `quota_set_sb_inum`, the feature words (`quota`, plus `project` for prj), free counts, backup superblocks.
Layouts: sections 6 and 10. Offsets of the three superblock fields: `assumed` (e2fsprogs:lib/ext2fs/ext2_fs.h not re-read for offsets; the field names are
`s_usr_quota_inum`, `s_grp_quota_inum`, `s_prj_quota_inum` as used at e2fsprogs:lib/support/quotaio.h:250-265).

**Parameter rules.**
- `-O quota` + `-Q <list>`: only the listed types; `usrquota`/`grpquota`/`prjquota` accepted by prefix (section 5).
- `-O quota,project` in one `-O`: both `FEATURE_ON` branches run, quota first (:1548) then project (:1567); the project branch **overrides** the default `QOPT_DISABLE` for prj with `QOPT_ENABLE` (:1575). Result: usr + grp + prj.
- `-O quota,^project`: the project branch is a `FEATURE_OFF` (only if project was set before): sets prj `QOPT_DISABLE`.
- Volume has `project` but not `quota`, command `-O quota` (EXT4-QUOTA-001): usr and grp are created, prj is `QOPT_DISABLE` (G3); `handle_quota_options` then reaches the prj disable branch and **clears the `project` feature** (:1866-1877) although `s_prj_quota_inum` was 0 (`quota_remove_inode` returns 0 at :120-121 before touching anything). The result has `quota` and **no** `project`. Detail in section 4.
- `-O quota` + `-O orphan_file` in one command (a removed case): orphan file is created first (:3525-3542), quota second (:3544); the orphan inode is then excluded from usage (section 7).
- tune2fs `-O quota` needs no `-I`/extent/journal; it does **not** require any other feature. `extent` absent => block-mapped quota files (EXT4-QUOTA-001 path).

### 2a. Interrupted creation (a removed case, crash recipe; all `unobserved` at run time, order `traced`)

Sequence for one type, usr (inode 3), extents feature on:
1. `ext2fs_read_inode(3)`; if `EXT2_I_SIZE != 0` -> `quota_inode_truncate` first. e2fsprogs:lib/support/quotaio.c:277-287.
2. `ext2fs_write_new_inode(3)` with `i_mode 0100600`, `i_links_count 1`, `i_flags = IMMUTABLE_FL | EXTENTS_FL`, `i_size 0`, `i_blocks 0`: first write to disk. :289-301 (the call record 688 cites is the `quota_inode_init_new` call at e2fsprogs:lib/support/quotaio.c:339).
3. `ext2fs_file_open`; `v2_new_io` writes the header (8 bytes at offset 0) and info (24 bytes at 8): first data block allocated here (bitmap in memory only). e2fsprogs:lib/support/quotaio_v2.c:310-327.
4. tree inserts (`do_insert_tree`), each `get_free_dqblk` writes 1 KiB of zeros "to assure allocation": more blocks allocated and the inode rewritten by `ext2fs_bmap2`. e2fsprogs:lib/support/quotaio_tree.c:89-117.
5. `quota_file_close`: (no `end_io`, only `ext2fs_file_close`, which flushes the buffer). e2fsprogs:lib/support/quotaio.c:384-399.
6. `quota_set_sb_inum(3)`, `ext2fs_mark_bb_dirty`, **SUPER_ONLY cleared**. e2fsprogs:lib/support/mkquota.c:218-221.
7. after all types: `ext2fs_write_bitmaps` (:224). Group descriptors and superblock only at close.
8. back in tune2fs: feature bit set (:1857-1860), `ext2fs_mark_super_dirty` (:1893-1894).
Consequence for a kill: the superblock on disk is still the old one (feature off, inum fields 0) through step 8; the **block bitmap on disk is also still old until step 7**,
while inode 3 already maps data blocks (steps 2-4). A kill after step 2 gives inode 3 with i_size 0; after step 3 with i_size 32 (the info block ends at byte 32: 8+24) and `dqi_blocks` 2 in memory only;
the record's "header and info written, i_size 32, dqi_blocks 2" stage is the state after step 3 once the file is flushed (the buffer is flushed on `file_close`, so a kill before `file_close`
leaves i_size at what `ext2fs_file_set_size2` wrote: it is written by `ext2fs_file_write` at each call, e2fsprogs:lib/ext2fs/fileio.c:528-535). `dqi_blocks` on disk at that stage: the info
struct is written once at step 3 (value 2) and rewritten at `quota_file_close` only if `IOFL_INFODIRTY` (:386-391), so a kill in the tree phase leaves `dqi_blocks` 2 on disk while i_size already covers more blocks. Mark `unobserved`.
An in-process kill needs a debugger or fault injection; a tune2fs run cannot be stopped at a chosen line by a builder script (`unobserved`: the builder has no hook).

## 3. `-O ^quota` (a removed case) and `-Q ^usr|^grp|^prj`

**Path.** `update_feature_set` -> `FEATURE_OFF(quota)` branch -> `handle_quota_options` -> per type `quota_remove_inode` -> `quota_inode_truncate` -> `ext2fs_punch`.
Pointers: e2fsprogs:misc/tune2fs.c:1584-1597; :1866-1877; e2fsprogs:lib/support/mkquota.c:108-147; e2fsprogs:lib/support/quotaio.c:108-135.

**Guards.**

| # | Condition | Effect | Pointer |
|---|---|---|---|
| D1 | `^quota` with `-Q` also given | warning `'^quota' option overrides '-Q'`; `-Q` values are overwritten with DISABLE | e2fsprogs:misc/tune2fs.c:1590-1596 |
| D2 | `^quota` sets **all three** types DISABLE, including prj | the **`project` feature is cleared too** (:1874-1877 runs for prj even when `s_prj_quota_inum` was 0) | e2fsprogs:misc/tune2fs.c:1595-1596, :1866-1877 |
| D3 | `s_*_quota_inum == 0` for the type | `quota_remove_inode` returns 0 after `ext2fs_read_bitmaps`; nothing written | e2fsprogs:lib/support/mkquota.c:113-121 |
| D4 | mounted/busy | refusal (common guard) | e2fsprogs:misc/tune2fs.c:3544-3550 |
| D5 | quota bit is cleared in `sb` by `e2p_edit_feature2` itself (no re-set) | feature off even if a later step fails | e2fsprogs:misc/tune2fs.c:1177 |
| D6 | after the loop, `!qtype_bits` and every `s_*_quota_inum == 0` | `ext2fs_clear_feature_quota` (already clear for `-O ^quota`; **this is what clears the bit for `-Q ^usr ^grp` ...**) | e2fsprogs:misc/tune2fs.c:1882-1892 |

**Writes (per type, in order USR, GRP, PRJ).**
1. `quota_inode_truncate(ino)`: for ino == 3, 4 or `s_prj_quota_inum` (compared with `quota_type2inum`): sets dtime in memory, `ext2fs_punch` frees all blocks
   (`ext2fs_block_alloc_stats2` each: bitmap in memory, group free counts, `s_free_blocks_count`), SUPER_ONLY cleared, `memset(inode, 0, 128)` then **`ext2fs_write_inode`
   writes the inode as all-zero for the first 128 bytes** (inode 3/4 are not freed in the inode bitmap: reserved). e2fsprogs:lib/support/quotaio.c:117-134.
   If the inode has no valid blocks (`i_size 0` / fast form) it returns before the punch with only dtime set in memory (:122-124).
2. project inode (`qf_ino >= EXT2_FIRST_INODE`): re-read, `memset(0)`, `ext2fs_write_inode`, `ext2fs_inode_alloc_stats2(-1)` (inode bitmap bit cleared, group free inodes +1). mkquota.c:125-135.
   Note: `ext2fs_write_inode` writes only 128 bytes (`struct ext2_inode`) of a 256-byte inode: the **extra part (offset 128..255) of the freed project inode keeps its old bytes**, including `i_extra_isize` and the old checksum_hi. `traced` (`struct ext2_inode` at :110/:126; `ext2fs_write_inode` = `ext2fs_write_inode2(..., sizeof(struct ext2_inode), 0)` e2fsprogs:lib/ext2fs/inode.c:1030-1031); effect on the inode checksum: `assumed` (csum.c not read).
3. `quota_set_sb_inum(fs, 0, type)` (memory), `ext2fs_mark_super_dirty`, **`fs->flags &= ~EXT2_FLAG_SUPER_ONLY`**, `ext2fs_write_bitmaps` (bitmaps hit the disk here). mkquota.c:137-145.
4. after the loop: project bit cleared for prj (:1875); quota bit cleared when no type remains (:1888).
5. close: group descriptors, backups, primary superblock (section 1).
Crash recipe a removed case (kill after `quotaio.c:133` and before the close): at that point on disk the zeroed inode 3 (or 4) and the **old** bitmaps (the freed blocks still marked used), old group descriptors,
old superblock (`s_usr_quota_inum` 3, quota bit on). If the kill is after `mkquota.c:141` (bitmaps written) the bitmaps are new and descriptors/superblock old. Both `unobserved`; no builder hook.
Project variant: ordinary inode zeroed in its first 128 bytes, and **freed in the inode bitmap only in memory until `ext2fs_write_bitmaps`** (:133-134 vs :141).

**Parameter rules.** `^quota` removes all; `-Q ^usr` removes only user quota (quota bit stays while any other inum is nonzero, :1882-1892); `^prj`/`-O ^project` removes the project file and clears the `project` bit while keeping `quota` if usr/grp remain.

## 4. `-O project`, `-O ^project`, and `-O quota,project` (EXT4-QUOTA-001, 005, 007, 015, 017, 019)

**Path.** `update_feature_set` -> `FEATURE_ON(project)` -> `Q_flag=1`, prj ENABLE -> `handle_quota_options` -> prj file created -> project and quota bits set.

**Guards.**

| # | Condition | Effect | Pointer |
|---|---|---|---|
| P1 | `s_inode_size == 128` | `Cannot enable project feature; inode size too small.`, **return 1** (nothing written; the project bit set by `e2p_edit_feature2` is not flushed because tune2fs exits) | e2fsprogs:misc/tune2fs.c:1567-1573 |
| P2 | project bit already set | no-op | e2fsprogs:misc/tune2fs.c:1567 |
| P3 | `-O project` on a volume **without** the quota bit | allowed: only prj enabled; `quota` bit is set after the prj file is written (:1857-1860). Result: `quota` + `project`, `s_usr_quota_inum` 0, `s_grp_quota_inum` 0, `s_prj_quota_inum` = new inode | e2fsprogs:misc/tune2fs.c:1567-1576, :1856-1865 |
| P4 | project inode number | `ext2fs_new_inode(fs, EXT2_ROOT_INO, ...)`: lowest free inode **>= `EXT2_FIRST_INODE`** in group 0 first, wrapping to later groups. Never a number in 11..first_ino-1; tune2fs cannot make the second variant of EXT4-QUOTA-001 | e2fsprogs:lib/ext2fs/alloc.c:104-141; e2fsprogs:lib/support/quotaio.c:324-330 |
| P5 | bitmap `check_inode_uninit` on the chosen group | clears INODE_UNINIT and BLOCK_UNINIT of that group's descriptor | e2fsprogs:lib/ext2fs/alloc.c:60-80, :117 |
| P6 | the project inode is excluded from usage computation when `s_prj_quota_inum` is set | on a later `-O quota` run it is not counted; at first creation `s_prj_quota_inum` is 0 so the check compares with 0 and the new inode (allocated **after** `quota_compute_usage`) is not yet in the scan | e2fsprogs:lib/support/mkquota.c:510-513; e2fsprogs:misc/tune2fs.c:1831 vs :1849 |
| P7 | `-O ^project` | prj DISABLE, `Q_flag=1`; `handle_quota_options` removes the prj file and clears `project` (:1874-1876), clears `quota` only if usr and grp inums are also 0 | e2fsprogs:misc/tune2fs.c:1578-1582, :1866-1892 |
| P8 | `-O quota` on a volume with `project` and **without** quota (EXT4-QUOTA-001 base) | project bit **cleared** (section 2 parameter rules); `s_prj_quota_inum` stays 0 | e2fsprogs:misc/tune2fs.c:1556-1562, :1866-1877 |

**Defaults.** prj entries use `i_projid` at inode offset 0x9C when `i_extra_isize >= 32` (`ext2fs_inode_includes(128 + i_extra_isize, i_projid)`), else id **0**.
e2fsprogs:lib/support/mkquota.c:260-280 get_qid; e2fsprogs:lib/ext2fs/ext2_fs.h:503 (`i_projid` at `/*9c*/`), :515-517 ext2fs_inode_includes. `struct ext2_inode_large` is 160 bytes (0xA0): e2fsprogs:lib/ext2fs/ext2_fs.h:452-504.
`project_quota_valid` is `s_inode_size > 128`. e2fsprogs:lib/support/mkquota.c:255-258.

**Writes.** project quota file: magic `0xd9c03f14` (`INITQMAGICS[PRJQUOTA]`), version 1. e2fsprogs:lib/support/quotaio.h:73-77. Inode flags as section 6. Feature words: `quota` (ro_compat 0x100) and `project` (ro_compat 0x2000) `assumed` (values not re-read).

**Parameter rules.**
- mke2fs side (not tune2fs, noted because the inputs depend on it): `mke2fs -O project` with no `quota` makes the `project` bit and **no quota inodes** (`create_quota_inodes` only if the quota bit is set); `quotatype_bits` defaults to usr|grp and project adds the prj bit. `-I 128` with project: mke2fs refuses. e2fsprogs:misc/mke2fs.c:110, :2721-2732, :3720-3721.
- a removed case (inodes with `i_extra_isize < 32` beside inodes with a project id): tune2fs makes the first kind only by `-I` growing the inode size (section 8: all existing inodes get `i_extra_isize` 0); then `-O project` / `-O quota,project` can be enabled because `s_inode_size` is now 256. Inodes created after that by a writer that sets `i_extra_isize = 32` carry a project id. The charge for the old inodes goes to project id 0 (get_qid above).
- a removed case/017 (`older:tune2fs v1.46.3` vs `v1.46.4`): **not traceable** (no older source tree); in v1.47.4 `-O quota,project` creates all three files in one run (above). `unobserved`.

## 5. `-Q` quota options (EXT4-QUOTA-001 group variant, 016, 031 variants)

**Path.** `parse_tune2fs_options` case `'Q'` -> `Q_flag = 1`, `parse_quota_opts(optarg, option_handle_function)` -> `quota_enable[type]` -> `handle_quota_options` (section 2).
Pointers: e2fsprogs:misc/tune2fs.c:2149-2155; e2fsprogs:lib/support/mkquota.c:680-707 parse_quota_opts; e2fsprogs:misc/tune2fs.c:1898-1923 option_handle_function.

**Guards.**

| # | Condition | Effect | Pointer |
|---|---|---|---|
| Q1 | token matches by **prefix**: `usr*` / `grp*` / `prj*` enable; `^usr*` / `^grp*` / `^prj*` disable (so `usrquota`, `grpquota`, `prjquota` and also `usrfoo` pass) | otherwise `Bad quota options specified.`, **`exit(1)` before the filesystem is opened** | e2fsprogs:misc/tune2fs.c:1898-1923, :2151-2153 |
| Q2 | `-Q` only, quota bit absent | allowed: quota bit set after the first file is written; project bit set if prj | e2fsprogs:misc/tune2fs.c:1856-1865 |
| Q3 | type already enabled (inum nonzero) | skipped (G6); types **not named** are left as they are, not disabled | e2fsprogs:misc/tune2fs.c:1803-1812 |
| Q4 | `-Q prjquota` with 128-byte inodes | refused (G5) | e2fsprogs:misc/tune2fs.c:1795-1800 |
| Q5 | mounted/busy | refused | e2fsprogs:misc/tune2fs.c:3544-3550 |
| Q6 | `-Q` and no `-O` | fine: `Q_flag` alone drives the step | e2fsprogs:misc/tune2fs.c:3544 |

**Parameter rules / results.**
- `tune2fs -O quota -Q grpquota` on a volume without quota: only the group file (inode 4); `s_usr_quota_inum` 0, `s_grp_quota_inum` 4. (EXT4-QUOTA-001 group variant.) The record's text "tune2fs -O quota -Q grpquota" matches the code; `-Q grpquota` alone gives the same result.
- `tune2fs -O quota -Q usrquota`: only inode 3.
- `-Q` types are applied in the fixed order usr, grp, prj, whatever the order on the command line.
- The `-E`/`quotatype=` option is **mke2fs only**; tune2fs `-E` has no `quotatype` (parse_extended_opts tokens at e2fsprogs:misc/tune2fs.c:2292-2437 do not include it; `traced` for the tokens shown up to 2437, the remainder of the list `assumed` not to add it).

## 6. The quota file writer (what `quota_write_inode` leaves)

Shared by sections 2, 4, 5. All `traced` unless marked.

**Inode (3, 4, or the project inode)** from `quota_inode_init_new` + `ext2fs_write_new_inode`:

| Field | Value | Pointer |
|---|---|---|
| i_mode | `0100600` (`LINUX_S_IFREG \| 0600`) | e2fsprogs:lib/support/quotaio.c:296 |
| i_uid, i_gid (+ high) | 0 (inode zeroed first) | e2fsprogs:lib/support/quotaio.c:289 |
| i_links_count | 1 | :295 |
| i_flags | `EXT2_IMMUTABLE_FL` (0x10) plus `EXT4_EXTENTS_FL` (0x80000) **iff** the `extent` feature is set | :297-299 |
| i_atime, i_ctime, i_mtime | `time(0)` (or `fs->now`) | :291-294 |
| i_dtime, i_generation, i_file_acl | 0 | :289 |
| i_size | `dqi_blocks * 1024` after the writes (largest byte written = end of the highest tree block); set by `ext2fs_file_write` | e2fsprogs:lib/ext2fs/fileio.c:528-535 |
| i_blocks | 512-byte units of **all** blocks allocated: data blocks (+ extent-tree blocks, none for <= 4 extents) | e2fsprogs:lib/ext2fs/bmap.c:477-479 |
| i_extra_isize (inode size > 128) | `sizeof(struct ext2_inode_large) - 128` = **32** | e2fsprogs:lib/ext2fs/inode.c:1066-1067; e2fsprogs:lib/ext2fs/ext2_fs.h:452-504 |
| i_crtime | `time` (the fs time) when 0 | e2fsprogs:lib/ext2fs/inode.c:1068-1069 |
| bytes 128+4 .. of the large part not named above | 0 (`memset(buf,0,size)`) | e2fsprogs:lib/ext2fs/inode.c:1062 |
| inode checksum | `ext2fs_write_inode_full` computes it when `metadata_csum` | `assumed` (csum.c not read) |
| i_block with EXTENTS_FL | extent header written by `ext2fs_extent_open2` when i_block is all zero: magic 0xF30A, entries 0, `eh_max` 4 (60-12)/12, depth 0 | e2fsprogs:lib/ext2fs/extent.c:250-263 |

**File contents (quota tree, version 1).** Tree blocks are 1024 bytes (`QT_BLKSIZE`) whatever the filesystem block size. e2fsprogs:lib/support/quotaio_tree.h:12-16.

| Item | Offset in file | Content | Pointer |
|---|---|---|---|
| header magic | 0 (u32 LE) | `0xd9c01f11` usr / `0xd9c01927` grp / `0xd9c03f14` prj | e2fsprogs:lib/support/quotaio_v2.c:308; e2fsprogs:lib/support/quotaio.h:73-77 |
| header version | 4 (u32) | 1 | e2fsprogs:lib/support/quotaio_v2.c:309 |
| `dqi_bgrace` | 8 | 604800 | :315 |
| `dqi_igrace` | 12 | 604800 | :316 |
| `dqi_flags` | 16 | 0 | :317 |
| `dqi_blocks` | 20 | starts 2 (`QT_TREEOFF+1`), grows by `get_free_dqblk`; rewritten at close only if info dirty (it is, after any insert) | :318; e2fsprogs:lib/support/quotaio_tree.c:112-114; e2fsprogs:lib/support/quotaio.c:386-391 |
| `dqi_free_blk` | 24 | 0 | :319 |
| `dqi_free_entry` | 28 | number of the first data block with free entries (5 for one entry) | e2fsprogs:lib/support/quotaio_tree.c:222 |
| block 1 (root, depth 0) | 1024 | 256 x u32 refs, index `id >> 24` | e2fsprogs:lib/support/quotaio_tree.c:51-54 get_index |
| blocks 2, 3 (depths 1, 2) | 2048, 3072 | refs by `(id >> 16) & 0xff`, `(id >> 8) & 0xff` | same |
| block 4 (depth 3, leaf index) | 4096 | refs by `id & 0xff` to data blocks | same |
| data block 5 | 5120 | 16-byte header (`next_free` u32, `prev_free` u32, `entries` u16, pad u16 + u32), then entries of 72 bytes: 14 per block, slack 0 | e2fsprogs:lib/support/quotaio_tree.h:22-30; quotaio_tree.c:45-49 |

One-entry file (id 0): `dqi_blocks` 6, i_size 6144, blocks 1..4 each with one non-zero ref (root[0]=2, b2[0]=3, b3[0]=4, b4[0]=5), data block 5 with `dqdh_entries` 1 and
entry 0 at byte 5136. Ids are inserted in ascending order (dict compare `dict_uint_cmp`), each into the **first unused 72-byte slot** of `dqi_free_entry`'s block; when a block becomes full
(`entries+1 >= 14`) it leaves the free list and the next insert takes a new block (`get_free_dqblk` -> next number). e2fsprogs:lib/support/quotaio_tree.c:194-249, :252-302; e2fsprogs:lib/support/mkquota.c:149-163, :239-253.

**Entry (v1, 72 bytes)** `v2r1_mem2diskdqblk`: id@0 (u32), pad@4 (0), ihardlimit@8, isoftlimit@16, curinodes@24, bhardlimit@32, bsoftlimit@40, curspace@48 (bytes), btime@56, itime@64 (all u64). e2fsprogs:lib/support/quotaio_v2.h:54-67; e2fsprogs:lib/support/quotaio_v2.c:133-149.
- An entry is **not written** when curspace, curinodes and all four limits are 0 (`qtree_delete_dquot` with `dqb_off` 0 is a no-op). e2fsprogs:lib/support/quotaio_v2.c:361-371; quotaio_tree.c:435-442.
- If the bytes would be all zero the writer sets `dqb_itime` = 1 (cannot happen with a non-zero count). :147-148.
- `update_grace_times` (called for every entry at write): `btime = now + dqi_bgrace` if `bsoftlimit != 0` and `toqb(curspace) > bsoftlimit` and btime was 0, else 0; same for inodes (`itime`). `now = time(0)`. So timers are non-zero only when limits were carried over from an `aquota.*` file (G9) with usage above the soft limit. e2fsprogs:lib/support/quotaio.c:84-106.

**Block allocation (data blocks), `traced`, physical numbers `unobserved`.**
- Each distinct file block is allocated at its **first write**, not at flush: `ext2fs_file_write` calls `ext2fs_bmap2(BMAP_ALLOC)` when `physblock` is 0. e2fsprogs:lib/ext2fs/fileio.c:469-496.
- Goal: extent path: previous logical block's physical (`extent_bmap(block-1)`); if the previous block is not mapped the goal is 0 and `ext2fs_new_block3` then takes the first free block from `s_first_data_block`. Block-map path (blocks 0..11 direct): `i_block[block-1]`, or `ext2fs_find_inode_goal` for block 0 (group-first-block, flex-aligned) when the inode has no block yet. e2fsprogs:lib/ext2fs/bmap.c:244-262, :363-387; e2fsprogs:lib/ext2fs/alloc.c:147-202, :347-388.
- Tree blocks are first touched in this order: 0 (header), 2, 3, 4, 5 (each by `get_free_dqblk` writing zeros) and **block 1 last** (the root is rewritten after the recursion; the earlier read of block 1 allocates nothing). e2fsprogs:lib/support/quotaio_tree.c:252-302.
- Consequence by filesystem block size (`bs`), file with 6 tree blocks (one id):

| bs | file blocks | allocation order (logical) | i_size | i_blocks | mapping |
|---|---|---|---|---|---|
| 1024 | 6 | 0, 2, 3, 4, 5, 1 | 6144 | 12 | extents: 3 extents [0,1) [1,2) [2,6), with the middle one **physically after** the others (p, p+5, p+1..p+4), if all those blocks are free; block map: `i_block[0..5]` = p, p+5, p+1, p+2, p+3, p+4 |
| 2048 | 3 | 0, 1, 2 | 6144 | 12 | one contiguous extent if free blocks are contiguous |
| 4096 | 2 | 0, 1 | 6144 | 16 | one extent of 2 blocks |
| 8192 .. 65536 | 1 | 0 | 6144 | bs/512 | one extent of 1 block (64 tree blocks per fs block at 65536) |
Table is code-derived assuming contiguous free space from the first free block; `unobserved` in detail (the chosen blocks depend on the volume).

**Bitmaps and counts.** `ext2fs_block_alloc_stats2` per block (bitmap bit, group `free_blocks`, clear BLOCK_UNINIT, descriptor checksum, `s_free_blocks_count`); `ext2fs_inode_alloc_stats2` for the project inode only (inodes 3 and 4 are already marked used). e2fsprogs:lib/ext2fs/alloc_stats.c:18-54, :61-87.
Writes on disk: bitmaps at `ext2fs_write_bitmaps` (mkquota.c:224), descriptors and superblocks at close.

## 7. Usage computation `quota_compute_usage` (feeds every `-O quota`, `-Q` enable; a removed case, 018, 019, 7062)

**Path.** `quota_init_context(qtype_bits)` builds a dict per enabled type (`qtype_bits` nonzero: only those; zero: those with an inum) -> `quota_compute_usage` scans all inodes. e2fsprogs:lib/support/mkquota.c:294-332, :472-524; called at e2fsprogs:misc/tune2fs.c:1830-1831.

**Rules (every inode scanned by `ext2fs_get_next_inode_full`):**

| Rule | Condition | Pointer |
|---|---|---|
| counted | `i_links_count != 0` **and** (`ino == 2` **or** (`ino >= s_first_ino` **and** `ino != quota_type2inum(PRJQUOTA)` **and** `ino != s_orphan_file_inum`)) | e2fsprogs:lib/support/mkquota.c:508-513 |
| not counted | inodes 1, 3..10 (bad blocks, quota, resize, journal) and every inode below `s_first_ino` other than root; the orphan file; the project quota inode when `s_prj_quota_inum` is set | same |
| not counted | inodes with `i_links_count == 0` (deleted) | :508-509 |
| space charged | `ext2fs_get_stat_i_blocks(...) << 9` = `i_blocks` (plus `l_i_blocks_hi` with `huge_file`; times fs-blocks/512 if `HUGE_FILE_FL`) x 512: data, extent-tree, indirect and xattr-block blocks; **inline data and fast symlinks have i_blocks 0** | e2fsprogs:lib/ext2fs/blknum.c:91-102; mkquota.c:514 |
| inode charged | +1 per counted inode | :517 |
| owner | usr: `i_uid \| l_i_uid_high << 16`; grp same; prj: `i_projid` if `i_extra_isize >= 32` else 0 | e2fsprogs:lib/ext2fs/ext2_fs.h:540-542; mkquota.c:260-280 |
| prj skipped entirely | `s_inode_size == 128` | mkquota.c:404, :433, :461 |
| EA inodes | counted **on their own owner ids** like any inode (they have links); the inode that references them is charged only its own `i_blocks` + 1 | no special case in :508-517 (a removed case) |
| ids above 65535 | combined with the `*_high` halves | ext2_fs.h:540-541 |
| the quota files themselves | inodes 3, 4 not counted; the project inode is not in the scan (allocated after); **their blocks are charged to nobody** | mkquota.c:511-513; tune2fs.c:1831 vs :1849 |

The journal, resize inode and root's lost+found: journal (8) and resize (7) are < first_ino: not counted. `lost+found` (11) and root (2) are, owned by uid/gid 0 (as created).
Dict entries are created lazily per id (`get_dq`); ids with no owning inode never exist. e2fsprogs:lib/support/mkquota.c:365-383.
When a file in the root directory (G9) has limits for an id with no inode, a limits-only entry is created and written. e2fsprogs:lib/support/mkquota.c:534-567.

## 8. `-I new_size` (inode size change; a removed case base)

**Path.** `-I` parse -> `check_fsck_needed` + undo setup at open -> (after `-O`/`-Q`) `resize_inode` -> `get_move_bitmaps`, `move_block`, `inode_scan_and_fix`, `group_desc_scan_and_fix`, `expand_inode_table` -> `rewrite_metadata_checksums`.
Pointers: e2fsprogs:misc/tune2fs.c:2202-2220, :3279-3312, :3697-3741, :2877-2959, :2497-2544, :2572-2641, :2682-2751, :2758-2781, :2783-2857, :969-995.

**Guards (in order).**

| # | Condition | Effect | Pointer |
|---|---|---|---|
| I1 | not a power of two | `Inode size must be a power of two`, usage exit | e2fsprogs:misc/tune2fs.c:2210-2216 |
| I2 | `new == current` | `The inode size is already %lu`, rc 1 | :3285-3290 |
| I3 | `new < current` | `Shrinking inode size is not supported`, rc 1 | :3291-3296 |
| I4 | `new > blocksize` | `Invalid inode size`, rc 1 | :3297-3302 |
| I5 | `check_fsck_needed`: `!(s_state & VALID_FS)` or `s_state & ERROR_FS` or `s_lastcheck < s_mtime` | prints "please run e2fsck -f", rc 1 | :468-480, :3303-3306 |
| I6 | interactive tty or `TUNE2FS_FORCE_PROMPT` | 5-second `proceed_question`; non-tty: no prompt | :483-488 |
| I7 | undo file: `-I` forces `undo_file`; default dir `$E2FSPROGS_UNDO_DIR` or `/var/lib/e2fsprogs`; if the dir is `none`, empty, or not writable -> **silently no undo file**, continue. Otherwise an `e2undo` file `tune2fs-<basename>.e2undo` is (re)created and the io manager is swapped and the fs reopened | :3311-3326, :2961-3034 |
| I8 | mounted/busy | refused | :3698-3704 |
| I9 | **`flex_bg` feature set** | `Changing the inode size not supported for filesystems with the flex_bg feature enabled.`, rc 1. **`mke2fs -t ext4` has `flex_bg` in its profile**, so `-I` needs a volume made with `-O ^flex_bg` | e2fsprogs:misc/tune2fs.c:3705-3712; e2fsprogs:misc/mke2fs.conf.in:13-14 |
| I10 | not enough free blocks to move the data that sits after each inode table, a bad block there, or no free block in the **same group** for a bitmap that must move | `Not enough space to increase inode size`, ENOSPC; `Failed to relocate blocks` | e2fsprogs:misc/tune2fs.c:2497-2544, :2606-2614 |

**Writes.** In place: the inode table of each group is rewritten with `new_size` records per inode: `memcpy` of the old 128 (or old size) bytes then **zero fill of the new bytes**
(so `i_extra_isize` = 0 for **every** pre-existing inode, in use or not). `s_inode_size` = new; `inode_blocks_per_group` = ceil(ipg x new / bs); blocks after the table
are copied elsewhere (new block = first free from the previous new block) and every referencing inode/EA-block/bitmap pointer is patched. e2fsprogs:misc/tune2fs.c:2798-2847, :2586-2636, :2682-2781.
State: `s_state &= ~VALID_FS` during, restored to VALID after `expand_inode_table`; `ext2fs_calculate_summary_stats(fs, 1)`; `ext2fs_update_dynamic_rev`. :2883, :2906, :2938-2943.
`rewrite_checksums = REWRITE_ALL` after success: `rewrite_metadata_checksums` re-inits the csum seed, recomputes all descriptor checksums, **rewrites every inode** with `ext2fs_write_inode_full(... new size)` (in-use inodes as they are; inodes not in the bitmap are zeroed), fixes extent block and directory block checksums, sets `s_checksum_type`, clears SUPER_ONLY. e2fsprogs:misc/tune2fs.c:3723-3741, :969-995, :831-879.
It does not set `i_extra_isize`, `s_min_extra_isize` or `s_want_extra_isize` (no assignment in resize_inode or the rewrite). `traced` by absence over :2877-2959 and :831-879.
Effect on the inode checksum width of inodes with `i_extra_isize` 0: `assumed` (the `EXT4_INODE_CSUM_HI_EXTRA_END` rule in csum.c was not read).

**Parameter rules.** `-I` and quota in one command: quota steps run first (:3544) at the **old** inode size; `-O project` with `-I 256` in the same command would hit P1 first. Put them in two commands (`-I 256`, then `-O quota,project`).
`-I` with `-O ^flex_bg` in one command: the feature step runs first (:3499-3503) but `flex_bg` clear itself is refused by group layout logic? `unobserved` (not followed: `FEATURE_OFF flex_bg` branch at e2fsprogs:misc/tune2fs.c:1300-1500 region not read).

## 9. Other features the inputs name

### 9a. `-O orphan_file` / `-O quota,orphan_file` (a removed case)
- Set: requires `has_journal` (`orphan_file feature can be set only for filesystems with journal`, rc 1); sets `orphan_file_blocks = ext2fs_default_orphan_file_blocks(fs)` and the bit; the file is created later at :3525-3542 (`ext2fs_read_bitmaps` then `ext2fs_create_orphan_file`). e2fsprogs:misc/tune2fs.c:1258-1271, :3525-3542.
- Inode: `ext2fs_new_inode(fs, EXT2_ROOT_INO, ...)` = lowest free >= first_ino (so **12** on a fresh volume that has lost+found at 11 and nothing else; before the project quota inode when both are made in one command, because orphan creation runs first). Flags `EXTENTS_FL`, mode `0100600`, links 1. e2fsprogs:lib/ext2fs/orphan.c:122-206.
- Clear: refused while mounted; `orphan_present` set and no `-f -f` => refuse; frees file and inode. e2fsprogs:misc/tune2fs.c:1223-1256.
- Usage computation skips `s_orphan_file_inum` (section 7).
- `-E orphan_file_size=` is the size option of this tune2fs run (:2429-2437).

### 9b. `-O ea_inode` (a removed case base)
- Setting is allowed (in `ok_features`), clearing is not. The base for 7062 is a volume made by mke2fs (record `requires` `mkfs.ext4:-O ea_inode`, mount `user_xattr`) with EA-inode files written **by the kernel**; tune2fs then adds quota (section 2) and the usage rules in section 7 apply: EA inode counted on its own ids, referencing inode not charged for the value.
- `-O ea_inode` in the same command as `-O quota`: no interaction code between the two branches. `traced` by absence.

### 9c. `-O extent` (EXT4-QUOTA-001 / 009 interplay)
- Setting `extent` after the fact is allowed (`ok_features`), clearing is refused. Quota files created **after** that get `EXTENTS_FL`; quota files created before stay block-mapped (nothing converts them). e2fsprogs:misc/tune2fs.c:191; e2fsprogs:lib/support/quotaio.c:298-299.
- For EXT4-QUOTA-001 (quota file on a volume without `extent`) the route with tune2fs is `mke2fs -O ^extent` first (clearing `extent` by tune2fs is not allowed), then `tune2fs -O quota`: block-mapped quota inode, `i_flags` 0x10, `i_block[0..5]` as in section 6 (1 KiB blocks).

## 10. Base layouts (what tune2fs leaves)

No `base_layout` line exists in the inputs. Layouts below are the quota structures after `tune2fs -O quota` (and `-O quota,project`) for the volumes the build lines imply.
Position of an inode record: `inode_table_start(group) * bs + ((ino-1) mod ipg) * inode_size`; for inodes 3, 4 and the project inode (12) in group 0 on **inode size 256**:
inode 3 at `itable*bs + 512`, inode 4 at `itable*bs + 768`, inode 12 at `itable*bs + 2816`. The itable block, `s_first_ino`, `s_inodes_per_group` and `bs` come from mke2fs
(`unobserved`; mke2fs not traced here). Smallest size that allows the build: the quota blocks need up to 6 blocks (1 KiB) beyond the used blocks; the build lines of the inputs name no size, so
the layouts are given for **one id (id 0, as on a fresh volume), `bs` 1024 and 4096**.

| Structure | Location | Content / value | Mark |
|---|---|---|---|
| quota inode 3 (user) | inode table, group 0, record 3 | mode 0100600, links 1, flags 0x80010 (extents) / 0x10 (no extents), size 6144, extra_isize 32 | traced |
| quota inode 4 (group) | record 4 | same, magic of grp in the file | traced |
| project quota inode | lowest free inode >= `s_first_ino` (12 on a fresh volume without orphan file; 13 if the orphan file already holds 12) | same fields; magic `0xd9c03f14` | traced (rule) / unobserved (number) |
| `s_usr_quota_inum` | superblock | 3 when user quota present, else 0 | traced |
| `s_grp_quota_inum` | superblock | 4 when group quota present, else 0 | traced |
| `s_prj_quota_inum` | superblock | the project inode number, else 0 | traced |
| extent header in i_block (`bs` 1024) | inode offset 0x28 | magic 0xF30A, entries 3, max 4, depth 0; extents (lblk, len, pblk) = (0,1,p), (1,1,p+5), (2,4,p+1) | traced order, `unobserved` pblk |
| extent header (`bs` 4096) | same | entries 1: (0,2,p) | traced order, `unobserved` pblk |
| file block 0 | first free block (goal 0 -> first free from `s_first_data_block`) | tree blocks 0 (header, info), 1 (root), 2, 3 for bs 4096 | traced / unobserved |
| quota info | file offset 8 | bgrace 604800, igrace 604800, flags 0, blocks 6, free_blk 0, free_entry 5 | traced |
| data block (tree block 5) | file offset 5120 | header 16 bytes; entry 0 at 5136: id 0, curinodes = number of counted inodes owned by 0, curspace = sum of their i_blocks x 512 | traced |
| block bitmap | group of the blocks | bits of the quota blocks set (and project inode in inode bitmap) | traced |
| group descriptor | group 0 | `bg_free_blocks_count` reduced by the quota blocks; BLOCK_UNINIT cleared; checksum recomputed; project inode: `bg_free_inodes_count` -1, `bg_itable_unused` lowered, INODE_UNINIT cleared | traced |
| superblock | offset 1024 | feature words with `quota` (+`project`), quota inums, `s_free_blocks_count`, `s_free_inodes_count`, `s_wtime`, checksum | traced |
| backup superblocks / descriptors | every backup group | updated (MASTER_SB_ONLY cleared); state field without VALID_FS | traced |
| file length of the image | unchanged (tune2fs never grows the image except `resize` which it does not call) | | traced |

Expected sizes of `dqi_blocks` and `i_size` for **n** counted-owner ids: the tree has blocks 0..4 plus data blocks; 14 entries per data block; ids sharing a `(id>>24, id>>16, id>>8)` prefix share
tree blocks 2-4; each distinct prefix costs up to 3 more tree blocks. For the one-id volume: 6 blocks / 6144 bytes. Counted-owner ids on a fresh volume: id 0 only. Data blocks = ceil(n / 14) when the entries land in the same leaf-index block
(ids differing only in the low byte); otherwise each distinct prefix has its own data block. `traced` as to rules, `unobserved` as to counts.

**Bases that tune2fs leaves for the other build lines:**

| Build line | Base state after tune2fs | Mark |
|---|---|---|
| 001, 016, 020, 022, 024, 025, 027, 034 (`-O quota`) | usr + grp quota, quota bit on, project bit as before; each file as above with the ids present at that time (025: 15 ids -> 2 data blocks, 024: 14 -> 1 block, 0 slack) | traced |
| 002 group variant (`-O quota -Q grpquota`) | group file only (inode 4), `s_usr_quota_inum` 0 | traced |
| 004, 005, 017 (`-O quota,project` / `-O project`) | usr + grp + prj (005, 017); prj only (004 via `-O project`/`-Q prjquota`) | traced |
| 007 | usr + grp quota; **project feature off** | traced |
| 018 | quota + orphan file; the orphan inode (12) is not charged | traced |
| 019 | needs `-I` first (section 8): old inodes `i_extra_isize` 0 | traced |
| 7062 | usage counts the EA inode on its own ids | traced |

## 11. Records the code in the sources cannot settle

| Record | Reason |
|---|---|
| EXT4-QUOTA-001 (`older:tune2fs v1.42.4`) | needs the v1.42.4 tree. In v1.47.4 the same input (an `aquota.user` made by quotacheck in the root dir) is read by `quota_file_open` and its **limits** carried over (G9); both version 0 and 1 are accepted by `v2_check_file` (e2fsprogs:lib/support/quotaio_v2.c:229-231) and a v0 file is read with 32-bit limit fields (`v2r0_disk2memdqblk`, :47-66). The output is always version 1. |
| a removed case (v1.42 to v1.42.4: quota inodes with resize and journal inode) | needs the old tree; not present here. |
| a removed case (v1.46.3) | needs the old tree. |
| a removed case | the record names `quota_update_inode`; **no function of that name exists in `lib/support/mkquota.c` v1.47.4** (whole file read). Limits reach the new file only through `quota_read_all_dquots(QREAD_LIMITS)` of an existing `aquota.<type>` file in the root directory (G9) at the moment quota is enabled. tune2fs refuses to run on a mounted volume (e2fsprogs:misc/tune2fs.c:3544-3550), so "setquota on a mounted volume, then unmount" is the kernel's writer, not tune2fs; and a second `tune2fs -O quota` on a volume with quota is a no-op (G1). Grace timers come from `update_grace_times` (section 6). Reported, not decided. |
| a removed case, 690 (crash recipes) | order of writes `traced` (sections 2a, 3); a stop at a chosen line is `unobserved` (no hook). |
| a removed case non-default grace periods / non-zero `dqi_flags` | not producible by tune2fs: values are fixed (section 6); recipe belongs to the kernel writer. |
| a removed case id classes above 255 and `0xffffffff` | tune2fs only writes ids that own a counted inode (section 7); high ids need files with those owners (`i_uid`/`i_gid` high halves) created before the run. |
| a removed case states other than "usual" | need deletions in the tree (`qtree_delete_dquot`) which tune2fs's creation path never performs. |

## 12. Traps (what a build from the option's purpose would miss)

1. **`tune2fs -O quota` clears `project`** when project quota is disabled by default (usr+grp only): on a volume made with `-O project` and no quota, the command removes the project feature (section 4, P8). EXT4-QUOTA-001's result has no `project` bit. e2fsprogs:misc/tune2fs.c:1556-1562, :1866-1877.
2. **`-O ^quota` also clears `project`**, even when no project file exists. e2fsprogs:misc/tune2fs.c:1595-1596, :1874-1877.
3. `-O quota` on a volume that already has the quota bit is a **silent no-op** (no new types are added). `-Q prjquota` is the way to add prj. e2fsprogs:misc/tune2fs.c:1548.
4. `-O quota,project` needs `inode size > 128` or the whole command fails with nothing written (project bit is not flushed). The default `mke2fs.conf` inode size is 256, including for `small`/`floppy` size types; only `hurd` sets 128. e2fsprogs:misc/mke2fs.conf.in:6, :16-23, :41-45; e2fsprogs:misc/tune2fs.c:1569, :1795.
5. **Mounted or busy refuses the quota step**; a loop-attached image counts as mounted only if the kernel reports it so (`unobserved`). e2fsprogs:misc/tune2fs.c:3545.
6. tune2fs **replays a dirty journal before editing**, so a "dirty journal + quota added by tune2fs" image cannot exist (the journal is empty after the run). e2fsprogs:misc/tune2fs.c:3361-3375.
7. **`-I` is refused on any `flex_bg` volume**, i.e. on every default `mke2fs -t ext4` volume; it also needs a freshly checked volume (`VALID_FS`, no `ERROR_FS`, `s_lastcheck >= s_mtime`) and free blocks next to each inode table. e2fsprogs:misc/tune2fs.c:3305-3312, :3705-3712; e2fsprogs:misc/mke2fs.conf.in:13-14.
8. `-I` zero-fills the inode growth: **every** inode, including the quota, journal, resize and root inodes, gets `i_extra_isize` 0 afterwards, and none of `s_min_extra_isize`/`s_want_extra_isize` is changed. e2fsprogs:misc/tune2fs.c:2823-2831.
9. The quota file is **always version 1** with 72-byte entries and 14 entries per data block, whatever the old file had (a version 0 file with 21 entries of 48 bytes is only readable, never written by tune2fs). a removed case's second variant is not reachable from tune2fs. e2fsprogs:lib/support/quotaio_v2.c:309; e2fsprogs:lib/support/quotaio_tree.c:45-49.
10. The quota inode's own blocks are charged to nobody; the usage of id 0 on a fresh volume covers root, lost+found and every other counted inode. The journal (inode 8) is not counted. e2fsprogs:lib/support/mkquota.c:508-513.
11. The project inode number is the lowest free inode >= `s_first_ino`, not a fixed reserved number; the orphan file, if created first (same command or earlier), takes 12 and pushes it to 13. e2fsprogs:lib/ext2fs/alloc.c:104-141; e2fsprogs:lib/ext2fs/orphan.c:142.
12. A quota file's physical blocks are not contiguous with the logical order at 1024-byte blocks (tree block 1, the root, is allocated **last**): the mapping is 3 extents, not 1. e2fsprogs:lib/support/quotaio_tree.c:252-302; e2fsprogs:lib/ext2fs/fileio.c:469-496.
13. `-Q` tokens are matched by prefix and an unknown token exits before the image is opened; `-Q` never disables a type that is not named (`^usr` etc. is needed). e2fsprogs:misc/tune2fs.c:1898-1923, :2151-2153.
14. `quotatype=` exists only in mke2fs `-E`; tune2fs has no equivalent; `-O quota -Q usrquota` is the tune2fs form. e2fsprogs:misc/mke2fs.c:1141-1150.
15. Existing `aquota.user` / `aquota.group` / `aquota.project` files in the root of the volume change what tune2fs writes (limits carried over, timers started) and a **corrupt one aborts the command**. e2fsprogs:misc/tune2fs.c:1836-1848; e2fsprogs:lib/support/quotaio_v2.c:266-291.
16. The e2fsprogs version matters for several inputs (v1.42.4, v1.46.3); the trace is of v1.47.4 only.

Files needed that are not in the sources: e2fsprogs v1.42.4 `misc/tune2fs.c`, `lib/quota/mkquota.c` (EXT4-QUOTA-001, 660) and v1.46.3 `misc/tune2fs.c` (a removed case); `lib/ext2fs/csum.c` (inode checksum width after `-I`, not read); `lib/e2p/feature.c` (`e2p_edit_feature2`, not read: assumed to apply the whole `-O` list left to right in one pass).

<!-- trace round 2026-12-11 -->
# Trace round (whole catalog), 2026-12-11

# Trace addendum: tune2fs (e2fsprogs v1.47.4), step 4b round

Pointers are `e2fsprogs:path:line symbol` (tree `e2fsprogs/v1.47.4`; `T` below = `e2fsprogs:misc/tune2fs.c`). Marks: `traced` (followed in code), `documented` (comment/text in the source), `unobserved` (code does not settle it: runtime state, mke2fs layout, kernel, UB).
Sections 1-11 are options and operations the first trace does not cover; section 12 is base layouts; section 13 traps. The mke2fs-side layout (where group tables sit, `s_reserved_gdt_blocks`, inode count) is the mke2fs unit's; here it is `unobserved` and named as input.

## Corrections

| # | Existing claim | Right value |
|---|---|---|
| C1 | Section 1 step 9: "backup superblocks (MASTER_SB_ONLY was cleared at :3329)" and Close-time writes "backup superblocks ... are written" | True only when no journal was replayed. `ext2fs_open2` sets `EXT2_FLAG_MASTER_SB_ONLY` on every open (e2fsprogs:lib/ext2fs/openfs.c:149); `T:3329` clears it; the replay at `T:3361-3375` reopens the fs and `ext2fs_run_ext3_journal` sets it again (e2fsprogs:debugfs/journal.c:846-852), and nothing in tune2fs clears it afterwards (only `T:3329` mentions the flag). So in a run that replays a journal (needs_recovery set, device not mounted/busy) **no backup superblock is written, and with SUPER_ONLY cleared only group 0's descriptor copy is written** (e2fsprogs:lib/ext2fs/closefs.c:390, :398-399). `traced`. Affects every section that says "backups updated" (existing sections 2, 3, 6, 10) when the base was crashed/uncleanly unmounted. |
| C2 | Section 1, feature lists: incompat `largedir` | The `-O` name is `large_dir` (e2fsprogs:lib/e2p/feature.c:114-115); `-O largedir` is "Invalid filesystem option set" (feature.c:370-373 returns 1 before the ok list; T:1180-1182). `traced`. |
| C3 | Section 8 "Effect on the inode checksum width of inodes with `i_extra_isize` 0: `assumed`" | Resolved: the 32-bit `i_checksum_hi` is used only if inode size > 128 **and** `i_extra_isize >= 4` (`EXT4_INODE_CSUM_HI_EXTRA_END` = offsetof(i_checksum_hi)+2-128 = 4); otherwise only `i_checksum_lo` (16 bits) is written. After `-I` every old inode has `i_extra_isize` 0, so with `metadata_csum` its checksum is the low 16 bits of crc32c(seed, ino, i_generation, whole inode with both csum fields zeroed) and `i_checksum_hi` stays 0. e2fsprogs:lib/ext2fs/csum.c:621-649, :694-714; e2fsprogs:lib/ext2fs/ext2_fs.h:506-508. `traced`. |
| C4 | Section 6 inode table: "inode checksum ... `assumed` (csum.c not read)" | `ext2fs_write_new_inode` -> `ext2fs_write_inode_full` -> `ext2fs_inode_csum_set` runs only when `metadata_csum` is set at that moment, over the full `EXT2_INODE_SIZE` bytes, seed `fs->csum_seed`; `has_hi` true (extra_isize 32). csum.c:694-714. `traced`. |
| C5 | Section 8 I7 "`-I` forces `undo_file`" (read with a removed case: "tune2fs -I 256 -z <undo>") | `-I` **overwrites** `undo_file` with the empty string (`T:3311` `undo_file = default_undo_file`, unconditional), so a `-z <file>` given with `-I` is discarded and the undo file is the default one (`$E2FSPROGS_UNDO_DIR` or `/var/lib/e2fsprogs`, name `tune2fs-<basename of device>.e2undo`, silently none if the dir is `none`, empty or not writable): T:2969-3005. `-z` without `-I` is honoured (T:3315-3326, :2969-2982). The undo setup (and the `check_fsck_needed` before it) happens **before** the flex_bg refusal (T:3303-3326 vs :3705), so a refused `-I` on a flex_bg volume still leaves an undo file. `traced`. |
| C6 | Section 1 table row 6 (journal replay) | Add: replay is skipped when `mount_flags` has `EXT2_MF_BUSY` or `EXT2_MF_MOUNTED` (T:3361); then the `has_journal` clear refuses with RECOVER set unless `-f -f` (T:1206-1212). `NO_RECOVERY` is defined nowhere in the tree (grep over `*.c *.h *.in *.am *.ac *.sh`), so the warn-only variant (T:3348-3358) is not built. `traced`. |

## 1. Run-level additions

**Order of scalar edits in `main`** (each only if its flag was given; all `traced`, T:3381-3495): `-c`, `-C`, `-e`, `-g`, `-i`, `-m`, `-r`, `-s 1`, `-T`, `-u`, `-L`, `-M`, `-o`, `-O`, `-E` (and `clear_mmp`), journal (`-j`/`-J`), orphan file (`-E orphan_file_size` / `-O orphan_file`), `-Q`/quota, `-U`, `-I`, checksum rewrite, then `-E stride/stripe_width/mount_opts` (T:3743-3763, **after** the rewrite and only if nothing failed). A failing step `goto closefs` with `rc=1` -> `exit(1)` (T:3773-3778): **nothing already in memory is flushed** (no `ext2fs_close`); only I/O already issued directly (journal/orphan/MMP block writes, inode writes, block moves) stays on the device.
- Every option that edits the superblock only marks it dirty; `s_wtime` is set at flush (closefs.c:304); `s_state`, `s_lastcheck`, `s_mtime`, `s_mnt_count` are untouched unless the option below says so.
- `-f`: `f_flag++`; `-f` once sets `EXT2_FLAG_SKIP_MMP` at open (T:3236-3237); `f_flag >= 2` lifts the needs_recovery refusal for `^has_journal` (T:1207) and the orphan_present refusal for `^orphan_file` (T:1231); `-f` lets `remove_journal_device` commit even if the journal device is missing (T:296-297, :366-371); `clear_mmp` requires `-f` (T:3508-3514).
- Mounted/busy state (`mount_flags`) decides: replay skipped (T:3361); casefold on/off, metadata_csum on/off, uninit_bg on/off, dir_index off (with metadata_csum), 64bit, mmp, `^huge_file` rw, `^has_journal` rw refused (see section 2); quota and `-I` refused when `BUSY|MOUNTED` (T:3544, :3698). How `ext2fs_check_mount_point` classifies a loop-attached image file: `unobserved` (kernel/mtab state).
- Unknown/invalid `-O` token: `Invalid filesystem option set`, exit via `rc=1` (nothing flushed). A not-allowed token in the middle of a list: the earlier tokens were already applied **in memory**, then the run exits without flush (feature.c:343-397, T:1177-1195). `traced`.
- `-O none` / `-O clear`: zeroes all three feature words **without consulting the ok lists** (feature.c:353-359). `traced` (lead L1).

## 2. `-O` feature engine (`update_feature_set`, T:1157-1690)

`e2p_edit_feature2` applies tokens left to right on the in-memory superblock; names are case-insensitive, prefix `^` `-` clears, `+` sets; aliases: `uninit_groups` = `uninit_bg`, `extents` = `extent`, `fname_encoding` = `casefold`; `FEATURE_<C|I|R><n>` numeric names accepted (feature.c:29-125, :185-226, :321-400). After the edit the `FEATURE_ON/OFF` branches run **in source order**, not command order; a bit already in the wanted state triggers nothing.
After all branches: `request_fsck_afterwards` (clears `VALID_FS` in `s_state`, prints "Please run e2fsck -f") if sparse_super changed, huge_file cleared, filetype changed, resize_inode changed, or large_file cleared (T:1672-1682); `ext2fs_update_dynamic_rev` if rev 0 and any feature word nonzero (T:1667-1670; sets rev 1, first_ino 11, inode_size 128 only if rev was 0); `mark_super_dirty` only if a word changed.

| Feature | `-O name` (set) | `-O ^name` (clear) | Other writes / pointers |
|---|---|---|---|
| `has_journal` | not in the edit result: bit cleared again, `journal_size=-1` unless `-J size` given; journal built at T:3520 (section 6) | needs unmounted-or-ro; RECOVER set and `f_flag<2` refuses; frees journal (section 6) | T:1197-1221, :1350-1359 |
| `orphan_file` | requires `has_journal` bit in the post-edit sb (so `-O has_journal,orphan_file` in one command passes, the journal being built first at T:3520); `orphan_file_blocks = default` (section 7) | refuses mounted, and `orphan_present` without `-f -f`; truncates file, frees inode, clears `orphan_file` and `orphan_present` | T:1223-1271 |
| `sparse_super` | refused if `meta_bg` set; `request_fsck` | not in clear list | T:1273-1282, :1672 |
| `mmp` | refused mounted/ro; `ext2fs_mmp_init` (section 8); clears SUPER_ONLY | refused ro; reads bitmaps, frees MMP block, `s_mmp_block=0`, `s_mmp_update_interval=0` | T:1284-1348 |
| `dir_index` | `s_def_hash_version = HALF_MD4` **only if it was 0 (legacy)**; `s_hash_seed` = new random UUID **only if all-zero** | with `metadata_csum`: `check_fsck_needed`, refuse mounted (exit 1), `REWRITE_DIR_FL` (section 3). Without `metadata_csum`: bit only | T:1361-1384 |
| `flex_bg` | bit only; `s_log_groups_per_flex` and every table location untouched (no assignment in tune2fs.c) | refused unless `ext2fs_check_desc` passes with the non-flex rule (every group's bitmaps and inode table inside the group, no overlap): fails on any default multi-group flex volume; passes for one group | T:1386-1393; e2fsprogs:lib/ext2fs/check_desc.c:55-91 |
| `huge_file` | bit only | refused mounted-rw; `request_fsck` | T:1395-1405, :1675 |
| `metadata_csum` | section 3 | section 3 | T:1407-1491 |
| `uninit_bg` | section 4 | section 4 | T:1493-1520 |
| `64bit` | **bit is cleared again in memory**; `feature_64bit=1`; at close prints "run resize2fs -b" (and `request_fsck_afterwards` if not freshly checked); refused mounted | bit **set again**; prints "resize2fs -s"; refused mounted | T:1522-1546, :519-544, :3780-3781 |
| `quota`, `project` | existing trace | existing trace | |
| `encrypt` | `s_encrypt_algos[0]=1` (AES_256_XTS), `[1]=4` (AES_256_CTS); `[2],[3]` untouched; salt untouched | not in clear list | T:1599-1604; e2fsprogs:lib/ext2fs/ext2_fs.h:611,614 |
| `casefold` | section 9 | section 9 | T:1606-1631 |
| `metadata_csum_seed` | requires `metadata_csum` bit in the post-edit sb; `s_checksum_seed = fs->csum_seed`; warns if `/sys/fs/ext4/features/metadata_csum_seed` is unreadable | if `s_checksum_seed != crc32c(~0, s_uuid)`: refuse busy/mounted, `check_fsck_needed`, `REWRITE_ALL`; `s_checksum_seed` itself is **not** reset here | T:1633-1665 |
| `extent`, `ea_inode`, `largedir`, `verity`, `stable_inodes`, `fast_commit`, `read-only`, `large_file`, `dir_nlink`, `extra_isize`, `filetype` | bit only (filetype: + request_fsck; no dirent is rewritten) | `fast_commit`, `read-only`, `large_file` (+request_fsck), `dir_nlink`, `extra_isize`, `filetype` (+request_fsck) bit only; `extent`, `ea_inode`, `largedir`, `verity`, `stable_inodes` not clearable | no branch exists for these in :1197-1665; `extra_isize` does not assign `s_min_extra_isize`/`s_want_extra_isize` (grep: no such assignment in tune2fs.c) |
| `resize_inode` | not in ok list | bit cleared + request_fsck; `s_reserved_gdt_blocks` and inode 7 untouched | T:214-220, :1678 |

All of the above `traced`. What a kernel does with e.g. `flex_bg` set on a volume whose `s_log_groups_per_flex` is 0: `unobserved` (kernel, not read here).

## 3. `-O metadata_csum` / `-O ^metadata_csum` and the rewrite pass

**Guards (set):** `check_fsck_needed` (VALID_FS set, ERROR_FS clear, `s_lastcheck >= s_mtime`, else "Please run e2fsck -f", rc 1; T:468-480) -> a volume that was ever mounted since its last check is refused (`s_mtime` is set by the kernel at mount) unless `e2fsck -f` ran in between; mounted refused; prints (no refusal) if `extent` or `64bit` absent; `rewrite_checksums = REWRITE_ALL`; clears `uninit_bg` (gdt_csum) bit; if `uninit_bg` was off, `enable_uninit_bg` (every descriptor: `bg_itable_unused=0`, `bg_flags = INODE_ZEROED`, SUPER_ONLY cleared; section 4). T:1407-1445.
**Guards (clear):** same `check_fsck_needed`, mounted refused; `REWRITE_ALL`; `uninit_bg` is turned **on** unless the same `-O` list also names `^uninit_bg` (re-evaluated on a copy of the old words, T:1461-1469); if `uninit_bg` ends up off: `disable_uninit_bg(METADATA_CSUM)` (section 4); `s_checksum_seed = 0` and `metadata_csum_seed` cleared. T:1447-1491.
**Interactions:** `-O metadata_csum` with `-I`: `rewrite_checksums` set before `-I`, `fs->flags |= IGNORE_CSUM_ERRORS` around `resize_inode` (T:3717-3722). With `-U` (no csum_seed): `REWRITE_ALL` too (T:3571-3580).

**`rewrite_metadata_checksums` (T:969-995)**, in order, all `traced`:
1. `IGNORE_CSUM_ERRORS` on; `ext2fs_init_csum_seed`: seed = `s_checksum_seed` if `metadata_csum_seed` else crc32c(~0, `s_uuid`) if `metadata_csum` or `ea_inode` (csum.c:33-41).
2. every group descriptor: `ext2fs_group_desc_csum_set` (crc32c low 16 bits when `metadata_csum`; crc16 when only `uninit_bg`; **nothing** if neither feature, csum.c:716-804).
3. `ext2fs_read_bitmaps`; `rewrite_inodes(fs, flags)`; then `mark_ib_dirty` and `mark_bb_dirty` (bitmaps and their checksums are written at close, checksums land in the descriptors: `bg_block_bitmap_csum_lo/hi`, `bg_inode_bitmap_csum_lo/hi`).
4. `ext2fs_mmp_update2(fs, 1)`: rewrites the MMP block (with `mmp_checksum` if the feature is on, csum.c:62-73) when `mmp` is set and not SKIP_MMP.
5. SUPER_ONLY cleared; `s_checksum_type = 1` (crc32c) if `metadata_csum` else 0; super dirty. The superblock `s_checksum` (0x3FC) is computed at flush when `metadata_csum` is on; when it was just **cleared** the old `s_checksum` bytes stay in the written superblock (csum.c:110-127 returns early).
**`rewrite_inodes`** (T:931-967): returns immediately if `s_creator_os == EXT2_OS_HURD` (no inode rewritten, descriptors/bitmaps/superblock still are). With `ea_inode`: pass 1 rewrites EA inodes (recomputes `ea_inode_hash` = crc32c(seed, value) and stores it via `ext2fs_set_ea_inode_hash`), pass 2 the rest. Per inode (`rewrite_one_inode`, T:831-879):
- inode whose bitmap bit is clear: untouched if already all zero, else **zeroed** (`inode_size` bytes) and written;
- `ext2fs_write_inode_full(... inode_size)` -> inode checksum set only if `metadata_csum` (csum.c:694-714); **clearing** the feature leaves the old `i_checksum_lo/hi` bytes in place;
- in-inode xattr entry hashes updated only for entries with `e_value_inum`; EA block likewise rehashed and rewritten via `ext2fs_write_ext_attr3` (block csum set only if `metadata_csum`; cleared feature leaves the old `h_checksum`);
- `ext2fs_fix_extents_checksums`: returns at once unless `metadata_csum` is on (extent.c:1775-1777): after **clearing**, extent-block tails (`et_checksum`) keep old bytes; after **setting**, only blocks whose checksum reads as invalid are rewritten (`update_path`, extent.c:1801-1803);
- directories with valid blocks (`rewrite_directory`, T:698-728): `BLOCK_FLAG_DATA_ONLY` iterate, per block `rewrite_dir_block` (T:557-696):

| Block, with `metadata_csum` on at rewrite | Action |
|---|---|
| leaf, last dirent is `inode 0 && rec_len == 12` | tail name_len set to `0xDE00` (`EXT2_DIR_NAME_LEN_CSUM`); checksum written |
| leaf, last dirent live, `rec_len <= 8 + roundup4(name_len) + 12` (strictly more than the 12 tail bytes plus the entry is needed) | block **not written**; `request_dir_fsck_afterwards`: clears VALID_FS, prints "run e2fsck -fD" (once) |
| leaf with room | last dirent `rec_len -= 12`, tail dirent initialised, checksum written |
| htree node with `count == limit` | block **not written**; same fsck request |
| htree node otherwise | `limit` set to `(bs - (dcl_offset + 8)) / 8` (one `dx_entry` less), checksum written. `dcl_offset` is 32 for the dx_root, 8 for a dx_node: limit before = `(bs-32)/8` (1 KiB: 124, 4 KiB: 508) / `(bs-8)/8` (1 KiB: 127, 4 KiB: 511) |

| Block, with `metadata_csum` off at rewrite | Action |
|---|---|
| leaf, last dirent is an unused 12-byte entry with a penultimate entry | penultimate `rec_len += 12` (the 12 tail bytes, incl. the old checksum, stay inside the slack); block written |
| htree node | `limit` raised to `(bs - dcl_offset)/8` if different; block written; the old dx_tail bytes stay beyond `count` |
| `dir_index` also off (`clear_htree`) | htree nodes are treated as leaves (tail added/removed as above) and after the iterate `EXT2_INDEX_FL` is cleared on the inode and the inode written (T:720-725); dx_root's `.`/`..` entries keep their `rec_len` minus 12 (with csum) |

Not rewritten by any path: orphan file blocks (no reference to the orphan inode in tune2fs.c outside section 7's creation), the journal superblock and journal blocks, quota file contents (no checksums), inline-data directories (no valid blocks), symlink/regular data. So after `-O metadata_csum` an existing orphan file keeps `ob_checksum` as it was (0 if made without the feature) and after `-U` / `^metadata_csum_seed` it keeps checksums made with the old seed. `traced` by absence over T:831-879, :969-995 and e2fsprogs:lib/ext2fs/orphan.c (checksum code only in create and the `_csum_set/_verify` helpers).
**Same-run ordering trap** (`traced`): the orphan file (T:3525) and quota files are created **before** the rewrite pass; `fs->csum_seed` is only initialised at open (openfs.c:389) and in `rewrite_metadata_checksums`. In `tune2fs -O metadata_csum,orphan_file` (neither on disk before) the orphan blocks are checksummed with `fs->csum_seed == 0` (struct zeroed at openfs.c:145), and in `-O metadata_csum,metadata_csum_seed` T:1643 stores that 0 into `s_checksum_seed`, after which `init_csum_seed` yields 0 for every checksum. Run them as separate commands to get a normal seed. Result on disk: `unobserved` (not run).

## 4. `-O uninit_bg` / `-O ^uninit_bg` (EXT4-VAL-GROUP-001, a removed case)

- Set (T:1493-1506): refused mounted; if `metadata_csum` is on the bit is cleared again (no-op); else `enable_uninit_bg` (T:997-1009): per group `bg_itable_unused = 0`, `bg_flags = EXT2_BG_INODE_ZEROED` (BLOCK_UNINIT and INODE_UNINIT cleared), crc16 descriptor checksum set (feature already on), SUPER_ONLY cleared. Bitmaps are not touched (not read).
- Clear (T:1508-1520, :1083-1143): refused mounted. `disable_uninit_bg(GDT_CSUM)`: temporarily sets the csum bit only to make `ext2fs_read_bitmaps` initialise BLOCK_UNINIT groups, then clears it again; marks both bitmaps dirty; `zero_empty_inodes` (every inode whose bitmap bit is clear is overwritten with zeros, full inode size); for every group marks its block bitmap, inode bitmap and superblock/descriptor backup blocks used in the in-memory block bitmap; `bg_itable_unused = 0`, `bg_flags = 0`; `ext2fs_group_desc_csum_set` then **does nothing** (no csum feature any more, csum.c:796-804), so `bg_checksum` keeps its previous crc16 value; SUPER_ONLY cleared; super dirty. Bitmaps are written at close. For `^metadata_csum` the same function runs with `METADATA_CSUM` and **skips** `zero_empty_inodes` (T:1104).
- The records' route "mke2fs ^uninit_bg" then tune2fs clear is a no-op (bit already clear). `traced`.

## 5. Journal: `-j`, `-J`, `-O has_journal`, `-O ^has_journal` (EXT4-VAL-JOURNAL-002/009/011/051/052/1081/2000/2400/2403/311/312/6150/6151/6157/6180/970/974/978, CONVERT-020/023/956)

**Path (add).** `parse_journal_opts` (misc/util.c:162-245) -> globals `journal_size`, `journal_fc_size`, `journal_flags`, `journal_device`, `journal_location_string` -> `add_journal` (T:1695-1777, called at T:3520 only `if (journal_size || journal_device)`) -> `figure_journal_size` (util.c:267-306) -> `ext2fs_add_journal_inode3` / `ext2fs_add_journal_device` (e2fsprogs:lib/ext2fs/mkjournal.c:493-603, :427-486) -> `write_journal_inode` (mkjournal.c:277-350) / `ext2fs_create_journal_superblock2` (:46-84).

**Guards / quirks.**
| Condition | Effect | Pointer |
|---|---|---|
| `-J` given without `-j`, `-O has_journal` or `size=`/`device=` (e.g. only `-J v1_superblock` or `-J fast_commit_size=..` or `location=..`) | `journal_size` stays 0: **no journal is created, no error**; the run only reopens RW (T:2101-2104, T:3520) | `traced` |
| `-j` or `-O has_journal` | `journal_size = -1` (default size) unless `-J size=` set it; FEATURE_ON clears the bit in memory so `add_journal` does not see "already has a journal" | T:2096-2100, :1350-1359 |
| journal feature already set | `-j` / `-J` prints "The filesystem already has a journal.", rc 1 (nothing flushed); `-O has_journal` on a volume that has it is a FEATURE_ON no-op (exit 0) | T:1702-1705 |
| `parse_journal_opts` token other than `device`, `size`, `fast_commit_size`, `location`, `v1_superblock`, or a missing/garbled value | usage text, `exit(1)` before the fs is opened | util.c:192-243 |
| `-J size=N` (MiB) | blocks = `N*1024 / (bs/1024)`; total (journal + fc) must be 1024..10240000 blocks else message and `exit(1)`; also `<= free_blocks/2` else exit 1 | util.c:247-304; kernel-jbd.h:60-61 |
| filesystem under 2048 blocks | `ext2fs_default_journal_size` < 0 -> `EXT2_ET_JOURNAL_TOO_SMALL`: `figure_journal_size` prints "Filesystem too small for a journal" and returns **before applying a requested `size=`** (util.c:272-276) with `jparams` zeroed; `ext2fs_create_journal_superblock2` then fails (`num_journal_blocks < 1024`): rc 1. An explicit `-J size=` cannot rescue it | mkjournal.c:359-415, :53-54 |
| default size (no `size=`) | table below; with `fast_commit` in the post-edit sb: `num_fc_blocks = num_journal_blocks / 64` | mkjournal.c:359-415, ext2fs.h:246 |
| `-J size=` with `fast_commit` on and `fast_commit_size=` absent | fc blocks stay the default (`journal/64`) | util.c:285-290 |
| `-J size=` and `fast_commit` **off** | `num_fc_blocks = 0`; `fast_commit_size=` is ignored | util.c:289-290 |
| `-J fast_commit_size=K` with `fast_commit` on | fc blocks = `K*1024/bs`; journal blocks stay default unless `size=` also given | util.c:253-256, :285-288 |
| `-J location=` | `journal_location = parse_num_blocks2(str, s_log_block_size)` (suffix K/M/G/T/s, plain number = blocks); goal block of the allocation | T:1745-1748; parse_num.c:17-55 |
| `-J v1_superblock` | `EXT2_MKJOURNAL_V1_SUPER`: journal superblock `h_blocktype = 3` (V1) instead of 4 (V2); everything else identical (`s_nr_users` still 1, `s_uuid` still copied) | util.c:224-226; mkjournal.c:62-65 |
| `-J device=` | `get_devname` must resolve; `check_plausibility(..., CHECK_BLOCK_DEV)`: not a block device -> `proceed_question(-1)` (prompt; EOF/non-`y` exits 1); `check_mount`; then `ext2fs_add_journal_device`, which **requires `S_ISBLK`** (`EXT2_ET_JOURNAL_NOT_BLOCK`) so a regular image file cannot be the device | T:1706-1738; mkjournal.c:437-441 |
| journal device superblock | must be V2 magic `0xC03B3998`, block type 4, `s_blocksize == fs blocksize` (else `EXT2_ET_UNEXPECTED_BLOCK_SIZE`); `s_nr_users > 48` -> `EXT2_ET_CORRUPT_JOURNAL_SB` | mkjournal.c:450-461 |
| journal device user table | adds the fs `s_uuid` to `s_users[nr_users*16]` unless already listed; `s_nr_users++`; **the 49th user** (`nr_users == 48` passes the check): `&jsb->s_users[48*16]` is `buf+1024`, one past the 1024-byte stack buffer (`SUPERBLOCK_SIZE`, `sizeof(journal_superblock_t)` = 0x400), the write overflows the buffer and the device write (`-SUPERBLOCK_SIZE`) stores `s_nr_users = 49` but **no 49th UUID**. Result on device `unobserved` (undefined behaviour); arithmetic `traced` | mkjournal.c:459-476; kernel-jbd.h:178-233 |
| fs side after device add | `s_journal_inum = 0`, `s_journal_dev = st_rdev`, `s_journal_uuid = jsb->s_uuid`, `s_jnl_blocks[]` zeroed, `has_journal` set; `s_jnl_backup_type` untouched; `s_overhead_clusters` untouched | mkjournal.c:478-485 |
| mounted fs | `/.journal` file created through POSIX, `IMMUTABLE|NODUMP` set, `s_jnl_blocks` zeroed, `s_journal_inum` = that file's inode number; `s_jnl_backup_type` untouched (EXT4-VAL-JOURNAL-042); SUPER_ONLY stays set | mkjournal.c:510-578; T:1767-1768 |

Default size by block count (`ext2fs_default_journal_size`): <2048 error; <32768: 1024; <262144: 4096; <524288: 8192; <4194304: 16384; <8388608: 32768; <16777216: 65536; <33554432: 131072; else 262144 journal blocks (fc extra = /64 when `fast_commit`). `traced`.

**Writes (internal journal, unmounted), `traced` unless marked.** In `write_journal_inode`: `ext2fs_read_bitmaps`; inode 8 read, `i_blocks > 0` -> `EEXIST` (rc 1); goal = `-J location` or the midpoint (below); `EXT4_EXTENTS_FL` iff `extent` feature on now; `i_mode = 0100600`, `i_links_count = 1`, `i_mtime`/`i_ctime` = now, `i_size = bs * (nj + nfc)` via `ext2fs_inode_size_set` (a size >= 2 GiB sets `large_file` in the superblock, blknum.c:577-584; the 2 GiB journals of EXT4-VAL-JOURNAL-025/312 do); `ext2fs_fallocate(FORCE_INIT | ZERO_BLOCKS)` (journal area is zero-filled, not lazy: `journal_flags` never has `LAZYINIT` in tune2fs); `ext2fs_write_new_inode` (atime = now, `i_extra_isize` 32, `i_crtime` = now on 256-byte inodes, mkjournal.c:330, inode.c:1038-1074); the journal superblock goes to logical block 0; `s_jnl_blocks[0..14] = i_block`, `[15] = i_size_high`, `[16] = i_size`, `s_jnl_backup_type = 1`; `s_journal_inum = 8`, `s_journal_dev = 0`, `s_journal_uuid = 0`, `has_journal` set. Then (tune2fs.c:1758-1768): `s_overhead_clusters += NUM_B2C(nj+nfc)`, SUPER_ONLY cleared (descriptors, bitmaps written at close).
- Midpoint goal (`get_midpoint_journal_block`): group of block `(blocks - first_data_block)/2`; with `s_log_groups_per_flex != 0` and that group `> 1<<log_flex` it moves to the flex-group start and skips groups with 0 free blocks; else window `[group-1, group+1]`; the group with the **most free blocks** (strict `>`, ties keep the lowest) gives the goal = its first block. mkjournal.c:248-272. Extents path: `extent_fallocate` fills from the goal. **Block-mapped path** (no `extent`): `ext2fs_fallocate` ignores `goal` and allocates logical blocks one by one with `ext2fs_bmap2(BMAP_ALLOC)` (fallocate.c:843-870) so the journal lands where `bmap` puts block 0 of inode 8 (first free block from the group-0 goal, existing trace section 6) with indirect/double-indirect blocks interleaved, not at the midpoint. Physical block numbers `unobserved`.
- Journal superblock (block 0 of the journal), all big-endian: magic `0xC03B3998`, `h_blocktype` 4 (3 with `v1_superblock`), `s_blocksize = bs`, `s_maxlen = nj + nfc`, `s_first = 1`, `s_sequence = 1`, `s_start = 0`, `s_nr_users = 1`, `s_num_fc_blks = nfc`, `s_uuid = fs s_uuid`, `s_users[0]` **not written** (zero), no `s_feature_*` bits, `s_checksum_type = 0`: **tune2fs never makes a journal with checksum v2/v3 or 64bit journal flags, even on a `metadata_csum` volume** (mkjournal.c:46-84). The remaining block bytes and all other journal blocks are zero.

**Remove (`-O ^has_journal`, T:404-449, :285-380).**
- Internal (`s_journal_inum != 0`): inode read (128 bytes only); if inode number is 8: bitmaps read, every block of the inode (data and extent/indirect tree blocks, `BLOCK_FLAG_READ_ONLY`) unmarked in the block bitmap, `bg_free_blocks_count++`, descriptor checksum set, `s_free_blocks_count += cluster ratio` per block; `s_overhead_clusters -= NUM_B2C(i_size/bs)` (u32: wraps if the field was smaller); the inode's first 128 bytes zeroed and written (bytes 128..255 of a 256-byte record keep `i_extra_isize`, `i_crtime`...); `mark_bb_dirty`, SUPER_ONLY cleared. For any other journal inode number (a visible `.journal` file) only `EXT2_IMMUTABLE_FL` is cleared and the blocks are **not** freed. Then `s_journal_inum = 0`, `s_jnl_blocks` zeroed. `s_jnl_backup_type`, `s_journal_uuid`, and the **journal data blocks' contents** are untouched; `fast_commit` and `orphan_file` features stay set (no code references them in :1197-1221).
- External (`s_journal_dev != 0`): finds the device by UUID (`blkid`) or `s_journal_dev`; if found and the fs UUID is in `s_users` it is removed and the journal superblock rewritten; if not found without `-f`: "Cannot locate journal device. It was NOT removed", rc 1; with `-f` or after success `s_journal_dev = 0`, `s_jnl_blocks` zeroed, `s_journal_uuid` cleared.
- With `-f -f` the RECOVER refusal is skipped but RECOVER stays set in `s_feature_incompat` on the primary superblock; backups never carry it (closefs.c:327-328, :427-429). On an unmounted, non-busy image tune2fs has already replayed (section 1, C6), so this state is reachable only with the volume mounted read-only (`unobserved`).

## 6. Orphan file: `-O orphan_file`, `^orphan_file`, `-E orphan_file_size` (EXT4-ORPHAN-014/015/017/021/930/931/941/945/949/983/2500/2502, SB-7100/7101)

**Path.** FEATURE_ON (T:1258-1271) sets `orphan_file_blocks = ext2fs_default_orphan_file_blocks(fs)`; `-E orphan_file_size=` (T:2429-2443, runs after `-O`) overwrites it; at T:3525-3542: `ext2fs_read_bitmaps` then `ext2fs_create_orphan_file(fs, blocks)` (e2fsprogs:lib/ext2fs/orphan.c:122-217). **`orphan_file_blocks != 0` is the only trigger**: `-E orphan_file_size=N` alone (no `-O`) also runs it, on a volume that already has the file (the file is truncated and re-made, below) or has none (a new one is made and the feature set, without any `has_journal` check). `traced`.
**Defaults / size.**
- `-E orphan_file_size=` value: `parse_num_blocks2(arg, s_log_block_size)` (plain number = blocks; K/M/G/T = bytes, shifted by `log_block_size`; bad suffix or trailing text -> 0 -> "Invalid size", `r_usage`, exit 1), must be >= 1.
- Default (`ext2fs_default_orphan_file_blocks`, orphan.c:224-234): `blocks_count < 131072` -> **32**; `blocks_count < 2097152` -> `blocks_count / blocksize`; otherwise the initial value. The initial value is `EXT4_DEFAULT_ORPHAN_FILE_SIZE / blocksize` with `#define EXT4_DEFAULT_ORPHAN_FILE_SIZE 2 << 20` (ext2fs.h:1823), **unparenthesised**: it expands to `2 << (20 / blocksize)` = `2 << 0` = **2 blocks** for any block size > 20. Result rounded up to a multiple of the cluster ratio. So for volumes of 2097152 blocks or more the default orphan file is 2 blocks (16 on bigalloc with 16-block clusters). `traced` (the arithmetic); `EXT4-ORPHAN-014` (bigalloc) default = `(blks + mask) & ~mask`.
- Clamp (orphan.c:167-168): `if (num_blocks * blocksize > 8 << 20) num_blocks = EXT4_MAX_ORPHAN_FILE_SIZE / blocksize`, with `#define EXT4_MAX_ORPHAN_FILE_SIZE 8 << 20` (ext2fs.h:1822), expanding to `8 << (20 / blocksize)` = **8 blocks**. The comparison itself is right (`> 8 MiB`), so any request over 8 MiB (4 KiB blocks: more than 2048 blocks; `-E orphan_file_size=16M`) yields **8 blocks**, not 8 MiB. A request of exactly 8 MiB is kept. `num_blocks * blocksize` is a `blk_t` (u32) times `int`: wraps at 4 GiB (at 4 KiB blocks, 1048576 blocks multiplies to 0 and is not clamped); `unobserved` what the allocator then does.
- Block count passed as `blk_t` (u32): `orphan_file_blocks` (s64) is truncated.
**Writes (create).** Inode: existing `s_orphan_file_inum` (re-used; if its `i_size != 0` first `ext2fs_truncate_orphan_file`, orphan.c:18-43: punch all blocks, zero first 128 bytes of the inode, **clear `orphan_file` and `orphan_present`**, SUPER_ONLY cleared; entries in the old file are dropped without being processed) or `ext2fs_new_inode(fs, ROOT_INO)` + `inode_alloc_stats2(+1)` (lowest free inode >= `s_first_ino`, existing trace P4). Fresh `struct ext2_inode` (128 bytes zero, `i_generation` 0); `EXTENTS_FL` iff `extent` on (written before blocks are added). Blocks: `ext2fs_block_iterate3(BLOCK_FLAG_APPEND)` with `mkorphan_proc`: each block `ext2fs_new_block2(goal = previous block)` (goal 0 for the first -> first free block from `s_first_data_block`), contiguous within a cluster, `ext2fs_block_alloc_stats2(+1)`, content written immediately: zeros except the tail: `ob_magic = 0x0B10CA04` at byte `bs-8`, `ob_checksum` at `bs-4` = crc32c over (`fs->csum_seed`, ino, `i_generation` (0), block number as le64, first `(bs-8)` bytes) **only if `metadata_csum` is on now**, else 0 (orphan.c:45-62, :75-120). Then the inode is re-read, `i_blocks` reset to only the blocks `mkorphan_proc` allocated (extent-tree/indirect blocks the iterator added are not counted), `i_atime/ctime/mtime = now`, `i_links_count = 1`, `i_mode = 0100600`, `i_size = bs * num_blocks`, `ext2fs_write_new_inode` (extra_isize 32, crtime), `s_orphan_file_inum = ino`, `orphan_file` set, SUPER_ONLY cleared. Inodes per block `(bs-8)/4` (254 at 1 KiB, 1022 at 4 KiB).
**Clear.** T:1223-1256: refused mounted; `orphan_present` set without `-f -f` refused; `ext2fs_read_bitmaps`; `ext2fs_truncate_orphan_file`; `s_orphan_file_inum = 0`; `ext2fs_inode_alloc_stats2(ino, -1)`; both features cleared. Inode extra bytes (128..) keep old content. `s_last_orphan` untouched.
`-O ^has_journal` does not touch the orphan file (section 5): the result is `orphan_file` without `has_journal` (EXT4-ORPHAN-014). `traced`.
`-O metadata_csum` / `-U` do not rewrite orphan blocks (section 3): EXT4-ORPHAN-014 leaves `ob_checksum` = whatever it was (0). `traced`.

## 7. `-O mmp`, `-O ^mmp`, `-E mmp_update_interval`, `-E clear_mmp` (a removed case, 4004)

- Set (T:1284-1310): refused if `MOUNTED` or `READONLY`; `ext2fs_mmp_init` (e2fsprogs:lib/ext2fs/mmp.c:253-287): `s_mmp_update_interval` 0 -> 5 (`EXT4_MMP_UPDATE_INTERVAL`), > 300 -> `EXT2_ET_INVALID_ARGUMENT` (exit 1); block from `ext2fs_alloc_block2(goal 0)` = first free block from `s_first_data_block`, zeroed, bit set; `s_mmp_block` = it; `ext2fs_mmp_reset` writes a 1024-byte `mmp_struct` (`-sizeof`): `mmp_magic 0x004D4D50`, `mmp_seq 0xFF4D4D50` (CLEAN), `mmp_time` = write time (nonzero), `mmp_nodename` = `gethostname`, `mmp_bdevname` = device path as given, `mmp_check_interval = max(s_mmp_update_interval, 5)`, `mmp_checksum` only if `metadata_csum` is on at that moment (csum.c:62-73; so with `-O metadata_csum,mmp` in one command: seed-0 caveat of section 3). SUPER_ONLY cleared. The block number, hostname and time are `unobserved` (runtime).
- `-E mmp_update_interval=N` (runs after `-O`): sets the superblock field only (0 -> 5; > 300 error); it does **not** rewrite the MMP block, so in `-O mmp -E mmp_update_interval=30` the block's `mmp_check_interval` is 5 and the superblock says 30. `traced`.
- Clear (T:1312-1348): refused ro; reads bitmaps; `ext2fs_mmp_read` must succeed or the block is **not freed** (message, `goto mmp_error`) but `s_mmp_block = 0`, `s_mmp_update_interval = 0` are set anyway; on success `ext2fs_block_alloc_stats2(s_mmp_block, -1)` and SUPER_ONLY cleared. The MMP block's bytes are not erased.
- Opening an MMP volume read-write runs `ext2fs_mmp_start` unless `-f`/read-only; `-f` = `SKIP_MMP` (T:3236-3237). `-E clear_mmp -f`: `ext2fs_mmp_clear` rewrites the block (reset) then exits at `closefs` without touching the superblock (T:3516-3519).

## 8. `-O casefold` and `-E encoding`, `encoding_flags` (EXT4-VAL-CASEFOLD-001/002, SB-3100)

- `-O casefold` (T:1606-1615): refused mounted; `s_encoding = 1` (`EXT4_ENC_UTF8_12_1`), `s_encoding_flags = e2p_get_encoding_flags(1)` = 0; `enabling_casefold = 1`. No check on `dir_index`, `encrypt` or inode size.
- `-O ^casefold` (T:1617-1631): refused mounted; scans **all** inodes, refuses (rc 1) if any has `EXT4_CASEFOLD_FL`; else `s_encoding = 0`, `s_encoding_flags = 0` (so the two fields are cleared, unlike a debugfs bit clear).
- `-E encoding=<name>` (T:2396-2422, :2448-2462): names accepted: `utf8-12.1`, `utf8` only (encoding.c:30-41); refused mounted; "Cannot alter existing encoding" (`r_usage`, whole `-E` fails, exit 1) if `casefold` is already on and this run did not enable it; otherwise sets `s_encoding`, resets `s_encoding_flags` to the default (0), **sets the `casefold` feature itself** (T:2461) and marks dirty. So `-E encoding=utf8` alone enables casefold.
- `-E encoding_flags=<f>` (T:2423-2428, :2452-2467): only parsed after an `encoding=` in the same `-E` string; without it: "An encoding must be explicitly specified when passing encoding-flags", exit 1. Flag parse (`e2p_str2encoding_flags`, encoding.c:87-118): split at `-`, token `strict` sets bit 0 (`EXT4_ENC_STRICT_MODE_FL`), `nostrict` clears it, anything else error. `-O casefold -E encoding_flags=strict` (no `encoding=`) is therefore refused; the working forms are `-E encoding=utf8,encoding_flags=strict` (casefold off before) or `-O casefold -E encoding=utf8,encoding_flags=strict`. On an existing casefold volume tune2fs cannot change `s_encoding_flags` at all.
- Hurd: no check in these branches (rewrite pass only skips inodes, section 3). `traced`.

## 9. `-E` options, `-o`, and scalar superblock options (EXT4-SB-025/022/023/030/031/033/035/036/038/040/046/048/060/062/064/065/067/068/069/094/096/1145/4000, STATE-005/011)

| Option | Write | Guards / clamps | Pointer |
|---|---|---|---|
| `-c N` | `s_max_mnt_count` (s16, 0xFFFF = -1 means disabled) | `0` -> **-1**; `random` -> `20 + random() % 20` (20..39); `|N| > 16000` or text -> usage exit | T:1992-2009, :3381-3389 |
| `-C N` | `s_mnt_count` | `> 16000` usage exit | T:2010-2020, :3390-3394 |
| `-e continue|remount-ro|panic` | `s_errors` = 1 / 2 / 3 | other -> usage exit | T:2021-2036, :3395-3399 |
| `-i N[d|m|w|s]` | `s_checkinterval` seconds (`d` default x86400, `m` x30 days, `w` x7 days) | value `>= 2^32` -> error rc 1; bad suffix usage exit | T:2064-2095, :3409-3421 |
| `-m P` / `-r N` | `s_r_blocks_count` (+ `_hi` only if `64bit` on); `-m`: `P*blocks/100.0` truncated | `-m` outside 0..50 usage exit; `-r > blocks/2` rc 1 | T:3422-3442; blknum.c:147-152 |
| `-u`, `-g` | `s_def_resuid`, `s_def_resgid` (**16-bit fields**, id truncated; no `_hi` is written) | non-number resolved through passwd/group | T:2176-2195, :3400-3408, :3474-3478 |
| `-T <time>` | `s_lastcheck` low 32 bits + `s_lastcheck_hi` low 2 bits (`EXT4_EPOCH_MASK`) of the time | `now` or `YYYYMMDD[HHMMSS]` through `strptime`/`mktime` (host time zone); unparsable -> usage exit | T:1949-1977, :3468-3473; ext2fs.h:635-656 |
| `-L`, `-M` | `memset` then `strncpy` of 16 / 64 bytes: exactly-full values have **no NUL**; longer values truncated with a warning (label only); mounted volumes use `FS_IOC_SETFSLABEL` first | `-L` on a mounted ext volume is attempted through the ioctl before the file is opened | T:3111-3172, :3479-3493 |
| `-o [^]opt,...` | `s_default_mount_opts` (0x100) via `e2p_edit_mntopts(.., ~0)`: names `debug 0x1, bsdgroups 0x2, user_xattr 0x4, acl 0x8, uid16 0x10, journal_data 0x20, journal_data_ordered 0x40, journal_data_writeback 0x60, nobarrier 0x100, block_validity 0x200, discard 0x400, nodelalloc 0x800`; any jmode token first clears bits 0x60; `MNTOPT_<x><n>` numeric form reads the number from the **ninth character** (index 8), so `MNTOPT_x12` = bit 12 and `MNTOPT_12` = bit 2 | unknown name: "Invalid mount option set", rc 1, nothing flushed; `-o` twice usage exit | T:454-466; mntopts.c:27-82, :103-150 |
| `-s 1` | sets `sparse_super`, clears VALID_FS | refused with `meta_bg`; `-s 0` rc 1; other values ignored | T:3443-3467 |
| `-E force_fsck` | `s_state |= ERROR_FS` (0x2) | | T:2325-2328 |
| `-E test_fs` / `^test_fs` | `s_flags |= / &= ~ 0x4` | | T:2329-2336 |
| `-E stride=N`, `stripe_width=N` | `s_raid_stride` (u16), `s_raid_stripe_width` (u32), written **after** the checksum rewrite; no relation checked to the layout | non-number: `r_usage` | T:2337-2365, :3745-3754 |
| `-E hash_alg=X` | `s_def_hash_version` (u8): `legacy` 0, `half_md4` 1, `tea` 2, or `HASHALG_n` 0..255 any value (unknown values accepted); `s_hash_seed` and `s_flags` signedness bits untouched; existing htree roots keep their `hash_version` | unknown name: usage exit | T:2366-2384; hashstr.c:26-71 |
| `-E mount_opts=S` | `s_mount_opts` (0x200, 64 bytes) = S NUL-padded, byte 63 forced 0, written after the rewrite | `strlen(S) >= 64`: message, **ignored silently, exit 0**; max 63 chars | T:2385-2395, :3755-3763 |
| `-U <uuid|clear|null|random|time>` | `s_uuid`; refused with `stable_inodes` (**exit(1) directly**); needs `check_fsck_needed` + `REWRITE_ALL` when `metadata_csum` or `ea_inode` is on without `metadata_csum_seed`; mounted + `metadata_csum` without seed refused; if group checksums verified before, they are recomputed and SUPER_ONLY cleared; with `metadata_csum_seed` only the superblock changes (seed stays); the journal `s_users` entry on an external journal device is updated by UUID | bad uuid string rc 1 | T:3556-3695 |
| `-l` | prints; no write | | T:3743 |

`-E` unknown token: `r_usage`, the long usage text, **exit 1 before any later token or flush** (earlier tokens that only marked memory are lost). `traced`.

## 10. `-I` additions to section 8 of the existing trace

**Write order of one run** (what an interrupted `-I` can leave; a removed case, CONVERT-958, 3351), `traced`:
1. undo file opened (T:3314-3326); fs reopened through the undo io manager.
2. `resize_inode`: `ext2fs_update_dynamic_rev`; read both bitmaps; `s_state &= ~VALID_FS` (memory only); `get_move_bitmaps` (memory): for each group the blocks `[itable + old_blocks, itable + new_blocks)`; used ones go to the move set (a bad block there -> ENOSPC), free ones are marked used in `fs->block_map`.
3. `move_block` (T:2572-2641): ascending block order; for each moved block read old, `ext2fs_new_block2(goal)` (goal = previous new block, or the group's first block for a bitmap), copy to the new block **immediately** (first device writes); a bitmap block must stay inside its group (ENOSPC otherwise).
4. `inode_scan_and_fix` (T:2682-2751): for every inode with `i_links_count != 0` (inodes with link count 0 are skipped, their blocks are not translated): EA block pointer patched and the inode written with `ext2fs_write_inode` (128 bytes, old layout); data blocks patched by `block_iterate3` (`BLOCK_CHANGED` rewrites the inode / indirect block).
5. `group_desc_scan_and_fix` (memory): bitmap locations patched.
6. `expand_inode_table` (T:2783-2857): group by group read the old table, write the new one (`new_blocks` blocks) over the same start: this overwrites the copied-away blocks; only then (T:2844-2847) `inode_blocks_per_group`, `s_inode_size` change in memory and the inode cache is dropped.
7. `ext2fs_calculate_summary_stats(fs, 1)` (initialize.c:598-690): recomputes `bg_free_blocks_count` of **every group** and `s_free_blocks_count` from the in-memory bitmap, and `s_free_inodes_count`; with `super_only=1` it does **not** touch `bg_free_inodes_count`, `bg_itable_unused` or BLOCK/INODE_UNINIT flags. `s_state |= VALID_FS`; super and block bitmap dirty.
8. `rewrite_metadata_checksums(REWRITE_ALL)` (section 3): every inode rewritten at the new size, even without `metadata_csum`; unused non-zero slots zeroed.
9. close: bitmaps, descriptors (+backups per C1), primary superblock.
A kill before step 6 leaves old-size tables with relocated data and patched pointers, bitmaps/descriptors/superblock old (VALID_FS on disk is the **old** value: the in-memory clear is never flushed); a kill during step 6 leaves groups `< k` at the new stride under the old `s_inode_size`; a kill in 8 leaves new tables, old superblock; a failure return (`rc != 0`) exits without close. The undo file (when it exists, C5) lets `e2undo` restore. Which writes exist in which order inside steps 3-4 depends on volume content: `unobserved`.

## 11. Mounted/needs-recovery matrix for the new options

| Run | Unmounted, RECOVER clear | Unmounted, RECOVER set | Mounted rw | Mounted ro |
|---|---|---|---|---|
| any RW run | proceeds | **journal replayed first** (`ext2fs_run_ext3_journal`; failure rc 1, "Please run e2fsck -fy"), then proceeds, MASTER_SB_ONLY on (C1) | no replay; per-option refusals | no replay |
| `^has_journal` | proceeds | proceeds after replay | refused | refused with RECOVER unless `-f -f` |
| `metadata_csum`, `^metadata_csum`, casefold, uninit_bg, 64bit, mmp set, dir_index clear (csum) | proceeds | after replay | refused | mmp refused; others refused if `MOUNTED` |
| `-j`/`-J` | proceeds | after replay | file-based journal (`/.journal`) | `unobserved` |
`traced` for the conditions; the mount classification itself `unobserved`.

## 12. Base layouts left by tune2fs

tune2fs edits in place. Every layout below is **the mke2fs layout of the base volume** (file length, group count, table positions, which blocks `lost+found`/root use) plus the deltas listed. mke2fs-side values are `unobserved` here (mke2fs unit); named inputs are `R` = `s_reserved_gdt_blocks` (sb 0xCE), `ipg` = `s_inodes_per_group`, `itb` = inode table blocks per group = `ceil(ipg * inode_size / bs)`.
**File length:** unchanged by every tune2fs option in this file (nothing extends the image; all allocations are inside `blocks_count`). `traced`.
**Reference geometry used for numbers** (the bases name no size; smallest that satisfies every guard of the journal rows is 2048 blocks, the quota rows of the existing trace need a few more): 64 MiB image, mke2fs size type `small` (mke2fs.conf.in:16-19: 1 KiB blocks, inode ratio 4096), `-t ext4` features (mke2fs.conf.in:13-15), inode size 256 (conf :6): blocks_count 65536, `bs` 1024, `first_data_block` 1, 8192 blocks/group, **8 groups** (last has 8191 blocks), 16384 inodes -> `ipg` 2048, `itb` 512, 64-byte descriptors (`64bit`) -> 1 descriptor block. Superblock at byte 1024 (block 1, 1024 bytes, checksum at 0x3FC); descriptors from block 2, `1 + R` blocks long where backups exist; backup superblocks at blocks `1 + g*8192` for g = 1,3,5,7 -> 8193, 24577, 40961, 57345 (sparse_super: groups 0,1 and powers of 3,5,7). All `unobserved` (mke2fs) except the arithmetic.

**A. Superblock-only edits** (EXT4-VAL-CASEFOLD-001 `-O casefold`, EXT4-GRD-CRYPT-026 `-O encrypt`, VERITY-001 `-O verity`, SB-065 `-m 0`/`-r 0`, HTREE-010 `-E hash_alg=`/`-O dir_index`). Written: primary superblock (block 1, byte 1024) and, unless the run replayed a journal (C1), every backup superblock (SUPER_ONLY: descriptors, bitmaps, inode tables **not** rewritten). Backups carry `s_block_group_nr = g`, `s_state` without VALID_FS, no RECOVER, own `s_checksum`. `s_wtime` = now.

| Base | Superblock fields changed | Offset |
|---|---|---|
| casefold | `s_feature_incompat |= 0x20000` (casefold bit), `s_encoding = 1`, `s_encoding_flags = 0` | 0x60, 0x27C (2), 0x27E (2) |
| encrypt | `s_feature_incompat |= 0x10000`, `s_encrypt_algos[0] = 1`, `[1] = 4` | 0x60, 0x254, 0x255 |
| verity | `s_feature_ro_compat |= 0x8000` (bit only; no inode, no file touched) | 0x64 |
| `-m 0` / `-r 0` | `s_r_blocks_count = 0` (+ `s_r_blocks_count_hi` = 0 when 64bit) | 0x8, 0x150 |
| `-E hash_alg=half_md4` / `tea` | `s_def_hash_version` = 1 / 2 | 0xFC |
| `-O dir_index` | feature bit 0x20 in `s_feature_compat` (0x5C); `s_def_hash_version` = 1 only if 0; `s_hash_seed` (0xEC, 16 bytes) random only if zero | |
Offsets are `traced` from the struct comments (`s_feature_compat` 0x5C, `s_feature_incompat` 0x60 `/*060*/`, `s_feature_ro_compat` 0x64, `s_r_blocks_count_hi` 0x150, `s_flags` 0x160, `s_mount_opts` 0x200, `s_encoding` 0x27C, `s_checksum` 0x3FC: e2fsprogs:lib/ext2fs/ext2_fs.h:656-778); bit values from ext2_fs.h:826-876: has_journal 0x4, dir_index 0x20, fast_commit 0x400, orphan_file 0x1000 (compat); large_file 0x2, uninit_bg 0x10, metadata_csum 0x400, verity 0x8000 (ro_compat); encrypt 0x10000, casefold 0x20000 (incompat).
Group descriptors, bitmaps, inode table, journal: byte-identical to the base.

**B. `-O ^has_journal`** (EXT4-VAL-JOURNAL-002, JOURNAL-004 route 1 base, ORPHAN-941): 64 MiB geometry: journal 4096 blocks (4160 with fast_commit), made by mke2fs, so freed = those blocks (+ extent index blocks, none for <= 4 extents). Deltas: inode 8 record at `itable(0)*1024 + 7*256`: first 128 bytes zero (mode, size, links, blocks, flags, i_block = 0), bytes 128..255 (extra_isize 32, crtime, `i_checksum_hi`) keep old values, checksum recomputed over the merged record when `metadata_csum`; block bitmap bits of the journal blocks cleared (bitmap of the group(s) holding them, checksum in descriptor updated); each affected group descriptor `bg_free_blocks_count += n_g`, descriptor checksum recomputed; superblock `s_free_blocks_count += 4096`, `s_journal_inum` (0xE0) = 0, `s_jnl_blocks` (0x10C, 68 bytes) = 0, `s_feature_compat &= ~0x4`, `s_overhead_clusters` (0x248) `-= 4096` (wraps if smaller), `s_jnl_backup_type` (0xFD) unchanged (1), `s_journal_uuid` (0xD0) unchanged. Journal blocks' former contents remain on disk. Bitmaps + all descriptors + backups written (SUPER_ONLY cleared). If the base was `mkfs -O has_journal,orphan_file[,fast_commit]` the other features stay set.

**C. `-j`/`-O has_journal`/`-J` on a journal-less volume** (JOURNAL-011 v1, -051 size, -2000/-2403 block-mapped, -2400 default, -978 fragmented, -311/-312 large): deltas = section 5 writes. 64 MiB geometry, default: `nj` 4096 (+64 fc when `fast_commit`); inode 8 at `itable(0)*1024 + 1792`: mode `0100600`, links 1, size `1024*nj`, flags `0x80000` iff extents, blocks `ceil(nj*1024/512)` = 8192 sectors (+ extent/indirect blocks), `i_extra_isize` 32; goal block 16385 (group 2: groups 2 and 4 tie for most free blocks, window is `[2,4]`, lowest wins) for the extents path. Journal superblock in logical block 0 as listed. `s_overhead_clusters += nj (+nfc)`, `s_jnl_backup_type = 1`, `s_jnl_blocks` = copy of `i_block` + size words. For `-J size=4` at 4096-byte blocks `nj = 1024` (the minimum; 4 MiB); at 1024-byte blocks `size=1` = 1024 blocks. Block-mapped journal (no `extent`): no `EXTENTS_FL`; `i_block[0..11]` direct, `[12]` single-indirect (1 KiB: 256 entries), `[13]` double-indirect from logical block 268 (1 KiB) — 4096-block journals use the double-indirect level (EXT4-VAL-JOURNAL-001); physical placement near group 0 (section 5). A journal >= 2 GiB also sets `large_file` (0x2 in ro_compat). File length unchanged.
**C'. external journal** (JOURNAL-009/1081/6157/970): fs side only (section 5 table); journal device: jsb rewritten (1024 bytes at block `ext2fs_journal_sb_start`: block 2 = byte 2048 on 1 KiB-block devices, block 1 otherwise, mkjournal.c:417-422): `s_nr_users` + 1 and the UUID in `s_users[n]`; requires a block device.

**D. `-O orphan_file`** (ORPHAN-007, 945 and the `-E orphan_file_size` ones): 64 MiB geometry: default 32 blocks (65536 < 131072), inode = lowest free >= `s_first_ino` (12 on a fresh volume with only `lost+found` at 11; orphan creation runs before quota in one command, existing trace 9a), `i_size` 32768, `i_blocks` 64, `EXTENTS_FL` iff extents, mode `0100600`, links 1; data blocks = next 32 free blocks from block 1 (the first free run), each block = zeros + tail magic `0x0B10CA04` at +1016 and checksum at +1020 (crc32c over seed, ino, gen 0, block as le64, bytes 0..1015) iff `metadata_csum`. Superblock: `s_orphan_file_inum` (0x280) = ino, `s_feature_compat |= 0x1000` (orphan_file), `s_free_blocks_count -= 32`, `s_free_inodes_count -= 1`; group descriptor 0: `bg_free_blocks_count -= 32`, `bg_free_inodes_count -= 1`, `bg_itable_unused` lowered, INODE_UNINIT/BLOCK_UNINIT cleared if set; bitmaps written; backups per C1. The orphan inode's bit in the inode bitmap set. For a `-E orphan_file_size=N` request see section 6 (clamp to 8 blocks over 8 MiB; default 2 blocks from 2097152 blocks up).

**E. `-O metadata_csum`** (CSUM-007, CSUM-015 bases when built by tune2fs): everything of section 3, over the whole volume: all descriptors (offset `2*1024 + g*64`, checksum word at +0x1E and bitmap csum words at +0x18/+0x1A and +0x38/+0x3A), both bitmaps of every group rewritten (checksums in descriptors), **every inode record** (in use) rewritten with `i_checksum_lo` at 0x7C and `i_checksum_hi` at 0x82 (the latter only when `i_extra_isize >= 4`), every directory leaf/dx block, every external extent block (tail after the last slot: offset `12 + 12*eh_max`), every EA block (`h_checksum` at +0x10), MMP block if any; superblock `s_checksum` (0x3FC), `s_checksum_type` (0x175) = 1, `uninit_bg` bit cleared; **not** the journal, orphan file, quota files. Backups: all rewritten (unless C1). The offsets inside the descriptor and inode records are `documented` from struct field names (`bg_checksum` after `bg_flags`/`bg_exclude_bitmap_lo`/`bg_block_bitmap_csum_lo`/`bg_inode_bitmap_csum_lo`/`bg_itable_unused`), the exact byte values `unobserved` (struct layout read only through comments at ext2_fs.h:180-212).

**F. `-O ^uninit_bg`** (ALLOC-1012; needs the base `^metadata_csum ^flex_bg ^64bit` so the feature is genuinely on): every descriptor `bg_flags = 0`, `bg_itable_unused = 0`, `bg_checksum` unchanged (stale crc16); every inode slot whose bitmap bit is clear zeroed (whole table of each group: 8 x 512 blocks in the 64 MiB geometry, i.e. all 16384 records minus in-use ones); both bitmaps of every group written in full (uninit groups materialised, metadata and backup blocks marked used); `uninit_bg` bit (0x10 in ro_compat) cleared.

**G. Quota bases** (EXT4-QUOTA-001/005/008/016/020/022/027): layouts are those of sections 6 and 10 of the existing trace; see C1 for backups.

## 13. Traps

1. `tune2fs -J v1_superblock` (or `-J fast_commit_size=`, `-J location=`) **without** `-j`/`-O has_journal`/`size=` creates nothing and exits 0. (T:3520) Use `-O has_journal -J v1_superblock`.
2. A journal made by tune2fs never has journal checksum v2/v3 flags, 64bit journal flag, or `s_users[0]`, whatever the filesystem features (mkjournal.c:46-84). `-J size=` below 1024 blocks, above 10240000 blocks or above half the free blocks exits 1 with no change; under 2048 filesystem blocks no journal can be made at all.
3. A journal on a volume without `extent` is block-mapped and ignores the midpoint goal; with `extent` it sits in the freest group among the three around the volume midpoint, not at a fixed place.
4. `-O orphan_file` needs an existing `has_journal` (or `-O has_journal` in the same command); `-E orphan_file_size=N` alone creates/recreates the file with **no** such check. The "default" orphan file is 2 blocks from 2097152 blocks up and 8 blocks is the largest any request can produce when it exceeds 8 MiB (unparenthesised `<<` macros, ext2fs.h:1822-1823).
5. Enabling `metadata_csum` does not checksum an existing orphan file, journal or quota file, refuses a volume that was mounted since its last check (`s_lastcheck < s_mtime`), and leaves directory blocks without 12 spare bytes (and full htree nodes) **unchanged** while clearing VALID_FS ("run e2fsck -fD"). Disabling it leaves old checksum bytes in inodes, extent blocks, EA blocks, bitmap-csum words of descriptors and the superblock.
6. `-O 64bit` / `^64bit` change nothing on disk (the bit is restored); `-O dir_index` default hash is `half_md4` only if the volume had `s_def_hash_version == 0`, so on a normal `mke2fs` volume it keeps what is there (the "TEA" a record expects only comes from `-E hash_alg=tea`).
7. A journal replay precedes every RW run on an unmounted volume whose RECOVER bit is set, so crash images of journal state cannot survive a tune2fs run; and after the replay backups are not rewritten (C1).
8. `-E` is parsed after `-O`: `-O orphan_file -E orphan_file_size=..`, `-O mmp -E mmp_update_interval=..`, `-O casefold -E encoding=..` rely on that order; `-E encoding_flags` without `encoding=` fails the whole command.
9. `-I`: `-z` is ignored; `E2FSPROGS_UNDO_DIR` decides where the undo file goes (silently none if unwritable); the flex_bg refusal comes after the undo file exists.
10. `-o MNTOPT_<n>` reads the number from the ninth character; `-c 0` stores -1; `-L`/`-M` values of exactly 16/64 bytes have no terminator; `-E mount_opts` of 64+ characters is silently dropped with exit 0; `-u/-g` store 16 bits.
11. `-O ^has_journal` leaves `s_jnl_backup_type`, `s_journal_uuid`, the old journal bytes, and the `fast_commit`/`orphan_file` features; only inode 8's first 128 bytes are zeroed; `s_overhead_clusters` is a u32 subtraction.
12. `-O ^flex_bg` is refused on any multi-group flex volume (`ext2fs_check_desc`); `-O flex_bg` sets only the bit (no relayout, `s_log_groups_per_flex` unchanged).
13. `-O ^uninit_bg` zeroes every unused inode slot of the whole volume and rewrites all bitmaps; it leaves the old `bg_checksum` values.
14. A tune2fs run that fails mid-way (`rc != 0`) flushes nothing of what was only in memory but keeps writes already issued directly (moved blocks, orphan/journal/MMP blocks, inode writes).
