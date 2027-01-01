# Trace: kernel realtime reader (linux v7.3, fs/xfs)

Pointers: `linux:fs/xfs/<path>:<line> <symbol>`. Outcomes: REFUSE-MOUNT (mount fails), EFSCORRUPTED (error to the caller; verifier failures return -EFSCORRUPTED or -EFSBADCRC on the buffer read, the caller decides), RECOVER (reader recomputes in memory), SILENT (no check). `unobserved` = not settled by the code read.

Note on stub pointers: `xfs_validate_sb_rtextsize` does not exist in v7.3; the checks are in `xfs_validate_rt_geometry` (linux:fs/xfs/libxfs/xfs_sb.c:278), called from `xfs_validate_sb_common` at linux:fs/xfs/libxfs/xfs_sb.c:707. Several other stub lines (xfs_dquot_buf.c:504, xfs_inode_buf.c metadir lines) do not belong to the rt readers; this trace uses the lines read. The superblock verifier runs at mount on the primary sb; whether backup sbs are verified: `unobserved`. Failures of `xfs_validate_sb_common` (-EFSCORRUPTED or -EINVAL) refuse the mount.

## check: sb rt geometry (xfs_validate_rt_geometry)
- Called after the generic sb sanity checks: failure prints "realtime [zeroed ]geometry check failed", -EFSCORRUPTED, REFUSE-MOUNT (linux:fs/xfs/libxfs/xfs_sb.c:707 xfs_validate_sb_common).
- Non-zoned: `sb_rextsize*sb_blocksize` above XFS_MAX_RTEXTSIZE (1 GiB) or below XFS_MIN_RTEXTSIZE (4 KiB) fails (linux:fs/xfs/libxfs/xfs_sb.c:286 xfs_validate_rt_geometry; constants linux:fs/xfs/libxfs/xfs_format.h:1312,1314). The same range is also in the generic sanity condition, notice "SB sanity check failed", -EFSCORRUPTED (linux:fs/xfs/libxfs/xfs_sb.c:~640 xfs_validate_sb_common), which fires first, also for zoned.
- Zoned v5: `sb_rextsize != 1` fails (linux:fs/xfs/libxfs/xfs_sb.c:282).
- `sb_rblocks == 0`: any of `sb_rextents`, `sb_rbmblocks`, `sb_rextslog`, `sb_frextents` non-zero fails (linux:fs/xfs/libxfs/xfs_sb.c:291-294). All zero: pass.
- `sb_rblocks != 0`: fails if `sb_rextents == 0`, `sb_rextents != sb_rblocks / sb_rextsize` (integer division: a non power-of-two rextsize and a ragged tail pass, the tail is unused), `sb_rextslog != xfs_compute_rextslog(sb_rextents)`, or `sb_rbmblocks != xfs_expected_rbmblocks` (linux:fs/xfs/libxfs/xfs_sb.c:299-302; helper at linux:fs/xfs/libxfs/xfs_sb.c:~262 xfs_expected_rbmblocks: 0 for zoned, else ceil(extents per rbm / bits per bitmap block)).
- Zoned v5: `sb_rextents % sb_rgextents != 0` fails (linux:fs/xfs/libxfs/xfs_sb.c:305-314).
- Applies to v4 and v5 alike (no version guard except the zoned parts).

## check: sb rtgroups (xfs_validate_sb_rtgroups)
- Runs only for v5 with INCOMPAT_METADIR (linux:fs/xfs/libxfs/xfs_sb.c:~567 xfs_validate_sb_common); first `sb_pad` must be zero ("Metadir superblock padding fields must be zero.", -EINVAL, linux:fs/xfs/libxfs/xfs_sb.c:567 memchr_inv). All failures below: warning, -EINVAL, REFUSE-MOUNT.
- `sb_rextsize == 0` (linux:fs/xfs/libxfs/xfs_sb.c:408); `sb_rgextents > XFS_MAX_RGBLOCKS / sb_rextsize` (XFS_MAX_RGBLOCKS = 2^31-1; linux:fs/xfs/libxfs/xfs_sb.c:414, linux:fs/xfs/libxfs/xfs_format.h:751); `sb_rgextents < XFS_MIN_RGEXTENTS` (2; linux:fs/xfs/libxfs/xfs_sb.c:422, linux:fs/xfs/libxfs/xfs_format.h:752); `sb_rgcount > XFS_MAX_RGNUMBER` (0xffffffff on a 32-bit field, so the test cannot fire; linux:fs/xfs/libxfs/xfs_sb.c:430, linux:fs/xfs/libxfs/xfs_format.h:753); `ceil(sb_rextents / sb_rgextents) != sb_rgcount` (linux:fs/xfs/libxfs/xfs_sb.c:436); EXCHRANGE incompat bit missing (linux:fs/xfs/libxfs/xfs_sb.c:444); `sb_rgblklog != xfs_highbit64(rgextents*rextsize - 1) + 1` (linux:fs/xfs/libxfs/xfs_sb.c:451, helper linux:fs/xfs/libxfs/xfs_sb.c:391 xfs_compute_rgblklog). An exact power of two gives log2, a non-power rounds up.
- This check runs before the geometry check, so rextsize 0 on a METADIR fs is caught here first.

## check: sb zoned (xfs_validate_sb_zoned)
- Runs for v5 with INCOMPAT_ZONED, as a separate `if` after the METADIR block, not nested in it (linux:fs/xfs/libxfs/xfs_sb.c:578 xfs_validate_sb_common). Failures: warning, -EINVAL, REFUSE-MOUNT.
- `sb_frextents != 0` (linux:fs/xfs/libxfs/xfs_sb.c:467); `sb_rtstart != 0 && sb_rtstart < sb_dblocks` (linux:fs/xfs/libxfs/xfs_sb.c:472-473); `sb_rtreserved != 0 && sb_rtreserved >= sb_rblocks` (linux:fs/xfs/libxfs/xfs_sb.c:479). `sb_rtstart == 0` is the separate-rt-device form; non-zero is the rt section after the data section on one device (linux:fs/xfs/xfs_super.c:~622, `unobserved` in detail).
- ZONED without METADIR: no sb-level combination check found in `xfs_validate_sb_common`; the mount-time check (`check: zoned mount`) refuses it. ZONE_GAPS without ZONED: no check found; the bit is only read as `has_daddr_gaps` when METADIR is set (linux:fs/xfs/libxfs/xfs_sb.c:1221 xfs_sb_mount_common_rgeom). Outcome SILENT; whether `xfs_sb_good_version` rejects it: `unobserved`.

## check: external rt device present and size (xfs_rtmount_init, xfs_rt_check_size)
- `sb_rblocks != 0` and no rt device: "Filesystem has a realtime volume, use rtdev=device option", -ENODEV, REFUSE-MOUNT (linux:fs/xfs/xfs_rtalloc.c:1586 xfs_rtmount_init; called from linux:fs/xfs/xfs_mount.c:966).
- Then computes `m_rsumblocks` via xfs_rtsummary_blockcount and reads the last rt block: `xfs_rt_check_size(mp, sb_rblocks - 1)` reads one fs block at `sb_rtstart + (rblocks-1)` with `xfs_buf_read_uncached`; failure "cannot read last RT device sector" (a device shorter than rblocks fails), REFUSE-MOUNT; daddr overflow -> -EFBIG (linux:fs/xfs/xfs_rtalloc.c:1375 xfs_rt_check_size).
- `sb_rblocks == 0`: returns 0 at once; an rtdev= given is not checked here (whether `xfs_open_devices` rejects an unused rtdev: `unobserved`, linux:fs/xfs/xfs_super.c not read).
- Data and log device size checks ("filesystem size mismatch detected", -EFBIG) are in linux:fs/xfs/xfs_mount.c:402 xfs_check_sizes.

## check: rt bitmap and summary buffer verifier (xfs_rtbuf_verify_read)
- Only when `xfs_has_rtgroups`; otherwise `verify_read` returns at once: SILENT; the bitmap/summary blocks of a v4 or non-rtgroups v5 fs are raw words with no header and no check (linux:fs/xfs/libxfs/xfs_rtbitmap.c:60 xfs_rtbuf_verify_read, :34 xfs_rtbuf_verify).
- With rtgroups, in this order: (1) `xfs_log_check_lsn(rt_lsn)` fails (lsn ahead of the log); (2) CRC over the block at XFS_RTBUF_CRC_OFF fails; (3) `xfs_rtbuf_verify`: rt_magic not XFS_RTBITMAP_MAGIC / XFS_RTSUMMARY_MAGIC for the buffer type, no rtgroups, no CRC feature, `rt_uuid != sb_meta_uuid`, `rt_blkno != daddr of the buffer`. Any failure: `xfs_verifier_error(-EFSCORRUPTED)` to the caller of the buffer read (linux:fs/xfs/libxfs/xfs_rtbitmap.c:60-80). A bad CRC is -EFSCORRUPTED here (not EFSBADCRC). `rt_owner` is not compared by the verifier.
- When read: first bitmap or summary access (allocation, free, `xfs_rtalloc_reinit_frextents`, statfs refresh), not for the clean-mount path; other mount-time scans: `unobserved`. Block index at or beyond `sb_rbmblocks` (bitmap) or `m_rsumblocks` (summary): -EFSCORRUPTED, group marked sick (linux:fs/xfs/libxfs/xfs_rtbitmap.c:232 xfs_rtbitmap_read_buf, :247 xfs_rtsummary_read_buf).
- Write verify refuses to write a bad block (linux:fs/xfs/libxfs/xfs_rtbitmap.c:84 xfs_rtbuf_verify_write).

## check: sb_frextents vs bitmap (xfs_rtalloc_reinit_frextents)
- Mount-time: if `xfs_has_realtime && !xfs_has_zoned && !xfs_is_clean` (the log was recovered) the reader recounts all free extents from the bitmap and overwrites `sb_frextents` in memory (RECOVER); a bitmap read error aborts the mount with that error (linux:fs/xfs/xfs_mount.c:563; linux:fs/xfs/xfs_rtalloc.c:1620 xfs_rtalloc_reinit_frextents).
- On a clean fs the on-disk value is used as is: SILENT, a wrong `sb_frextents` is not detected by the kernel. Non-zero on zoned: see sb zoned.
- Rt summary vs bitmap: the kernel does not cross-check; effects of wrong summary counts at allocation: `unobserved` (linux:fs/xfs/libxfs/xfs_rtbitmap.c:599 xfs_rtmodify_summary_int not read in detail).

## check: rt metadir inodes (xfs_rtmount_inodes, xfs_rtginode_load)
- At mount, `xfs_rtmount_inodes` for rtgroups with `sb_rgcount > 0` first loads the `rtgroups` directory (`xfs_rtginode_load_parent`): no metadir inode -> -EFSCORRUPTED; directory missing or wrong type from `xfs_metadir_load`; an error fails the mount "failed to read RT inodes", REFUSE-MOUNT (linux:fs/xfs/xfs_rtalloc.c:1706 xfs_rtmount_inodes; linux:fs/xfs/libxfs/xfs_rtgroup.c:592 xfs_rtginode_load_parent; linux:fs/xfs/xfs_mount.c:1095).
- For each group and each inode type `xfs_rtmount_rtg` loads it and reads its extent maps (linux:fs/xfs/xfs_rtalloc.c:1660 xfs_rtmount_rtg).
- Required inodes (`xfs_rtginode_enabled`): bitmap and summary if `xfs_has_nonzoned`; rmap if `xfs_has_rmapbt`; refcount if `xfs_has_reflink` (linux:fs/xfs/libxfs/xfs_rtgroup.c:344-390 xfs_rtginode_ops). Feature off: the inode is not loaded and not checked: SILENT, an extra inode present is ignored by the kernel reader (linux:fs/xfs/libxfs/xfs_rtgroup.c:447 xfs_rtginode_load `return 0`).
- Without rtgroups: bitmap and summary come from `sb_rbmino` and `sb_rsumino` via `xfs_trans_metafile_iget` with the metafile type; rmap and refcount are not loaded (linux:fs/xfs/libxfs/xfs_rtgroup.c:453-470 xfs_rtginode_load).
- Missing, wrong type: error from `xfs_metadir_load` (sick mark on a metadata error); data fork format not in `fmt_mask` (bitmap/summary: extents or btree; rmap/refcount: META_BTREE) -> -EFSCORRUPTED; `i_projid != rgno` -> -EFSCORRUPTED (linux:fs/xfs/libxfs/xfs_rtgroup.c:485-500 xfs_rtginode_load). All REFUSE-MOUNT.

## check: rtsb (xfs_rtsb_read_verify)
- The rtsb is read from rtgroup 0 of an rtgroups fs (`xfs_has_rtsb`; min block = rextsize in rgno 0, linux:fs/xfs/libxfs/xfs_rtgroup.c:41 xfs_rtgroup_min_block). Read verify order: CRC at XFS_RTSB_CRC_OFF (fail -> -EFSBADCRC); then `xfs_rtsb_verify_all` (fail -> -EFSCORRUPTED): bad magic XFS_RTSB_MAGIC, `rsb_pad != 0`, any non-zero byte after the struct to the end of the fs block, `rsb_fname != sb_fname`, `rsb_uuid != sb_uuid`, `rsb_meta_uuid != sb_meta_uuid` (linux:fs/xfs/libxfs/xfs_rtgroup.c:608 xfs_rtsb_verify_common, :627 xfs_rtsb_verify_all, :649 xfs_rtsb_read_verify).
- Whether and when the mount reads the rtsb, and what a failure does (refuse or continue): `unobserved` (the caller was not traced; the rtsb is rewritten by `xfs_update_rtsb` after label/uuid changes, linux:fs/xfs/libxfs/xfs_rtgroup.c:~690).
- An rtgroups fs whose rtsb block is zero: magic mismatch (CRC of zeros fails first), error if read.

## check: rtgroup geometry (xfs_rtgroup_extents)
- Group `rgno` has `sb_rgextents` extents except the last, which has `rextents - rgno*rgextents` (the shorter tail); block count = extents*rextsize (linux:fs/xfs/libxfs/xfs_rtgroup.c:53 __xfs_rtgroup_extents, :76 xfs_rtgroup_calc_geometry). Group 0 starts at block `rextsize` when the rtsb exists. Per-group bitmap size: `xfs_rtbitmap_blockcount` over the group extents (linux:fs/xfs/libxfs/xfs_rtbitmap.c:~1290 xfs_rtbitmap_bitcount, :~1322 xfs_rtbitmap_blockcount); the formula in detail: `unobserved`.
- Mount-time group geometry from the sb: `rgs->blocks = rgextents*rextsize`, `blklog = sb_rgblklog`, `start_fsb = sb_rtstart`, `has_daddr_gaps` if ZONE_GAPS (linux:fs/xfs/libxfs/xfs_sb.c:1215-1223 xfs_sb_mount_common_rgeom). SILENT.

## check: rtrmapbt block verifier (xfs_rtrmapbt_verify)
- Read verify: CRC fail -> -EFSBADCRC; else `xfs_rtrmapbt_verify` fail -> -EFSCORRUPTED (linux:fs/xfs/libxfs/xfs_rtrmap_btree.c:242 xfs_rtrmapbt_verify, :266 xfs_rtrmapbt_read_verify). Checks in order: magic (XFS_RTRMAP_CRC_MAGIC), `xfs_has_rmapbt`, long-format v5 header (`xfs_btree_fsblock_v5hdr_verify`, owner XFS_RMAP_OWN_UNKNOWN = any), `bb_level > m_rtrmap_maxlevels`, `xfs_btree_fsblock_verify` (numrecs against `m_rtrmap_mxr[level != 0]`, siblings in range).
- Record contents (ordering, extent beyond the group, overlaps) are not checked by the verifier; they are checked by xfs_repair and scrub; kernel use of a bad record: `unobserved`.
- Inode-root form: the root lives in the inode fork (META_BTREE format); `xfs_rtrmapbt_maxlevels_ondisk` bounds cursors (linux:fs/xfs/libxfs/xfs_rtrmap_btree.c:698, :553); the inode verifier for the root (`xfs_dinode_verify_fork` META_BTREE) was not read: `unobserved`.
- When read: rmap queries (zoned mount via `xfs_rtrmap_highest_rgbno`; reflink/rmap operations). A non-zoned mount does not scan the rtrmap: SILENT until used.

## check: rtrefcountbt block verifier (xfs_rtrefcountbt_verify)
- As the rtrmapbt: CRC (-EFSBADCRC), magic XFS_RTREFC_CRC_MAGIC, `xfs_has_reflink`, v5 header, `level >= m_rtrefc_maxlevels` (the rtrmapbt test is `>`), `xfs_btree_fsblock_verify` (linux:fs/xfs/libxfs/xfs_rtrefcount_btree.c:187 xfs_rtrefcountbt_verify). -EFSCORRUPTED.
- Records with refcount 0, above the maximum, out of order or overlapping: not checked by the verifier; kernel behaviour at use `unobserved`. Inode-root bounds: `unobserved` (maxlevels_ondisk linux:fs/xfs/libxfs/xfs_rtrefcount_btree.c:482).

## check: rt inode extent size hint (xfs_inode_validate_extsize)
- For an inode with XFS_DIFLAG_REALTIME the hint must be a multiple of `sb_rextsize` blocks (non-rt: of the block size), else `__this_address`, and the inode read fails with -EFSCORRUPTED (linux:fs/xfs/libxfs/xfs_inode_buf.c:829 xfs_inode_validate_extsize, rt branch at :872). Also: hint flag only on regular files, inherit flag only on dirs, a flagged hint of 0, non-zero extsize without a flag on a live inode, `extsize > XFS_MAX_BMBT_EXTLEN`, and (non-rt) `extsize > sb_agblocks/2` all fail.
- A directory with both RTINHERIT and EXTSZINHERIT and a misaligned hint is accepted (historic gap, comment at linux:fs/xfs/libxfs/xfs_inode_buf.c:846-870): SILENT for directories; a new regular rt file inheriting it fails at the next cluster buffer verify. RT flag on with no rt volume (`sb_rblocks` 0): `unobserved`, no check seen.

## check: zoned mount (xfs_mount_zones)
- Order (linux:fs/xfs/xfs_zone_alloc.c:1383 xfs_mount_zones), all REFUSE-MOUNT: no rt device -> -EINVAL "RT device missing."; not rtgroups or not rmapbt -> -EFSCORRUPTED "invalid flag combination."; `sb_rextsize != 1` -> -EFSCORRUPTED; `sb_rgcount < XFS_MIN_ZONES` -> -EFSCORRUPTED (linux:fs/xfs/libxfs/xfs_zones.h:24 XFS_MIN_ZONES = XFS_RESERVED_ZONES+1; the value of XFS_RESERVED_ZONES not read: `unobserved`).
- Zoned has no bitmap or summary inodes (`xfs_has_nonzoned` false); the rtrmapbt is the space accounting (linux:fs/xfs/libxfs/xfs_rtgroup.c:344-362 xfs_rtginode_ops).

## check: zoned open-zone limit (xfs_calc_open_zones, xfs_finish_spurious_open_zones)
- `m_max_open_zones` from the mount option, else the device limit, else XFS_DEFAULT_MAX_OPEN_ZONES (128); below XFS_MIN_OPEN_ZONES (XFS_OPEN_GC_ZONES+1) -> -EIO "need at least %u open zones", REFUSE-MOUNT; clamped down to the device limit and to `xfs_max_open_zones` (min of (rgcount - MIN_ZONES)/2 + 1 + OPEN_GC_ZONES and rgcount/4, at least MIN_OPEN_ZONES): RECOVER, info message (linux:fs/xfs/xfs_zone_alloc.c:1202 xfs_calc_open_zones, :1164 xfs_max_open_zones; linux:fs/xfs/libxfs/xfs_zones.h:31,38).
- More zones open than the limit after init: the fullest conventional open zone is marked full (`oz_written = rtg_blocks`) until under the limit (RECOVER, in memory); if none can be finished -> -EINVAL "too many open zones", REFUSE-MOUNT (linux:fs/xfs/xfs_zone_alloc.c:1351 xfs_finish_spurious_open_zones).

## check: zoned write pointer and used counter (xfs_query_write_pointer, xfs_init_zone)
- Per rtgroup (linux:fs/xfs/xfs_zone_alloc.c:1289 xfs_report_zones). Write pointer: on a zoned block device from the hardware zone report (start mismatch -> -EFSCORRUPTED; `xfs_validate_blk_zone` failure -> -EFSCORRUPTED; a sequential-required zone uses the hardware pointer); a conventional zone or non-zoned device (an image file, loop) derives it from the rtrmap: highest recorded rgbno + 1, or 0 if none (linux:fs/xfs/xfs_zone_alloc.c:1039 xfs_query_write_pointer). Rules of `xfs_validate_blk_zone`: `unobserved` (linux:fs/xfs/libxfs/xfs_zones.c not read).
- `xfs_init_zone` (linux:fs/xfs/xfs_zone_alloc.c:1086), all -EFSCORRUPTED with a warning, REFUSE-MOUNT: write pointer > group extents; `used` (the rmap inode's `i_used_blocks`) > group extents; used > write pointer; write pointer 0 with used != 0.
- Choices: write pointer == group blocks and used == 0 (power loss before the reset): the reader finishes the reset (`xfs_zone_gc_reset_sync`) and treats the zone as empty (RECOVER, a device write; effect on a plain image file `unobserved`); write pointer 0: empty and free; 0 < wp < blocks: open zone (`xfs_init_open_zone`); wp == blocks and used < blocks: full, reclaimable.
- A device write pointer disagreeing with the rmap-derived one: on a zoned device the hardware value wins and the rmap is not consulted; the rmap path is for conventional zones only. No further check: SILENT.

## check: zoned free counters
- `XC_FREE_RTAVAILABLE` and `XC_FREE_RTEXTENTS` are set from the zone scan (`iz.available`, `iz.available + iz.reclaimable`), not from `sb_frextents` (linux:fs/xfs/xfs_zone_alloc.c:1383 xfs_mount_zones).
- Garbage collection (`xfs_zone_gc_mount`, linux:fs/xfs/xfs_zone_gc.c:212 xfs_zone_gc_data_alloc): on-disk results (moved extents, reset zones) are written at run time; mount-only effects `unobserved`.

## check: mkfs-only items (no reader code)
- Zoned mkfs refusals (reflink, rextsize set, missing metadir; rtinherit default) are in mkfs.xfs, not in the kernel reader: no kernel check. Grow-rt (`xfs_growfs_rt`, linux:fs/xfs/xfs_rtalloc.c:1404) is a writer path, not traced here. RTINHERIT directories: used by the allocator at file create, not a reader check: `unobserved`.
