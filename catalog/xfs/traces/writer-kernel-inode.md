# Writer trace: Linux kernel, inode and inode-btree forms (linux v7.3)

Paths are `linux:fs/xfs/<file>:<line> <symbol>` unless `fs/` or `include/` is written out. "v3" means `xfs_has_v3inodes` (v5); "v2" means a v4 filesystem. What only a run can show is `unobserved`. Era-specific builds (`older:`) are not traced here: `unobserved`.

## operation: inode chunk allocation (full chunk)
- When: an AG is chosen with `pagi_freecount == 0`: `xfs_dialloc_try_ag` calls `xfs_ialloc_ag_alloc`, rolls, then allocates (`linux:libxfs/xfs_ialloc.c:1814`, `:1820`, `:1830`).
- Size: `ialloc_inos = max(64, sb_inopblock)`, `ialloc_blks = ialloc_inos >> sb_inopblog` (`linux:libxfs/xfs_ialloc.c:2983-2985`). With 512-byte inodes and 4 KiB blocks: 64 inodes, 8 blocks.
- Placement: first tries the exact block after `agi_newino`'s chunk with `alignment = 1` and `minalignslop = cluster_align - 1` (`linux:libxfs/xfs_ialloc.c:747-785`); else near `agi_root` aligned to `m_dalign` (when `ialloc_align` is set) or `cluster_align` (`:787-816`), retried with `cluster_align` if stripe alignment fails (`:822`).
- `cluster_align = sb_inoalignmt` only if `xfs_has_align` and `sb_inoalignmt >= blocks_per_cluster`, else 1 (`:3047-3051`). `ialloc_align = m_dalign` only if `m_dalign` is a multiple of that alignment (`:3059-3063`).
- Refusal: `maxicount` (from `sb_imax_pct`) exceeded gives `-ENOSPC` (`:731-734`, `:3004-3016`); `xfs_dialloc` also stops allocating chunks then, or when free blocks fall under the 1% mark (first pass) (`:1917-1934`).
- Inobt record: `xfs_inobt_insert(newino, newlen)`, plus finobt if `xfs_has_finobt` (`:943-952`). `agi_count`, `agi_freecount` += newlen, `agi_newino` = first inode (`:958-968`); `sb_icount`/`sb_ifree` deltas (`:972-973`).
- Wrong assumption: the new chunk is not necessarily adjacent to the previous one.

## operation: sparse inode chunk
- Condition: `xfs_has_sparseinodes && ialloc_min_blks < ialloc_blks && args.fsbno == NULLFSBLOCK` (every full-chunk attempt failed) (`linux:libxfs/xfs_ialloc.c:835-837`). `ialloc_min_blks = sb_spino_align` (`:2987-2990`). DEBUG builds choose it at random (`:719-724`); the standard host has DEBUG off.
- Allocation: `alignment = sb_spino_align`, `minlen = maxlen = ialloc_min_blks`, between `sb_inoalignmt` and `round_down(agblocks, sb_inoalignmt) - 1` (`:839-866`). `newlen` = inodes in that length (`:868`), `allocmask = (1 << (newlen/4)) - 1` (`:870`).
- Record: `ir_startino` is aligned down to `sb_inoalignmt` and the mask shifted (`xfs_align_sparse_ino`, `:448-478`), so `ir_holemask` may be `0x00ff` or `0xff00`-style depending on where the blocks landed. `ir_holemask = ~allocmask`, `ir_count = ir_freecount = newlen`, `ir_free` all free (`:897-907`).
- Merge: a record with the same startino is merged when both sparse and disjoint (`__xfs_inobt_can_merge` `:480-510`): counts add, holemask and free are ANDed (`:525-533`). Both inobt and finobt (`:914`, `:936-939`).
- Wrong assumption: fragmentation alone does not force it; a full aligned 8-block run anywhere in the AG is used first.

## operation: chunk initialisation and icreate
- `xfs_ialloc_inode_init` zeroes each cluster buffer and writes for every slot: `di_magic`, `di_version` (3 or 2), `di_gen` = one random value per chunk (`linux:libxfs/xfs_ialloc.c:373-381`, `:887-888`), `di_next_unlinked = NULLAGINO`; v3 adds `di_ino`, uuid and CRC (`:383-388`). `di_mode` is 0 (buffer zeroed).
- v5: an `ICREATE` log item is logged (`:341-355`) and the buffers are ordered, not logged (`:406-413`). v4: the buffer regions are logged physically (`:389-392`).
- Cluster size: 8 KiB, scaled by `inodesize/256` on v3 if `sb_inoalignmt` allows (`:3028-3044`).

## operation: inode allocation from a chunk, inobt and finobt records
- AG choice: directories rotate (`m_agirotor`), other files start in the parent's AG; metadata files in the log's AG (`linux:libxfs/xfs_ialloc.c:1855-1877`).
- finobt present: pick near the parent (same AG) else from `agi_newino`; take the lowest free bit (`:1606-1618`); if `ir_freecount` hits 0 the finobt record is deleted, else updated (`:1629-1634`); then the inobt record is updated and `agi_freecount`, `sb_ifree` decremented (`:1650-1662`). Without finobt the inobt is searched (`:1585-1586`).
- Invariant for cases: finobt holds only records with a free inode. On free, a missing finobt record is inserted (`xfs_difree_finobt`, `:2228-2244`); a fully free chunk's finobt record is deleted only if `sb_inopblock <= 64` (`:2286-2292`).

## operation: new inode core (mode, owner, project, flags, forks, times)
- v3 with `XFS_IGET_CREATE`: the disk inode is not read; `i_generation = get_random_u32()` (`linux:xfs_icache.c:658-659`). v2: read from disk, so gen and `di_flushiter` continue (`:654-676`). In-core `i_diflags2` starts as `new_diflags2` (`:118`).
- `new_diflags2` = BIGTIME if the sb has bigtime, plus NREXT64 if the sb has nrext64 (`linux:libxfs/xfs_ialloc.c:2970-2974`). Wrong assumption: new inodes on an nrext64 filesystem use the large counters from the start, even empty ones.
- `xfs_inode_init` (`linux:libxfs/xfs_inode_util.c:268-360`): nlink 0 (tmpfile), 2 (dir) or 1 (`:281-286`); `i_rdev`; uid/gid from `inode_init_owner`, or parent gid under `grpid` (`:297-303`); internal callers without idmap get root and projid 0 (`:289-295`).
- `di_projid` = parent's only if the parent has `PROJINHERIT`, else 0 (`xfs_get_initial_prid` `:138-145`, `:304`).
- size 0, nextents 0, extsize 0, flags 0 (`:307-312`); v3: changecount 1, cowextsize 0, crtime set (`:314-318`); mtime, ctime, atime set (`:278-279`, `:321`).
- Data fork: FIFO, char, block, socket get format DEV; regular, dir, symlink get EXTENTS (empty) (`:324-343`). Directory shortform (LOCAL) is made by directory init afterwards.
- Attr fork at create only if `XFS_ICREATE_INIT_XATTRS` or (linkable and parent pointers) (`:253-263`, `:348-358`): `di_forkoff = xfs_default_attroffset >> 3`, format EXTENTS, and sb `ATTRBIT` set if missing. INIT_XATTRS is set when an ACL is inherited or the superblock has an LSM (`linux:xfs_iops.c:153-166`, `:212-214`). Wrong assumption: on an SELinux host every new file has an attribute fork.
- char/block device numbers with major above 0x1ff are refused (`linux:xfs_iops.c:195-198`).

## operation: inode core write-out, di_flushiter, di_changecount, di_lsn
- `xfs_inode_to_disk` (`linux:libxfs/xfs_inode_buf.c:322-374`): v3 writes `di_version 3`, `di_changecount`, crtime, flags2, cowextsize, `di_ino`, `di_lsn`, meta uuid; v2 writes `di_version 2` and `di_flushiter`. `di_metatype` is 0 except for metadata inodes (`:330-333`); `di_projid_lo/hi` always both written (`:338-339`).
- `di_flushiter`: v2 only, `i_flushiter++` on each flush before copy (`linux:xfs_inode.c:2468-2469`); after the copy, in-core `0xffff` is reset to 0 (`:2491-2494`), so 0xffff can be on disk and the next write is 1. v3 requires `di_flushiter` 0 unless NREXT64 (`linux:libxfs/xfs_inode_buf.c:555`).
- `di_changecount`: starts at 1; bumped when a transaction first dirties the inode, forced for core logging (`linux:libxfs/xfs_trans_inode.c:102-112`). Exact value after a sequence: `unobserved`.
- v1 inodes read from disk take projid 0 and are written back as v2 (`linux:libxfs/xfs_inode_buf.c:213-216`, `:368`). Producing v1 needs an old writer: `unobserved`.

## operation: timestamps and bigtime
- With BIGTIME in `di_flags2` each stamp is a be64 count of nanoseconds since the bigtime epoch; else be32 sec + be32 nsec (`linux:libxfs/xfs_inode_buf.c:284-297`, `:148-157`). Offset: `unix + 2^31` seconds (`linux:libxfs/xfs_format.h:845-856`).
- The flag is per inode, set at creation (see new inode core). Existing inodes on a filesystem upgraded to bigtime keep legacy stamps until the flag is added on a later modification: that path was not traced, `unobserved`.
- atime/mtime updates go through `xfs_vn_update_time`; `lazytime` defers them and logs only the timestamp field (`linux:xfs_iops.c:1167-1208`).

## operation: inode flags (chattr) and project ID
- Entry: `xfs_fileattr_set` (`linux:xfs_ioctl.c:750-874`). `di_flags` is rebuilt from the request; only PREALLOC is preserved (`linux:libxfs/xfs_inode_util.c:33-34`).
- IMMUTABLE, APPEND, SYNC, NOATIME, NODUMP, NODEFRAG, FILESTREAM on any file (`:36-49`); RTINHERIT, NOSYMLINKS, EXTSZINHERIT, PROJINHERIT only on directories; REALTIME, EXTSIZE only on non-directories (`:50-64`). So RTINHERIT on a directory needs no rt device (only the REALTIME flag checks `sb_rblocks`, `linux:xfs_ioctl.c:577-581`). No mount option is needed for FILESTREAM.
- REALTIME may change only while the file has no data (`linux:xfs_ioctl.c:560-563`).
- v2: any `flags2` result (DAX, COWEXTSIZE) is refused (`:585-587`).
- Project ID: `> 65535` needs `PROJID32BIT` (`:735-746`); changing it moves quota usage if pquota is on (`:840-845`); S_ISUID/S_ISGID may be cleared (`:835-837`). Whether 0xFFFFFFFF is accepted: `unobserved`.

## operation: extsize and cowextsize hints, inheritance and clearing
- Set: value is bytes, must be a block multiple (`linux:xfs_ioctl.c:683`), and a multiple of the rt extent for RTINHERIT (`:694-700`); a regular file with data cannot change its extsize (`:679-681`). `EXTSIZE` is refused on non-regular, `EXTSZINHERIT` on non-directory (`linux:fs/file_attr.c:227-233`). A zero value clears the flags (`:244-247`). Verifier: hint must be nonzero with the flag and at most `sb_agblocks/2` unless realtime (`linux:libxfs/xfs_inode_buf.c:877-900`).
- cowextsize needs reflink and v3 (`:952-953`, `linux:xfs_ioctl.c:858-863`).
- Stored in blocks: `di_extsize = bytes >> blocklog` (`linux:xfs_ioctl.c:853-856`).
- Inheritance (only when the parent has any flag, regular files and dirs; `linux:libxfs/xfs_inode_util.c:332-337`): a child dir copies RTINHERIT, EXTSZINHERIT+value, PROJINHERIT; a child file gets REALTIME (if RTINHERIT and rt exists) and EXTSIZE+value from EXTSZINHERIT (`:158-174`). NOATIME, NODUMP, SYNC, NODEFRAG are inherited under sysctl `inherit_*` (default 1); NOSYMLINKS default 0 (`:176-190`, `linux:xfs_globals.c:21-26`). FILESTREAM always (`:191-192`). DAX and COWEXTSIZE are inherited via flags2 (`:223-228`). Symlinks and special files inherit nothing.
- Clearing at inherit time: an extsize or cowextsize failing validation is dropped silently (`:206-212`, `:233-238`).

## operation: nlink, unlinked lists
- `xfs_droplink` at nlink 0 calls `xfs_iunlink` (`linux:libxfs/xfs_inode_util.c:646-668`). `xfs_bumplink` / droplink pin at `XFS_NLINK_PINNED` = 0xffffffff (`:660`, `:687`, `linux:libxfs/xfs_format.h:1003`).
- List: bucket `agino % 64`; push at head: old head goes in the inode's `di_next_unlinked`, `agi_unlinked[bucket] = agino` (`:461-509`). Remove: inode's next set to NULLAGINO and predecessor or bucket rewritten (`:547-614`).
- Removal happens in `xfs_inode_uninit` (inactivation: `linux:libxfs/xfs_inode_util.c:714`), which runs when the last reference goes. To leave a non-empty list, hold the file open and shut down or snapshot. The on-disk residue with a clean unmount: none. What log recovery does later: `unobserved` here (log trace).
- No inactivation on read-only with clean log, `norecovery`, or shutdown (`linux:xfs_inode.c:1308-1313`).

## operation: O_TMPFILE and whiteout
- `xfs_create_tmpfile`: inode with nlink 0, immediately put on the unlinked list (`linux:xfs_inode.c:787-837`, `linux:libxfs/xfs_inode_util.c:281-282`). No directory entry. With O_EXCL it is `UNLINKABLE` and gets no parent-pointer attr fork (`linux:xfs_iops.c:218-227`).
- `linkat` removes it from the list and bumps nlink (`linux:libxfs/xfs_dir2.c:921-936`).
- Rename whiteout is a tmpfile char device 0:0 (`linux:xfs_inode.c:2092-2102`).

## operation: inode free (freed inode core)
- `xfs_ifree` -> `xfs_inode_uninit` (`linux:xfs_inode.c:1796-1830`): `xfs_difree`, iunlink removal, then `di_mode 0`, `di_flags 0`, `di_flags2 = new_diflags2`, `di_forkoff 0`, data format EXTENTS, `di_gen + 1` (`linux:libxfs/xfs_inode_util.c:723-740`). `di_nlink` 0.
- Other fields (uid, gid, times, projid, extsize, cowextsize) are not reset here: they stay as they were at free time. Stale bytes of an old inline fork in the literal area: `unobserved`.
- Wrong assumption: a freed inode is not zeroed; it keeps magic, version, `di_ino`.

## operation: reused inode
- v3: allocated afresh without reading (random `di_gen`, core rebuilt by `xfs_inode_init`; not `old gen + 1`) (`linux:xfs_icache.c:658-659`). v2: read from disk, so `di_gen` is the freed value and `di_flushiter` continues (`:654-676`).
- A reused slot gets the lowest free bit of the chosen record (`linux:libxfs/xfs_ialloc.c:1613`), so which number comes back depends on the parent's AG and `agi_newino`.

## operation: inode chunk removal
- Condition: after the free, `ir_free` all free and `sb_inopblock <= 64` (`linux:libxfs/xfs_ialloc.c:2144-2145`). No `ikeep` mount option exists any more (`linux:xfs_super.c:133`). With blocks holding more than 64 inodes chunks are never freed.
- Effect: inobt record deleted, `agi_count -= ir_freecount`, `agi_freecount -= ir_freecount - 1`, sb counters likewise (`:2155-2162`); extents freed, sparse chunks by holemask runs (`xfs_difree_inode_chunk` `:1996-2070`). Here `ilen = ir_freecount` (the whole record is free); that for a sparse record this equals `ir_count` was not traced: `unobserved`.
- Cluster buffers are invalidated and in-core inodes marked stale (`linux:xfs_inode.c:1699-1783`); on disk the freed blocks keep old inode bytes until reused.
- Wrong assumption: removing all files normally removes the chunk at once, but not the root directory's chunk (it holds live inodes).

## operation: nrext64 upgrade per inode
- Inodes created on an nrext64 filesystem already carry the flag. An older inode gets it only when a fork would exceed the small limit: `xfs_iext_count_extend` sets `DIFLAG2_NREXT64` if the sb has the feature, else `-EFBIG` (`linux:libxfs/xfs_inode_fork.c:737-769`). Also exchange-range upgrades both inodes (`linux:libxfs/xfs_exchmaps.c:1125-1146`). Errortag `REDUCE_MAX_IEXTENTS` caps at 10 extents (`:759`).
- Layout: large form uses `di_big_nextents` (be64), `di_big_anextents` (be32), pad 0; small form `di_nextents` (be32), `di_anextents` (be16) (`linux:libxfs/xfs_inode_buf.c:302-318`).

## operation: data fork local / extents / btree conversions
- Local to extents: allocate 1 block near the inode, write the data, one extent record `br_startoff 0, count 1`, `di_nblocks 1` (`linux:libxfs/xfs_bmap.c:781-875`). Empty local fork becomes EXTENTS with no block (`:760-776`), and resets forkoff to at least the default (`:217-228`).
- Extents to btree when the records no longer fit the fork (`xfs_bmap_needs_btree`, `linux:libxfs/xfs_bmap.c:134-143`, `:628`); btree back to extents when they fit again (`xfs_bmap_wants_extents`, `:146-155`), freeing the one remaining child block (`:560-620`). Fit is against the fork size set by `di_forkoff`, so the threshold moves with the attr fork.
- Delayed allocation decides the extent count at writeback: `unobserved` for a given write pattern. Symlink local/remote is the XFS-SYMLINK area.

## operation: di_forkoff choice
- Default offset: `attr_fork_offset` = for 256-byte inodes `LITINO - bmdr_space(MINABTPTRS=2)`, else `bmdr_space(12)` = 4 + 12*16 = 196 bytes (`linux:libxfs/xfs_bmap.c:102-108`, `linux:libxfs/xfs_bmap_btree.h:185-189`); DEV forks use `roundup(sizeof(xfs_dev_t),8)` = 8 (`linux:libxfs/xfs_bmap.c:203-208`). `di_forkoff` is in units of 8 bytes: 196 >> 3 = 24 (192 bytes) for 512-byte inodes.
- Adding an attr fork: `xfs_attr_shortform_bytesfit(size)`, falling back to the default (`linux:libxfs/xfs_bmap.c:996-1018`). bytesfit: `offset = (LITINO - bytes) >> 3`, clamped between `max(data fork used, bmdr_space(3))` rounded up to 8 and `LITINO - bmdr_space(2)` (`linux:libxfs/xfs_attr_leaf.c:706-793`). DEV: fixed 1 if it fits (`:725-727`).
- Wrong assumption: forkoff is not a fixed value per inode size; it depends on the attr size and on data fork use at the time the fork was added.

## operation: special files
- DEV format data fork holds the device number (be32) in the literal area; `di_size 0`, `di_nblocks 0`, nextents 0 (`linux:libxfs/xfs_inode_util.c:325-331`). FIFO and socket have rdev 0 (`linux:xfs_iops.c:199-201`). They inherit no flags.

## operation: superblock counters written at run time
- With lazysbcount, `xfs_log_sb` recomputes `sb_icount`, `sb_ifree` (clamped to icount), `sb_fdblocks` from the per-cpu counters, `sb_frextents` for rtgroups (`linux:libxfs/xfs_sb.c:1323-1361`). Between commits the on-disk superblock is stale; it is made current by a superblock sync (`xfs_sync_sb`, `:1375-1391`) and at quiesce (`linux:xfs_log.c:956-988`).
- Wrong assumption: `sb_ifree` mid-workload equals the AGI sums.

## operation: feature bits set at run time (attr, attr2, quota)
- ATTRBIT: when the first attr fork is created (`xfs_add_attr`, `linux:libxfs/xfs_inode_util.c:352-356`, `linux:libxfs/xfs_bmap.c:1066-1077`).
- ATTR2 (features2, and `bad_features2` mirrored on write, `linux:libxfs/xfs_sb.c:1041-1043`): `xfs_add_attr2` is a no-op unless `CONFIG_XFS_SUPPORT_V4` (`linux:xfs_mount.h:522-526`); set when an attr fork is added and when shortform attrs are resized (`linux:libxfs/xfs_attr_leaf.c:800-812`). `noattr2` is a dead option (`linux:xfs_super.c:132`). The 2.6.24 behaviour of XFS-VAL-SUPER-021 is older-era: `unobserved`.
- QUOTABIT: `xfs_add_quota` (`linux:xfs_qm.c:979`, metadir `:713`).
- NREXT64, bigtime and other incompat bits are not set by the driver (no call sites found).

## operation: log incompat feature bits
- `XFS_SB_FEAT_INCOMPAT_LOG_XATTRS` set through `xfs_add_incompat_log_feature`: primary superblock written directly, then a sync (`linux:xfs_mount.c:1564-1620`); only for logged xattrs, needing reflink or rmapbt, and DEBUG `larp` (`linux:xfs_xattr.c:30-70`).
- Cleared at quiesce when log state permits (`linux:xfs_mount.c:1639-1665`, `linux:xfs_log.c:964`). Wrong assumption: a clean unmount leaves no log incompat bit, so the bit is only seen on a crashed image.

## operation: label and UUID
- `FS_IOC_SETFSLABEL` (`CAP_SYS_ADMIN`): length at most 12, `sb_fname` zero-filled then copied; primary and secondary superblocks updated (`linux:xfs_ioctl.c:1039-1085`).
- No kernel ioctl changes the UUID (no `SETFSUUID` in `fs/xfs`); `xfs_admin -U` is userspace (xfs_db trace).

## operation: metadata inodes and metadir creation
- Kernel creation path: `xfs_metadir_create`: `xfs_dialloc` + `xfs_icreate` with mode and parent only (no idmap, so root owner, projid 0), then `xfs_metafile_set_iflag`, then the directory entry (`linux:libxfs/xfs_metadir.c:240-310`).
- `set_iflag`: mode permission bits cleared, root uid/gid, `di_flags` |= IMMUTABLE, SYNC, NOATIME, NODUMP, NODEFRAG (plus NOSYMLINKS for dirs); DAX cleared, `DIFLAG2_METADATA` set, `di_metatype` = type (`linux:libxfs/xfs_metafile.c:48-66`, `linux:libxfs/xfs_metafile.h:12-20`).
- Children of a metadata dir get METADATA flags2 by inheritance (`linux:libxfs/xfs_inode_util.c:229-230`).
- The root `/metadir` and rt files are made by mkfs; the kernel creates the quota directory and files (below).

## operation: quota inode creation (non-metadir)
- `xfs_qm_init_quotainos` (`linux:xfs_qm.c:1737-1820`): creates the missing inode of each enabled type; the first gets `XFS_QMOPT_SBVERSION` when the sb had no quota (`:1774-1802`). `xfs_qm_qino_alloc`: `S_IFREG`, `UNLINKABLE`, no parent (`:952-961`): owner root, not in any directory.
- sb: first call sets QUOTABIT, sets all three quota inode numbers to NULLFSINO, `sb_qflags = m_qflags & ACCT` (CHKD clear) (`:976-996`).
- On v4 project and group share `sb_gquotino` on disk: written from gquotino if GQUOTA_ACCT, else from pquotino if PQUOTA_ACCT, `sb_pquotino = 0` (`linux:libxfs/xfs_sb.c:967-983`); ENFD/CHKD folded to OQUOTA bits (`:943-956`). v5 writes all three fields and qflags as is (`:935-938`).

## operation: quota directory and files under metadir
- `xfs_qm_init_metadir_qinos` (`linux:xfs_qm.c:729-756`): if the sb had no quota, `xfs_qm_prep_metadir_sb` sets QUOTABIT and `sb_qflags = ACCT` (`:701-721`); load existing inodes (`:607-647`); create the quota directory, then one file per enabled type that is missing (`:653-695`).
- On-disk sb quota inode fields are 0 and `sb_qflags` is written as is (`linux:libxfs/xfs_sb.c:920-926`).
- A mount with no quota option restores qflags from the sb (`linux:xfs_qm_bhv.c:106-135`, `:190`), so quotas stay on. Needs a writable filesystem.

## operation: quota mount, quotacheck and flag changes
- Quotacheck runs if `XFS_QM_NEED_QUOTACHECK`; it resets counters in the dquot buffers, walks all inodes, flushes, then sets CHKD (`linux:xfs_qm.c:1650-1652`, `:1462-1580`). Failure drops quota flags.
- `sb_qflags` is rewritten at the end of `xfs_qm_mount_quotas` if it differs (`:1669-1680`).
- Non-metadir, mounted with no quota option while the sb has ACCT: notice "resetting quota flags", `sb_qflags = 0`, inode numbers untouched (`linux:xfs_mount.c:1135-1139`, `:446-461`). Read-only mounts do not write.
- rt device with quota and no rtgroups: quota is turned off (`linux:xfs_qm.c:1622-1630`).

## operation: dquot block allocation
- On first dquot of an id: `xfs_dquot_disk_alloc` maps one block (`XFS_DQUOT_CLUSTER_SIZE_FSB = 1`, `linux:libxfs/xfs_format.h:1501`) at file offset `id / dqperchunk` (`linux:xfs_dquot.c:540`, `:385-391`); slot `(id % dqperchunk)` (`:544`). All slots are initialised: magic, version 1, `d_id = first + i`, type, BIGTIME bit only for id > 0, v5 uuid and CRC (`xfs_qm_init_dquot_blk` `:230-305`).
- 4096-byte blocks give 30 dquots per block; 512-byte give 3 (136-byte records).

## operation: dquot write-back
- `xfs_dquot_to_disk` (`linux:xfs_dquot.c:670-700`): all limits, counts and timers from in-core; `d_bwarns`, `d_iwarns`, `d_rtbwarns` always written 0; pads 0. v5 adds lsn and CRC (`:1421`).
- Timers: nonzero only when a soft or hard limit is exceeded, cleared otherwise (`:180-195`); with BIGTIME type bit converted to the bigtime form (`linux:libxfs/xfs_dquot_buf.c:316-325`). id 0 holds default limits and grace periods (quota mount reads them, `linux:xfs_qm.c:816-825`).
- Wrong assumption: warning counters cannot be produced by the current driver.

## operation: extent counts for quota and special inodes at write time
- Quota usage of a new block is charged in the transaction (`linux:libxfs/xfs_bmap.c:870`); project quota moves on projid change (`linux:xfs_ioctl.c:840-845`). Values need a run: `unobserved`.
