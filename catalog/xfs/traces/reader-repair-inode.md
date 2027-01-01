# Trace: xfs_repair as checker of inodes and inode btrees (xfsprogs-dev v7.3.0)

Source: `xfsprogs-dev:repair/`. Pointer form `file:line symbol`. "-n" = `no_modify`; "default" = repair mode (`!no_modify`). Messages go through `do_warn` (stderr, the run goes on). Exit status is `unobserved` here; rules section 3 gives the mapping. Reader = this checker only. Older eras: unobserved.

## flow: where inodes are checked
- Phase 2 (outside this unit): `scan.c:2778 scan_inobt` walks the inode btrees into the incore inode tree (`incore_ino.c`), doubtful records into the uncertain list. Counters are checked in `scan.c:3194 validate_agi`.
- Phase 3 (`phase3.c:101 phase3`): default first sets every `agi_unlinked[]` bucket to NULLAGINO (`phase3.c:21 process_agi_unlinked`); -n only scans, and `scan.c:3279` warns `agi unlinked bucket %d is %u in ag %u (inode=%llu)`. Then `check_uncertain_aginodes` (`dino_chunks.c:1247`, message `found inodes not in the inode allocation tree`), then `process_aginodes(ino_discovery=1, check_dups=0, extra_attr_check=1)` (`phase3.c:68 process_ag_func`), then a loop of `process_uncertain_aginodes` until no AG adds more (`phase3.c:139-160`).
- Phase 4 (`phase4.c:395 phase4`): `process_aginodes(ino_discovery=0, check_dups=1, extra_attr_check=0)`. The first pass tests duplicate-block claims and clears an offending inode; the second sets the block bitmap (`dinode.c:3799 process_dinode`).
- Per inode: `dino_chunks.c:622 process_inode_chunk` calls `dinode.c:3799 process_dinode`, which calls `dinode.c:3018 process_dinode_int`. Return 1 = corrupt; `*used` = 0 makes the inode free in the incore map. `dino_chunks.c:1051-1054` prints `cleared inode %llu` (default) or `would have cleared inode %llu` (-n). The root, metadata dir, rt bitmap/summary and rt group inodes have their own wording (`dino_chunks.c:963-1050`) and set `need_root_inode` etc., so phase 6 recreates them.
- Cleared inode (default): `dinode.c:210 clear_dinode` calls `zero_dinode`, which calls `clear_dinode_core` (`dinode.c:159`). The whole core is zeroed, then di_magic = IN, di_version = 3 on a crc fs else 2, di_gen = random(), di_format = di_aformat = EXTENTS. v3 sets di_ino and di_uuid = sb_meta_uuid. `di_next_unlinked` = NULLAGINO; the literal area is zeroed. Mode is 0, so the slot is a free inode. The CRC is recomputed on write (`dino_chunks.c:895 libxfs_dinode_calc_crc`). -n clears nothing.
- The inode is written back only if dirty and not -n (`dino_chunks.c:1085-1090`).
- `verify_dinode` and `verify_uncertain_dinode` (`dinode.c:3833`) run only the core checks, up to `if (verify_mode) return retval` (`dinode.c:3510`), and never modify.

## check: inode CRC
- `dinode.c:3083`: crc fs and `libxfs_verify_cksum` fails (whole `sb_inodesize`, di_crc at `XFS_DINODE_CRC_OFF`). Message `bad CRC for inode %llu,` then default ` will rewrite` (dirty; CRC recomputed on write) or -n ` would rewrite`. `retval=1`, but the inode is not cleared for this alone. In verify mode the message ends in a newline and nothing changes.
- This runs first, before any field is touched.

## check: inode magic
- `dinode.c:3097`: `di_magic != 0x494e`: `bad magic number 0x%x on inode %llu,` then default ` resetting magic number` or -n ` would reset magic number`. The other checks go on after that.

## check: inode version
- `dinode.c:3113`: `libxfs_dinode_good_version(mp, di_version)` false: `bad version number 0x%x on inode %llu,` then default ` resetting version number` (set to 3 on a crc fs, else 2) or -n ` would reset version number`. The accepted values per fs type are in libxfs `xfs_dinode_good_version` (`unobserved` here).
- A version 1 inode: `dino_chunks.c:944` records the onlink field (`di_metatype`, 6:2) as its on-disk nlink.

## check: inode di_next_unlinked
- `dinode.c:3130`: `xfs_verify_agino_or_null` false: `bad next_unlinked 0x%x on inode %llu,` then default ` resetting next_unlinked` (NULLAGINO) or -n ` would reset next_unlinked`.
- Phase 4 only (`check_dups`, `dinode.c:3518-3529`): a good inode with `di_next_unlinked != NULLAGINO` gets `Cleared next_unlinked in inode %llu` (default) or `Would clear next_unlinked in inode %llu` (-n).

## check: v3 inode di_ino and di_uuid
- `dinode.c:3150-3172`: on a crc fs, `di_ino != lino`: `inode identifier %llu mismatch on inode %llu`; `di_uuid != sb_meta_uuid`: `UUID mismatch on inode %llu`. Both go to `clear_bad_out` (default clears the inode; -n only reports). The CRC is not consulted.

## check: negative di_size
- `dinode.c:3178`: `(int64)di_size < 0` (bit 63 set): `bad (negative) size %lld on inode %llu`, `clear_bad_out`.

## check: free inode slot (di_mode == 0)
- `dinode.c:3195` (not verify mode, mode 0). If the incore map says free (`was_free`): `libxfs_dinode_verify` runs on the inode; failure prints `free inode %llu contains errors,` then default `corrected` (`clear_dinode`) or -n `would correct`. Returns 0 with `*used = free`. The verifier rules are `unobserved` here (libxfs).
- Map says in use but mode is 0: `imap claims a free inode %llu is in use,` then default `correcting imap and clearing inode` (`clear_dinode`, retval 1) or -n `would correct imap and clear inode`. Returns before any other check.
- Opposite case, `dino_chunks.c:908`: used inode but the map says free: `imap claims in-use inode %llu is free,` then `correcting imap` or `would correct imap`. Phase 5 rebuilds the map.

## check: mode and data fork format agreement
- `dinode.c:3245`, with `dinode.c:1992 check_dinode_mode_format` (only when mode != 0): format UUID is always refused. FIFO/CHR/BLK/SOCK need DEV. DIR needs LOCAL..BTREE. REG needs EXTENTS or BTREE, or META_BTREE with `di_metatype` RTRMAP or RTREFCOUNT. LNK needs LOCAL or EXTENTS. An unknown S_IFMT value returns 0 here. Failure: `bad inode format in inode %llu`, `clear_bad_out`.
- Unknown type bits (for example 0030000 or 0110000): `dinode.c:3577` `bad inode type %#o inode %llu`, `clear_bad_out`.
- A `di_format` above META_BTREE reaches `dinode.c:2412 process_inode_data_fork`, whose default arm is `do_error` `unknown format %d, ino %llu (mode = %d)`: fatal, repair stops (`unobserved` whether any check of the same inode comes first).

## check: di_flags
- `dinode.c:3256-3326`, all inside `if (dino->di_flags)`. Each masks a bit of a local copy and warns: unknown bits (`~XFS_DIFLAG_ANY`) `Bad flags set in inode %llu`; REALTIME with `sb_rextents == 0` `inode %llu has RT flag set but there is no RT device`; NEWRTBM on an inode other than `sb_rbmino` `inode %llu not rt bitmap`; RTINHERIT, EXTSZINHERIT, PROJINHERIT or NOSYMLINKS on a non-directory `directory flags set on non-directory inode %llu`; REALTIME or EXTSIZE on a non-regular inode `file flags set on non-file inode %llu`.
- If not verify mode and the copy differs: default `fixing bad flags.` (written back) or -n `would fix bad flags.` (`dinode.c:3317-3326`). The inode is not cleared.

## check: di_flags2 (v3)
- `dinode.c:3331-3508`, only for `di_version >= 3`. Masked and fixed like flags: unknown bits (`~XFS_DIFLAG2_ANY`) `Bad flags2 set in inode %llu`; DAX on other than regular or directory `DAX flag set on special inode %llu`; COWEXTSIZE without reflink `inode %llu has CoW extent size hint but file system does not support reflink`; COWEXTSIZE on other than file or directory `CoW extent size flag set on non-file, non-directory inode %llu`; COWEXTSIZE on a realtime inode without rtreflink `Cannot have CoW extent size hint on a realtime inode %llu`; BIGTIME on a fs without bigtime `inode %llu is marked bigtime but file system does not support large timestamps` (default also prints `zeroing timestamps.` and zeroes atime, mtime, ctime, crtime; -n `would zero timestamps.`); NREXT64 without the feature `inode %llu is marked large extent counts but file system does not support large extent counts`.
- Final write: default `fixing bad flags2.` or -n `would fix bad flags2.` (`dinode.c:3499-3505`).
- These clear the inode (`clear_bad_out`): METADATA flag failing `libxfs_dinode_verify_metadir`, `inode %llu is incorrectly marked as metadata`; a metadir fs inode for which `should_have_metadir_iflag` (`dinode.c:2893`) is true but lacks the flag, `inode %llu should be marked as metadata`; REFLINK without the feature `inode %llu is marked reflinked but file system does not support reflink`; REFLINK on a non-regular inode `reflink flag set on non-file inode %llu`; REFLINK with REALTIME and no rtreflink `Cannot have a reflinked realtime inode %llu`.

## check: v3 padding (di_nrext64_pad, di_v3_pad)
- `dinode.c:3477-3497`: with NREXT64 set and `di_nrext64_pad != 0`: default `fixing bad nrext64_pad.` (zeroed) or -n `would fix bad nrext64_pad.`. Without NREXT64 on a v3 inode and `di_v3_pad != 0`: `fixing bad v3_pad.` or `would fix bad v3_pad.`. Not cleared.

## check: extent size hint and CoW extent size hint
- `dinode.c:2843 validate_extsize`: the hint rules come from `libxfs_inode_validate_extsize`, plus rt alignment for REALTIME or EXTSZINHERIT on a fs with rt extents. Failure: `Bad extent size hint %u on inode %llu,` then default `resetting to zero` (hint flags cleared, `di_extsize` 0, dirty) or -n `would reset to zero` (`dinode.c:2879`).
- `dinode.c:2913 validate_cowextsize` (v3 only; skipped for a zoned rtrmap inode, `dinode.c:3590`): `Bad CoW extent size hint %u on inode %llu,` then `resetting to zero` (COWEXTSIZE flag cleared, hint 0) or `would reset to zero` (`dinode.c:2941`).
- Both run after the type is known (`dinode.c:3593-3597`), so never in verify mode.

## check: timestamp nanoseconds
- `dinode.c:2815 check_nsec`, called for atime, mtime, ctime and (v3) crtime (`dinode.c:3600-3604`). Skipped on a bigtime inode. Legacy `t_nsec >= 1000000000`: `Bad %s nsec %u on inode %llu,` then `resetting to zero` (nsec = 0, dirty) or `would reset to zero`. Seconds are never checked.

## check: root, quota and rt metadata inode type
- `dinode.c:2073 process_check_metadata_inodes`: root inode not a directory: `root inode %llu has bad type 0x%x`, then default `resetting to directory` (type bits forced to S_IFDIR) or -n `would reset to directory`; returns 0. User, group or project quota inode not regular: `user|group|project quota inode %llu has bad type 0x%x`, then `clear_quota_inode` and the inode is cleared. Realtime bitmap, summary, rmap and refcount inodes: `process_check_rt_inode` (`dinode.c:2035`): `%s inode %llu has bad type 0x%x, ` and `bad # of extents (%llu) for %s inode %llu` (rest `unobserved`).
- With METADATA in `di_flags2`, `dinode.c:2933 process_dinode_metafile` marks the inode for phase 6. Directory and rt metadata inodes get `zap_metadata`: at the end of phase 4 (default) they are zeroed (`dinode.c:3733-3738 zero_dinode`) and become free, since phase 6 rebuilds the metadata directory tree. An unexpected type prints `unexpected %s inode %llu with metadata flag` then ` will zap` or ` would zap`.

## check: size against format and type
- `dinode.c:2148 process_check_inode_sizes`, after the type is known (`dinode.c:3616`). Directory with `di_size <=` data fork size but format not LOCAL: `mismatch between format (%d) and size (%lld) in directory ino %llu`. Directory with size above `XFS_DIR2_LEAF_OFFSET`: `directory inode %llu has bad size %lld`. Symlink: a `process_symlink_extlist` failure gives `bad data fork in symlink %llu` (inner texts `mismatch between format (%d) and size (%lld) in symlink ino`, `bad number of extents`, `bad extent #%llu offset|count`, `dinode.c:1594-1660`). CHR, BLK, SOCK, FIFO and quota inodes with `di_size != 0`: `size of %s inode %llu != 0 (%lld bytes)`. REALTIME inode with `sb_rblocks == 0`: `found inode %llu claiming to be a real-time file`. rt bitmap and summary size must equal `rbmblocks` and `rsumblocks` times the block size (`realtime bitmap inode %llu has bad size %lld (should be %llu)`). rtrmap without rmapbt and rtrefcount without reflink are refused. Any failure: `clear_bad_out`.
- A zero-size directory or symlink with nlink != 0 has no check here (`unobserved` for symlink content: `dinode.c:1909 process_symlink`).
- After the fork scan (`dinode.c:3655-3665`): a CHR, BLK, SOCK or FIFO inode that owns blocks: `size of %s inode %llu != 0 (%llu blocks)`, cleared.

## check: di_forkoff
- `dinode.c:2269 process_check_inode_forkoff` (called at `dinode.c:3624`): `di_forkoff == 0` passes. DEV format needs `di_forkoff == roundup(sizeof(xfs_dev_t),8)>>3` (= 1): `bad attr fork offset %d in dev inode %llu, should be %d`. META_BTREE without metadir and parent features: `metadata inode %llu type %d cannot have attr fork`. LOCAL, EXTENTS, BTREE, META_BTREE with `di_forkoff >= XFS_LITINO(mp)>>3`: `bad attr fork offset %d in inode %llu, max=%zu`. Failure: `clear_bad_out`.

## check: data fork contents (local, extents, btree)
- `dinode.c:2412 process_inode_data_fork`. A `di_nextents` above `xfs_iext_max_nextents` or above `di_nblocks` is replaced by 1 for the walk only (`dinode.c:2433-2438`).
- LOCAL: `dinode.c:1553 process_lclinode`: `local inode %llu data fork is too large (size = %lld, max = %zu)` when `di_size` exceeds the fork area. Attr fork variants `local inode %llu attr fork too large (size %d, max = %zu)` and `local inode %llu attr too small (size = %d, min size = %zd)`.
- EXTENTS and BTREE: `dinode.c:1494 process_exinode`, `dinode.c:1318 process_btinode`. Messages by line: `bad magic # %#x in inode %llu (%s fork) bmbt block` and `expected level %d got %d` (scan.c:1519, 1525), `bad level %d in inode %llu bmap btree root block` (dinode.c:1366), `bad numrecs 0 in inode %llu bmap btree root block` (1372), `bad bmap btree ptr 0x%llx in ino %llu` (1402), `correcting key in bmbt root` and `bad key in bmbt root` (1422, 1434), `bmap rec out of order, inode %llu entry %llu` (591), `unwritten extent ... in ino %llu attr fork` (606), `... in non-regular file ino` (616), `zero length extent` (629), `inode %llu - bad extent starting block number`, `bad extent last block number`, `bad extent overflows`, `extent exceeds max offset` (658-686), and block claims `%s fork in ino %llu claims free block`, `claims metadata block`, `claims used block`, `claims shared unwritten block`, `claims CoW block` (749-795).
- Failure (`dinode.c:2510`): `bad data fork in inode %llu`. Default with extents or btree format and rmapbt not suspect: `rebuilding inode %llu data fork` (`rebuild_bmap` from rmap data, `dinode.c:2514`); if that fails `inode %llu data fork rebuild failed, error %d, clearing`, then `clear_dinode`. Default without rebuild: `clear_dinode`. -n with a possible rebuild prints `would have tried to rebuild inode %llu data fork`. Return 1: the inode counts as cleared.
- Phase 4 (`check_dups`): an inode claiming a block on the duplicate extent list is cleared (messages from `dinode.c:543 process_bmbt_reclist_int` above).

## check: attr fork
- `dinode.c:2596 process_inode_attr_fork`: `di_forkoff == 0` and `di_aformat != EXTENTS`: `bad attribute format %d in inode %llu,` then `resetting value` (set to EXTENTS, dirty) or `would reset value` (`dinode.c:2623`). With forkoff set, LOCAL, EXTENTS and BTREE are processed like the data fork (`dinode.c:2638-2700`; rebuild text `rebuilding inode %llu attr fork`). Another format: `do_error` `illegal attribute fmt %d, ino %llu` (`dinode.c:2738`, fatal).
- Attribute contents (phase 3 only, `extra_attr_check`): failure `problem with attribute contents in inode %llu` (`dinode.c:2758`). Default then calls `dinode.c:103 clear_dinode_attr`: `clearing inode %llu attributes`, attr extent count 0, aformat EXTENTS, header totsize/count reset, `di_forkoff = 0`; the inode itself stays. -n prints `would have cleared inode %llu attributes` and `would clear attr fork`. Attribute block rules belong to the attr trace.

## check: di_nblocks, di_nextents, di_anextents
- `dinode.c:2316 process_inode_blocks_and_extents` (called at `dinode.c:3667`): counted blocks (data, attr, bmbt) against `di_nblocks`: default `correcting nblocks for inode %llu, was %llu - counted %llu` (field set); -n `bad nblocks %llu for inode %llu, would reset to %llu`. Extent counts: `correcting nextents for inode %llu, was %llu - counted %llu` or `bad nextents %llu for inode %llu, would reset to %llu`; attr variant `correcting anextents ...` or `bad anextents ...`. Counts above the type maximum: `too many data fork extents (%llu) in inode %llu` or `too many attr fork extents ...`; these clear the inode (`clear_bad_out`).

## check: obsolete nlink field
- `dinode.c:2785 process_check_inode_nlink_version` (after a good inode, `dinode.c:3706`): `di_version > 1`, not METADATA, and the 2-byte field at 6:2 (`di_metatype`, the old onlink) non-zero: default `clearing obsolete nlink field in version 2 inode %llu, was %d, now 0` (zeroed, dirty) or -n `would clear obsolete nlink field in version 2 inode %llu, currently %d`. A version 1 inode keeps its onlink.

## check: directory, symlink and quota content
- After the forks: `process_dir2` (`problem with directory contents in inode %llu`, `dinode.c:3685`), `process_symlink` (`problem with symbolic link in inode %llu`, `dinode.c:3693`), `process_quota_inode` (`problem with quota inode %llu`, `dinode.c:3703`). Each failure is `clear_bad_out`. Directory details are in the repair-dir trace. Symlink remote blocks (`dinode.c:1803-1900`: `Corrupt symlink remote block`, `Bad symlink buffer CRC`, `found illegal null character in symlink inode`) are `unobserved` beyond these names.

## check: sparse inode cluster state (imap)
- `dino_chunks.c:665`: `can_punch_sparse` is true with sparseinodes and `inodes_per_cluster >= XFS_INODES_PER_HOLEMASK_BIT` (4). A cluster with no good inode is dropped (marked sparse in the incore record, hole made in the rebuilt record) (`dino_chunks.c:795-820`).
- `dino_chunks.c:866`: incore record says the inode is present but the cluster is sparse (no buffer): `imap claims inode %llu is present, but inode cluster is sparse,` then `correcting imap` (set sparse and free) or `would correct imap`.
- Sparse inodes are skipped for block-state marks (`dino_chunks.c:852-860`).

## check: inobt block header (magic, level, numrecs)
- `scan.c:2778 scan_inobt` walks both inobt and finobt (`name` "ino" or "fino"). Bad magic: `bad magic # %#x in %sbt block %d/%d` (`scan.c:2823`), `bad_ino_btree = 1`, return if already suspect. Level not the expected one: `expected level %d got %d in %sbt block %d/%d` (`scan.c:2831`). Leaf `numrecs > inobt_mxr[0]` or non-root `numrecs < inobt_mnr[0]`: clamped, `dubious %sbt btree block header %d/%d` (`scan.c:2877`), suspect++. Interior blocks use `inobt_mxr[1]` and `inobt_mnr[1]`; with a header error and suspect already set the subtree is abandoned.
- Block already claimed (state not unknown, free or seen-by-rmap): `%sbt btree block claimed (state %d), agno %d, bno %d, suspect %d` (`scan.c:2854`), marked MULT.
- Interior pointer not a valid agbno: `bad btree pointer (%u) in %sbt block %u/%u` (`scan.c:2975`), suspect++, return.
- Sibling pointers are not checked here (`unobserved`; `scan.c:83 scan_sbtree` follows interior pointers only).
- A suspect tree sends every inode of its records to the uncertain list instead of the incore tree (`scan.c:2412 import_single_ino_chunk`, `add_aginode_uncertain`); phase 3 verifies them on disk (`dino_chunks.c:1247`, `dino_chunks.c:82 verify_inode_chunk`).
- Phase 5 (default only; not run with -n) rebuilds both trees for every AG from the incore state: `phase5.c:133` writes new `agi_count`, `agi_root`, `agi_level`, `agi_freecount`, `agi_newino`, `agi_dirino = NULLAGINO`, `agi_unlinked[]` = NULLAGINO, `agi_free_root` and `agi_free_level` (finobt), `agi_iblocks` and `agi_fblocks` (inobtcounts) (`phase5.c:156-179`). Records come from `agbtree.c:418-456`: `ir_free`, `ir_freecount`, and with sparseinodes `ir_holemask` converted from the incore sparse mask (4-inode bits) and `ir_count`. So inobt damage reported by -n is repaired in default by a full rebuild; the new blocks may differ from the old ones.

## check: inobt record order
- `scan.c:2899`: `i > 0 && startino <= lastino`: `out-of-order %s btree record %d (%u) block %u/%u` ("ino" or "fino"). Warning only; `lastino` is not advanced past a bad record. Key and pointer order, and parent keys, are not checked (`unobserved`: no code).

## check: inobt record start and alignment
- `scan.c:2340 verify_single_ino_chunk_align` (inobt and finobt): `ino == 0`; or inodes_per_block <= 64 and the start offset in its block non-zero; or inodes_per_block > 64 and offset not a multiple of 64; or on an inode-aligned fs `agbno % sb_inoalignmt != 0`. Message `badly aligned %s rec (starting inode = %llu)`, suspect++, the record is still processed. `libxfs_verify_agino` false for startino: `bad starting inode # (%llu (0x%x 0x%x)) in %s rec, skipping rec`; for startino+63: `bad ending inode # ...` (`scan.c:2368`, `2377`). Both skip the record and suspect++.
- Sparse chunk alignment against `sb_spino_align` has no check here (`unobserved`: no such message in `scan.c`).

## check: inobt record overlap with an earlier record
- `scan.c:2540`: `find_inode_rec_range` finds an existing record overlapping `[ino, ino+64)`: `inode rec for ino %llu (%d/%d) overlaps existing rec (start %d/%d)`; suspect++. If both start at the same inode the record is dropped, otherwise it goes on to the import (as uncertain, since suspect is now set).

## check: inobt record claims blocks
- `scan.c:2490-2526` (only when not suspect and the chunk starts on a block boundary): each non-sparse inode block of the chunk: state XR_E_INO fine; unknown or seen-by-rmap becomes XR_E_INO; any other state: `inode chunk claims used block, inobt block - agno %d, bno %d, inopb %d`, suspect++, record stops.

## check: inobt record holemask, freecount and count
- `scan.c:2426 import_single_ino_chunk`: a hole inode (`ino_issparse`, from `ir_holemask`) whose `ir_free` bit is clear, when not suspect: `ir_holemask/ir_free mismatch, %s chunk %d/%u, holemask 0x%x free 0x%llx`, suspect++ (`scan.c:2444`). Hole inodes are marked sparse in the incore record.
- `scan.c:2564`: `ir_freecount` (`inorec_get_freecount`: 32 bits at 4:4 without sparseinodes, 8 bits at 7:1 with) against free bits counted over non-hole inodes: `ir_freecount/free mismatch, inode chunk %d/%u, freecount %d nfree %d`. Warning only; the rebuild fixes it.
- `scan.c:2572`: with sparseinodes, `ir_count` (6:1) not equal to the non-hole inodes counted: `invalid inode count, inode chunk %d/%u, count %d ninodes %d`.
- `ir_holemask == 0xffff` has no check of its own (`unobserved`: no code; only the count message above if `ir_count` differs).

## check: finobt against inobt
- `scan.c:2580 scan_single_finobt_chunk`: same alignment check as above. Block-state cross check: a non-sparse inode block in XR_E_UNKNOWN: `inode chunk claims untracked block, finobt block - agno %d, bno %d, inopb %d` (set INO, suspect++); any other bad state: `inode chunk claims used block, finobt block ...`, return; a sparse inode whose block is XR_E_INO: `sparse inode chunk claims inode block, finobt block ...`, suspect++ (`scan.c:2626-2649`).
- No incore record from the inobt: `undiscovered finobt record, ino %llu (%d/%u)` (`scan.c:2713`) and the chunk is imported. Record with a different start: `finobt rec for ino %llu (%d/%u) does not match existing rec (%d/%d)`, suspect (`scan.c:2671`). Per-inode free or sparse state differing from the inobt makes suspect without a message.
- `finobt ir_freecount/free mismatch, inode chunk %d/%u, freecount %d nfree %d` (`scan.c:2735`); `finobt record with no free inodes, inode chunk %d/%u` (`scan.c:2741`); `invalid inode count, inode chunk ...` (`scan.c:2748`).
- A chunk with free inodes that the finobt lacks has no message of its own: `scan.c:3268` only compares `agi_freecount` with the finobt sum; the default rebuild adds the record.

## check: AGI counters, roots and block counts
- `scan.c:3194 validate_agi` (phase 2): `agi_level` zero or above `inobt_maxlevels`: `bad levels %u for inobt root, agno %d` (`scan.c:3210`). `agi_root` not a valid agbno: `bad agbno %u for inobt root, agno %d` (`3222`). The same for the finobt with `agi_free_level` and `agi_free_root` (`3229`, `3241`; only when the fs has finobt). With inobtcounts: `bad inobt block count %u, saw %u` (`3248`), `bad finobt block count %u, saw %u` (`3252`). Counters: `agi_count %u, counted %u in ag %u` (`3257`), `agi_freecount %u, counted %u in ag %u` (`3262`), and against the finobt sum `agi_freecount %u, counted %u in ag %u finobt` (`3268`). `agi_newino` and `agi_dirino` are not compared (`unobserved`: no code; the rebuild sets them).
- Default: all of these are rewritten by the phase 5 rebuild; -n only warns. What the scan does after a bad root or level is `unobserved` (`scan.c:3291 scan_ag`).

## check: uncertain inode chunk recovery
- `dino_chunks.c:82 verify_inode_chunk` and `dino_chunks.c:1247 check_uncertain_aginodes`: chunks not found through the btrees are tried from the uncertain list. Messages for a block already known or claimed: `uncertain inode block %d/%d already known` (`dino_chunks.c:143`), `inode block %d/%d multiply claimed, (state %d)` (`169`), `inode block %d/%d bad state, (state %d)` (`176`), `inode block %d/%d claimed by metadata file`. Found chunks join the incore tree and are written into the rebuilt btrees (`found inodes not in the inode allocation tree`).
- Unreadable cluster: `cannot read inode %llu, disk block %lld, cnt %d` (`dino_chunks.c:709`) and `cannot read agbno (%u/%u), disk block %lld` (`dino_chunks.c:50`); the chunk is treated as bogus.

## unobserved
- Exit status per message class; libxfs verifier details (`libxfs_dinode_verify`, `libxfs_dinode_good_version`, extent size hint validators) behind `free inode %llu contains errors`; sibling-pointer checks of inode btree blocks; parent key against first record; merging complementary sparse records; phase 6 and 7 handling of nlink counts, unlinked inodes and lost+found; `process_check_rt_inode` message bodies.
