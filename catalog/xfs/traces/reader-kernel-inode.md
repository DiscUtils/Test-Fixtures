# Trace: reader-kernel-inode (Linux v7.3, fs/xfs)

Pointers: `linux:fs/xfs/<path>:<line> <symbol>`; "~" = within a few lines. EFSCORRUPTED is -EUCLEAN, EFSBADCRC a distinct code (user-space errno of a failed open/stat: `unobserved`; mount shows "Structure needs cleaning").
No older era was asked for; older forms are `unobserved`. CONFIG_XFS_DEBUG is off on the standard host: the `#ifdef DEBUG` diagnostics (xfs_inode_buf.c:73, xfs_ialloc.c:2482) and `xfs_check_agi_freecount` (an ASSERT, ialloc.c:252-286) do nothing.
Outcome vocabulary: "inode read EFSCORRUPTED" = `xfs_iget` returns -EFSCORRUPTED for that inode (stat/open/lookup of it fails; the fs stays mounted); "mount refused" = mount(2) fails.

## read path: overview and dispatch
- iget: `xfs_iget` (linux:fs/xfs/xfs_icache.c:762 xfs_iget): `!xfs_verify_ino` -> -EINVAL (:778); cache miss `xfs_iget_cache_miss` (icache.c:620) -> `xfs_imap` (ialloc.c:2456) -> `xfs_read_icluster` (libxfs/xfs_inode_buf.c:130, verifier `xfs_inode_buf_ops`) -> `xfs_inode_from_disk` (inode_buf.c:179) -> `xfs_iget_check_free_state` (icache.c:417).
- Order inside `xfs_inode_from_disk`: `xfs_dinode_verify` (inode_buf.c:189) -> mode 0 returns early (free inode, only flushiter/gen read, :201-206) -> core fields copied (:213-257) -> `xfs_iformat_data_fork` (:262) -> `xfs_iformat_attr_fork` if di_forkoff (:265).
- Two verification layers: the cluster-buffer verifier (every inode of the cluster, at buffer read) and the per-inode `xfs_dinode_verify` (at iget). A failure of the first makes all inodes of the cluster unreadable; the second only the one inode.
- v4 versus v5 inode form is chosen by the superblock (`xfs_has_v3inodes` = CRC feature), never per inode.

## check: inode cluster buffer verifier (magic, version, unlinked pointer)
- `xfs_inode_buf_verify` (linux:fs/xfs/libxfs/xfs_inode_buf.c:44), run on read and write of the cluster (ops :109), for each of `blocks_per_cluster * sb_inopblock` slots (:55-56): `di_magic == 0x494e` (`xfs_verify_magic16`), `xfs_dinode_good_version`, `xfs_verify_agino_or_null(di_next_unlinked)` (:63-65).
- `xfs_dinode_good_version` (linux:fs/xfs/libxfs/xfs_inode_buf.h:48): v5 (v3inodes) fs: version == 3 only; v4 fs: version 1 or 2. So version 0, >3, 3 on v4, 1/2 on v5 all fail here, for free slots too (a slot with di_version 0 or zero magic in an allocated chunk fails the whole cluster).
- Failure: `xfs_buf_verifier_error(-EFSCORRUPTED)` (:79); the read of the cluster fails, every inode in it returns EFSCORRUPTED on iget. Readahead variant (`xfs_inode_buf_ra_ops`, :117) only sets -EIO on the buffer silently (:68-70). No CRC is checked here (the CRC is checked per inode, below).
- `di_next_unlinked` is part of this layer: a value neither NULLAGINO nor a valid agino of the AG fails the cluster (`xfs_verify_agino_or_null`, definition line `unobserved`).

## check: dinode core verifier (xfs_dinode_verify), order of checks
- `xfs_dinode_verify` (linux:fs/xfs/libxfs/xfs_inode_buf.c:594); any failure -> `xfs_inode_from_disk` returns -EFSCORRUPTED (inode_buf.c:189-193), iget fails, inode marked sick (icache.c:672). Checks in order:
  1. magic != 'IN' (:608).
  2. version >= 3 (:612): `!xfs_has_v3inodes` (v3 inode on v4 fs); CRC32C over sb_inodesize bytes with di_crc (offset 100) bad (`xfs_verify_cksum`, :615); `di_ino != ino` (:618); `di_uuid != sb_meta_uuid` (:620). A v2 inode on a v5 fs is stopped by the buffer verifier, not here.
  3. v2: `di_metatype` (bytes 6:2) non-zero (:633-635); v3: non-zero metatype without the METADATA flag2 (:636-638). v1 is not checked here (its 6:2 is di_onlink).
  4. `di_size` bit 63 set (:642-644).
  5. `mode` non-zero and ftype unknown (undefined S_IFMT value) (:646-648).
  6. symlink or directory with di_size 0 and nlink != 0 (v2/v3: di_nlink; v1: the 6:2 onlink field) (:654-663).
  7. `xfs_dinode_verify_nrext64` (:513, called :665): NREXT64 flag2 set but fs lacks the NREXT64 incompat bit, or `di_nrext64_pad` != 0; else (flag clear) version >= 3 and `di_v3_pad` (24:8) != 0.
  8. mode != 0 and `nextents + naextents > nblocks` (:674); directory with nextents > `m_dir_geo->max_extents` (:677); `XFS_DFORK_BOFF(dip) > sb_inodesize` (:680; BOFF = di_forkoff*8).
  9. mode != 0, di_flags REALTIME and no rt device mounted (`!m_rtdev_targp`) (:685).
  10. `xfs_dinode_verify_forkoff` (:484, called :689), only if di_forkoff != 0: format DEV requires forkoff == roundup(sizeof(xfs_dev_t)=4, 8)>>3 = 1; META_BTREE requires metadir and parent-pointer features; LOCAL, EXTENTS, BTREE: forkoff >= XFS_LITINO>>3 fails; any other format value (UUID=5, >5, 0) fails (:506).
  11. mode switch (:694): FIFO/CHR/BLK/SOCK need `di_format == DEV` (:699); REG/LNK/DIR -> `xfs_dinode_verify_fork(DATA)`; mode 0 ok (a free inode: the rest of the data fork is not checked); any other mode value fails (:712).
  12. di_forkoff != 0 -> `xfs_dinode_verify_fork(ATTR)` (:716); forkoff == 0: `di_aformat` must be 0 or EXTENTS, and anextents must be 0 (:727-735).
  13. `xfs_inode_validate_extsize` (:739): see the extsize check below.
  14. version < 3 returns OK here (:745): v1/v2 inodes get no flags2 checks.
  15. v3: REFLINK or COWEXTSIZE flag2 without the reflink feature (:751); REFLINK on a non-regular file (:756); REFLINK with REALTIME without rtreflink (:760); zoned fs with rtrmap metatype: `di_used_blocks` > sb_rgextents (:764-767), else `xfs_inode_validate_cowextsize` (:770); BIGTIME flag2 without the BIGTIME feature (:778); METADATA flag2 -> `xfs_dinode_verify_metadir` (:782); data fork not META_BTREE and `nextents + naextents == 0 && nblocks != 0` (:789-791).
- NOT checked by the kernel verifier (silent in the reader; only scrub/repair look at them): di_flags bits outside `XFS_DIFLAG_ANY` (bit 15) and di_flags2 bits outside `XFS_DIFLAG2_ANY` (bits 6+): `XFS_DIFLAG_ANY`/`XFS_DIFLAG2_ANY` are used in libxfs only by `xfs_inode_util.c:93,124,334,336` (new-inode inheritance) and in scrub (`scrub/inode.c:314,360`, `scrub/inode_repair.c:1799`). Also not checked: di_nlink value, di_mode permission bits, uid/gid/projid, di_gen, di_changecount, di_lsn, di_pad2, di_dmevmask/di_dmstate (except for metadir, :567), di_flushiter on a non-metadir, the timestamp values, DAX flag2, di_nblocks beyond checks 8 and 15.

## check: fork verify (xfs_dinode_verify_fork)
- `xfs_dinode_verify_fork` (linux:fs/xfs/libxfs/xfs_inode_buf.c:377); fork_size = `XFS_DFORK_SIZE` (data: forkoff*8, or the whole literal area if forkoff 0; attr: the rest).
- Data fork only (:394-430): directory with 0 < size <= fork_size must be LOCAL (:402-407); symlink with size <= fork_size must be EXTENTS or LOCAL (:415-420); any type with size > fork_size and LOCAL fails (:427-429).
- Per format (:432): LOCAL: regular file data fork fails (:437), nextents != 0 fails; EXTENTS: nextents > `XFS_DFORK_MAXEXT` (fork_size/16) fails; BTREE: nextents > `xfs_iext_max_nextents(large_counts, fork)` fails (exact maxima `unobserved`; the format.h values 2^31-1 / 2^15-1 and 2^48-1 / 2^32-1 are from the format docs, not read here); META_BTREE: needs metadir, METADATA flag2, and metatype RTRMAP (with rmapbt) or RTREFCOUNT (with reflink) (:453-476); default (formats 0, 5 UUID, >5) fails (:477).
- All failures -> inode read EFSCORRUPTED.

## check: fork load (xfs_iformat_*)
- After the verifier: `xfs_iformat_data_fork` (linux:fs/xfs/libxfs/xfs_inode_fork.c:231): DEV-type modes: i_disk_size forced to 0 and rdev from the fork (:253-257); REG/LNK/DIR dispatch by format (:259-278); format outside LOCAL/EXTENTS/BTREE/META_BTREE -> EFSCORRUPTED (:283); mode outside the listed types -> EFSCORRUPTED (:290).
- `xfs_iformat_local` (:76): size > fork size -> EFSCORRUPTED (:89-96); then `xfs_ifork_verify_local_data` (:671) -> `xfs_dir2_sf_verify` (dirs) or `xfs_symlink_shortform_verify` (symlinks) (details in reader-kernel-dir trace).
- `xfs_iformat_extents` (:108): `nex * 16 > fork size` -> EFSCORRUPTED (:127-134); then each extent is validated (:140-155, error "xfs_iformat_extents(2)"; the extent checks belong to the bmap trace).
- `xfs_iformat_btree` (:175): EFSCORRUPTED if nextents <= `XFS_IFORK_MAXEXT` (a btree fork that would fit as extents), `bb_numrecs == 0`, root space > fork size, nextents > nblocks, `bb_level == 0` or > `XFS_BM_MAXLEVELS` (:196-213).
- Attr fork: `xfs_iformat_attr_fork` (:335): LOCAL (`xfs_ifork_verify_local_attr`, :706 -> `xfs_attr_shortform_verify`), EXTENTS, BTREE as above; other aformat -> EFSCORRUPTED (:362-365). On any attr-fork error `xfs_ifork_zap_attr` runs (:368-369) and the error is returned, so `xfs_inode_from_disk` fails (:265-268 destroys the data fork): the whole inode read fails EFSCORRUPTED, not only the attributes.

## check: extent size hint (xfs_inode_validate_extsize)
- `xfs_inode_validate_extsize` (linux:fs/xfs/libxfs/xfs_inode_buf.c:829), called from the verifier for every version (:739), flags = di_flags. Fails (inode read EFSCORRUPTED) on: EXTSIZE or EXTSZINHERIT flag on a mode that is not directory/regular (:877); EXTSIZE on non-regular (:880); EXTSZINHERIT on non-directory (:883); a flag set with extsize 0 (:886); mode != 0, no flag, extsize != 0 (:890); `extsize` bytes not a multiple of the block size (rextsize*blocksize if REALTIME is set on this inode) (:893; the historic gap in the comment :846-870: a directory with RTINHERIT is checked against the data block size); extsize > `XFS_MAX_BMBT_EXTLEN` (:896); not REALTIME and extsize > sb_agblocks/2 (:899).

## check: COW extent size hint (xfs_inode_validate_cowextsize)
- `xfs_inode_validate_cowextsize` (linux:fs/xfs/libxfs/xfs_inode_buf.c:919), v3 inodes only, skipped for the zoned rtrmap case (:764). Fails on: COWEXTSIZE flag2 without reflink (:952); flag on a mode not dir/reg (:955); flag with cowextsize 0 (:958); mode != 0, no flag, cowextsize != 0 (:962); not a multiple of the block size (rextsize*blocksize if REALTIME) (:965); > XFS_MAX_BMBT_EXTLEN (:968); not REALTIME and > agblocks/2 (:971).

## check: metadir inode (xfs_dinode_verify_metadir)
- `xfs_dinode_verify_metadir` (linux:fs/xfs/libxfs/xfs_inode_buf.c:535), when flags2 has METADATA (:782): fs needs metadir; version >= 3; `di_metatype >= XFS_METAFILE_MAX`; nrext64 pad / flushiter zero rules (:553-556); mode must be directory or regular (:559); `mode & 0777` == 0 (:563); dmevmask/dmstate 0 (:567); uid and gid 0 (:574); mandatory flag sets `XFS_METADIR_DIFLAGS` (dirs) or `XFS_METAFILE_DIFLAGS` (regular) (:578-584); DAX flag2 clear (:587). Failure: inode read EFSCORRUPTED. Mount-time lookup of these inodes: `xfs_trans_metafile_iget` (linux:fs/xfs/xfs_icache.c:842) maps EFSCORRUPTED/EINVAL, nlink 0, wrong type or metatype to "metadata inode ... is corrupt", EFSCORRUPTED (:880-883).

## check: v1 inode (di_version 1)
- Accepted by the buffer verifier only on a non-v3 fs (`xfs_dinode_good_version`, inode_buf.h:48-52). `xfs_dinode_verify` has no v1 refusal (:633 distinguishes v2 only). At load, a v1 inode is converted in memory: nlink = the be16 at 6:2 (named `di_metatype`, formerly `di_onlink`), `i_projid = 0` (inode_buf.c:213-216); `xfs_inode_to_disk` always writes version 2 (:368). A v1 inode on a v5 fs is refused by the buffer verifier (cluster-wide). v1 occurs only on IRIX/pre-2.6 images: built by field edit; IRIX origin in `notes`. Whether a read-only mount rewrites it: `unobserved`.

## check: free inode and the allocated-state check (xfs_iget_check_free_state)
- `xfs_iget_check_free_state` (linux:fs/xfs/xfs_icache.c:417): normal lookup (no CREATE): mode == 0 -> -ENOENT (:444-445), so a stat of a free inode number is ENOENT, not corruption; the create path (XFS_IGET_CREATE): mode != 0 or nblocks != 0 -> EFSCORRUPTED (:421-439), AG marked sick.
- A free inode in the inobt but with non-zero di_mode: trusted lookups do not consult the inobt (see xfs_imap), so it reads as allocated; the allocator trips on it only at create (above).

## check: inode location (xfs_imap) and untrusted inode numbers
- `xfs_iget`: ino outside existing AGs (`xfs_verify_ino`, linux:fs/xfs/libxfs/xfs_types.c:100) -> -EINVAL (icache.c:778).
- `xfs_imap` (linux:fs/xfs/libxfs/xfs_ialloc.c:2456): agbno >= AG block count, or ino != `xfs_agino_to_ino(agino)` -> -EINVAL (:2479-2481). Without UNTRUSTED: blocks_per_cluster == 1 -> arithmetic; `inoalign_mask` set -> arithmetic from the aligned chunk start (:2514-2534), so the inobt is NOT read; only when neither holds does `xfs_imap_lookup` (:2393) run. With XFS_IGET_UNTRUSTED (root inode at mount, xfs_mount.c:1070; bulkstat; NFS handles): always `xfs_imap_lookup`: read AGI, inobt LE lookup, `xfs_inobt_get_rec` (checks the record, below), no record or record not covering the agino -> -EINVAL (:2428-2440), inode marked free in `ir_free` -> -EINVAL (:2443-2445).
- Sparse chunks: whether a trusted lookup of an inode in a hole is rejected before the cluster read is `unobserved` (no holemask test in the lines read, ialloc.c:2514-2545).

## check: root inode at mount
- `xfs_mountfs` (linux:fs/xfs/xfs_mount.c:1070): `xfs_iget(sb_rootino, UNTRUSTED)`; failure -> warn "Failed to read root inode", mount refused with that error (EINVAL if not allocated in the inobt, EFSCORRUPTED from the verifiers) (:1072-1077). Root not a directory (`XFS_IS_CORRUPT`) -> EFSCORRUPTED, mount refused (:1081-1085).
- rootino is not recomputed at mount: `xfs_ialloc_calc_rootino` (linux:fs/xfs/libxfs/xfs_ialloc.c:3073) is used for the stripe-alignment mount option (`xfs_check_new_dalign`, xfs_mount.c:265-291: warns, skips the sb update, mount continues) and by mkfs/repair. A wrong sb_rootino that names a valid allocated directory mounts. sb-level validity of sb_rootino: sb trace (`unobserved` here).

## check: superblock inode geometry (feeds every inode check)
- `xfs_validate_sb_common` (linux:fs/xfs/libxfs/xfs_sb.c:626-650): `sb_inodesize` in [256, 2048] (`XFS_DINODE_MIN/MAX_SIZE`, format.h:1081-1084), `inodesize == 1 << inodelog`, `sb_inopblock == howmany(blocksize, inodesize)`, `blocklog - inodelog == inopblog`, `sb_imax_pct <= 100` -> "SB sanity check failed", EFSCORRUPTED, mount refused. Then `switch (sb_inodesize)` allows only 256, 512, 1024, 2048, else -ENOSYS (sb.c:732-741): a 128-byte inode size is refused.
- Counters: primary sb `sb_ifree > sb_icount` or bad icount -> EFSCORRUPTED (sb.c:339-345).
- Sparse inodes (v5): `sb_inoalignmt` must equal `XFS_INODES_PER_CHUNK * inodesize >> blocklog` else -EINVAL (sb.c:539-548); non-zero `sb_spino_align` must be <= inoalignmt and divide it, else -EINVAL (:551-559); non-sparse fs with `sb_spino_align != 0` -> -EINVAL (:560-564). At mount, a sparse fs requires `sb_spino_align == cluster size in fs blocks` else -EINVAL, mount refused (xfs_mount.c:945-954).
- Feature bits: incompat BIGTIME, NREXT64, ro-compat FINOBT, INOBTCNT feed `xfs_has_bigtime`, `xfs_has_large_extent_counts`, `xfs_has_finobt`, `xfs_has_inobtcounts` (sb.c:160-179). Unknown-bit handling: sb trace (`unobserved` here).

## check: timestamps (legacy and bigtime)
- `xfs_inode_from_disk_ts` (linux:fs/xfs/libxfs/xfs_inode_buf.c:161): the format is chosen by the inode's own flags2 BIGTIME bit (`xfs_dinode_has_bigtime`, format.h:1244: version >= 3 and flag set), not by the fs feature. Bigtime: be64 nanoseconds since 1901-12-13; sec = ondisk/1e9 - `XFS_BIGTIME_EPOCH_OFFSET` (2^31), nsec = remainder (inode_buf.c:148-157, format.h:854); maximum `XFS_BIGTIME_TIME_MAX` (format.h:830). Legacy: be32 sec cast to signed int, be32 nsec cast to int (:172-173).
- No range check: legacy nsec above 999999999 (or negative) and any bigtime value are accepted silently by the verifier and loader (how the VFS reports an out-of-range nsec: `unobserved`). A bigtime flag on a fs without the BIGTIME feature is refused (verifier step 15); a legacy inode on a bigtime fs is read as legacy (mixed state is valid). The mount sets VFS limits by `xfs_has_bigtime` (linux:fs/xfs/xfs_super.c:1919-1921).
- crtime exists for v3 only (inode_buf.c:251-254).

## check: nrext64 (large extent counters)
- Verifier: `xfs_dinode_verify_nrext64` (linux:fs/xfs/libxfs/xfs_inode_buf.c:513), above. Counter layouts: with the flag di_big_nextents (24:8) and di_big_anextents (32-bit), the pad zeroed; without it di_nextents and di_anextents (`xfs_inode_to_disk_iext_counters`, inode_buf.c:302-318). Reader accessors `xfs_dfork_data_extents` / `xfs_dfork_attr_extents`: definition line `unobserved`.
- The flag on an inode of a fs without NREXT64, or a non-zero `di_nrext64_pad` / `di_v3_pad`: inode read EFSCORRUPTED (:518-525).

## check: inobt and finobt block verifier (xfs_inobt_verify)
- Ops: inobt `xfs_inobt_buf_ops` (magic IABT / IAB3), finobt (FIBT / FIB3) (linux:fs/xfs/libxfs/xfs_ialloc_btree.c:364-375, same verify functions). Read verifier `xfs_inobt_read_verify` (:328): v5 CRC mismatch (`xfs_btree_agblock_verify_crc`, btree.c:458) -> EFSBADCRC and nothing else; else `xfs_inobt_verify` (:291) -> EFSCORRUPTED on:
  1. magic wrong for the fs version and tree (`xfs_verify_magic`, :299): a v5 fs accepts only IAB3 (FIB3), a v4 only IABT (FIBT).
  2. v5: `xfs_btree_agblock_v5hdr_verify` (btree.c:4913): uuid != sb_meta_uuid, `bb_blkno` != the buffer daddr, `bb_owner` != AG number (only when the buffer has a perag, not during growfs or recovery) (:4920-4927).
  3. `bb_level >= inobt_maxlevels` (:319-321).
  4. `xfs_btree_agblock_verify` (btree.c:4938): `bb_numrecs > inobt_mxr[level != 0]` (:4950); left or right sibling not NULLAGBLOCK and not a valid AG block (`xfs_btree_check_agblock_siblings`, :4955-4959).
- The verifier checks no record content, key order, or tree height against the AGI.
- Each failure marks the AG sick; the failing operation returns EFSCORRUPTED. Trusted lookups of allocated inodes do not read the inobt (see xfs_imap), so a bad inobt affects UNTRUSTED lookups (root inode at mount: mount refused), allocation, free and bulkstat walks.

## check: inobt record (xfs_inobt_check_irec)
- `xfs_inobt_get_rec` (linux:fs/xfs/libxfs/xfs_ialloc.c:158) decodes (`xfs_inobt_btrec_to_irec`, :76-92) and calls `xfs_inobt_check_irec` (:113); failure -> warn "inobt record corruption in AG", mark sick, EFSCORRUPTED (`xfs_inobt_complain_bad_rec`, :136-152). Checks: `ir_startino` and `startino + 63` valid aginos in the AG (`xfs_verify_agino`) (:118-122); `ir_count` outside [4, 64] (XFS_INODES_PER_HOLEMASK_BIT = 4) (:123); `ir_freecount > 64` (:126); `xfs_inobt_rec_freecount(irec) != ir_freecount` (:129): popcount of `ir_free`, masked by the allocmask of holemask when sparse (:101-108).
- Decoding by feature (:76-92): with sparseinodes the 4 bytes at offset 4 are holemask (16 bit) + count (8) + freecount (8); without it a be32 freecount, holemask forced to `XFS_INOBT_HOLEMASK_FULL` (0), count 64.
- Not checked here: `ir_startino` chunk alignment; `ir_count == 64 - 4*popcount(holemask)`; ir_free bits of hole inodes; record order or overlap (scrub/repair only).
- Runs only on paths that read a record through `xfs_inobt_get_rec` (imap lookup, allocator, free, bulkstat); the root inode lookup at mount goes through it.

## check: AGI verifier (inode btree roots and counters)
- `xfs_agi_verify` (linux:fs/xfs/libxfs/xfs_ialloc.c:2634); read verifier :2683 (v5 CRC -> EFSBADCRC, else EFSCORRUPTED): v5: uuid, lsn (:2644-2649); magic (:2654); `agi_versionnum` (:2656); `xfs_validate_ag_length` (:2659); `agi_level` outside [1, inobt_maxlevels] (:2663); with finobt `agi_free_level` outside [1, maxlevels] (:2667); each `agi_unlinked[i]` not NULLAGINO and not a valid inode number (:2672-2677).
- Not verified here: agi_count, agi_freecount, agi_root, agi_newino, agi_dirino against the btrees; `agi_iblocks` and `agi_fblocks` (INOBTCNT): no reader verifier found; consistency is scrub/repair (`unobserved` as a mount check).
- The AGI is read per AG by `xfs_ialloc_read_agi` (:2764; sets pagi_count/pagi_freecount :2783-2786); a failing AGI buffer fails the operation (mount path `unobserved`).

## check: sparse inode chunk handling
- Sparse chunks exist only with the SPINODES incompat bit (v5). Record decode above; geometry checks in the superblock section. Allocation (`xfs_ialloc_ag_alloc`, linux:fs/xfs/libxfs/xfs_ialloc.c:694, `xfs_align_sparse_ino` :448) belongs to the writer trace. The reader only decodes records and applies `xfs_inobt_rec_freecount`.
- On a non-sparse fs the decode forces count 64 / holemask 0 (:91-92); stray holemask bytes are the high half of a be32 freecount, so freecount > 64 fails check_irec.

## check: finobt and inobtcount presence
- `xfs_has_finobt` selects whether the AGI free root/level are verified (ialloc.c:2667) and which trees the allocator uses; a fs without FINOBT has no finobt reader. Finobt content is never cross-checked against the inobt by the reader (scrub/repair only).
- INOBTCNT: `xfs_has_inobtcounts` governs `agi_iblocks`/`agi_fblocks`; no reader verification found.
