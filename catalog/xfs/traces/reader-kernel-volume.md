# Trace: reader-kernel-volume (Linux v7.3, fs/xfs)

Pointers: `linux:fs/xfs/<path>:<line> <symbol>`. "~" = within a few lines. EFSCORRUPTED is -EUCLEAN; EFSBADCRC is a distinct code that `xfs_readsb` turns into EFSCORRUPTED (linux:fs/xfs/xfs_mount.c:189 xfs_readsb). Mount errno seen from user space is `unobserved`; the in-kernel code is given.
No older era was asked for; older forms are `unobserved`. Standard host: CONFIG_XFS_SUPPORT_V4 and ASCII_CI on, CONFIG_XFS_DEBUG off (DEBUG-only blocks, e.g. linux:fs/xfs/libxfs/xfs_alloc.c:3448 xfs_alloc_read_agf, do nothing).
"Mount refused" = `xfs_fs_fill_super` fails, so the mount call fails. A verifier failure on a read leaves the buffer in error and the caller returns that error.

## mount path: order of the superblock and volume checks
1. `xfs_readsb` (linux:fs/xfs/xfs_mount.c:157): reads sector 0 (daddr 0) with the device sector size and no verifier; magic != XFSB -> -EINVAL "Invalid superblock magic number" (:203); device sector size > sb_sectsize -> -ENOSYS (:213); then re-reads `sb_sectsize` bytes with `xfs_sb_buf_ops` (:221-229), so the CRC and every sb check below see a buffer of exactly one XFS sector. Then `xfs_sb_version_to_features` (:232) builds m_features.
2. `xfs_finish_flags` (linux:fs/xfs/xfs_super.c:1792, content `unobserved` except the READONLY check below) and `xfs_setup_devices` (:1796).
3. fill_super gates (linux:fs/xfs/xfs_super.c:1806-1850 xfs_fs_fill_super): V4 refused without CONFIG_XFS_SUPPORT_V4 (-EINVAL), else warn once; ASCII-CI (BORGBIT) refused without CONFIG_XFS_SUPPORT_ASCII_CI (-EINVAL), else warn once; NEEDSREPAIR without norecovery -> -EFSCORRUPTED; `sb_inprogress` -> -EFSCORRUPTED "Offline file system operation in progress!"; blocksize > PAGE_SIZE needs v5 (else -ENOSYS) and <= max folio size (:1852-1869); `xfs_sb_validate_fsb_count` of dblocks and rblocks (-EFBIG, linux:fs/xfs/xfs_mount.c:134).
4. `xfs_mountfs` (linux:fs/xfs/xfs_mount.c:836): features2 fix-up, dalign, maxlevels, `xfs_check_sizes`, perag init, log mount, root inode (details below).

## check: superblock read verifier entry (xfs_sb_read_verify)
- linux:fs/xfs/libxfs/xfs_sb.c:1089 xfs_sb_read_verify: CRC checked only if magic is XFSB and (versionnum low nibble == 5 or `sb_crc` != 0) (:1101-1104); mismatch -> -EFSBADCRC only when the buffer is the primary (daddr == XFS_SB_DADDR) or `xfs_has_crc(mp)` (:1108); then `xfs_validate_sb_read`, then `xfs_validate_sb_common`. EFSCORRUPTED/EFSBADCRC -> `xfs_verifier_error`; other errors (-EINVAL, -EWRONGFS, -ENOSYS) -> `xfs_buf_ioerror`. Net outcome: mount refused in all error cases.
- Quiet variant `xfs_sb_quiet_read_verify` (xfs_sb.c:1140): non-XFSB magic fails quietly with -EWRONGFS; XFSB runs the loud verifier. `xfs_readsb` uses the quiet ops only when flags has XFS_MFSI_QUIET (callers `unobserved`).
- A v4 superblock whose `sb_crc` field (offset 224) is non-zero is CRC-checked too (:1104); with a bad CRC on the primary this refuses the mount even on v4.

## check: sb magic (XFSB)
- `xfs_readsb` (linux:fs/xfs/xfs_mount.c:203): first-pass check -> -EINVAL (mount refused). In the verifier, `xfs_validate_sb_common` (linux:fs/xfs/libxfs/xfs_sb.c:503): `xfs_verify_magic` failure -> -EWRONGFS. On a plain mount the first-pass check fires before the verifier, so the effective code for a bad magic is -EINVAL; -EWRONGFS only on the verifier path.

## check: sb crc (v5)
- linux:fs/xfs/libxfs/xfs_sb.c:1106 xfs_sb_read_verify `xfs_buf_verify_cksum(bp, XFS_SB_CRC_OFF)`: CRC32C over the whole sector buffer with the 4-byte `sb_crc` (offset 224 per the anchor rows) zeroed. Because the buffer is `sb_sectsize` long (linux:fs/xfs/xfs_mount.c:226-228 xfs_readsb), bytes after the 512-byte struct are covered, so a non-zero tail byte with a stale crc fails. Outcome: EFSBADCRC -> EFSCORRUPTED, mount refused.
- The write verifier recomputes the CRC (xfs_sb.c:1182 xfs_sb_write_verify).

## check: sb versionnum and the v4/v5 feature gate (xfs_sb_good_version)
- linux:fs/xfs/libxfs/xfs_sb.c:84 xfs_sb_good_version, called at xfs_sb.c:510 xfs_validate_sb_common; false -> -EWRONGFS "Superblock has unknown features enabled or corrupted feature masks" (mount refused).
- v5 (low nibble 5): `xfs_sb_validate_v5_features` (xfs_sb.c:43): versionnum outside XFS_SB_VERSION_OKBITS (0xffff minus SHAREDBIT 0x200; linux:fs/xfs/libxfs/xfs_format.h:63) -> false; features2 outside OKBITS|CRCBIT (OKBITS = LAZYSBCOUNT 0x2, ATTR2 0x8, PROJID32 0x80, FTYPE 0x200; CRCBIT 0x100; xfs_format.h:74-87) -> false; versionnum must have NLINK|ALIGN|LOGV2|EXTFLG|DIRV2|MOREBITS and features2 must have LAZYSBCOUNT|ATTR2|PROJID32|CRC (xfs_sb.c:60-75), else false.
- v4 (low nibble 4): low nibble other than 4 (1, 2, 3, 6..15) -> false (xfs_sb.c:96); any versionnum bit outside OKBITS (SHAREDBIT) -> false (:100); MOREBITSBIT set and features2 outside OKBITS (so RESERVED1 0x1, RESERVED4 0x4, PARENT 0x10, CRC 0x100 fail) -> false (:101); DIRV2BIT clear -> false (:106); EXTFLGBIT clear -> false (:108). With MOREBITSBIT clear, features2 is never checked (an unknown features2 bit is silent) and `xfs_sb_version_to_features` ignores it (xfs_sb.c:142-149).
- Low nibble 5 goes to the v5 branch first (xfs_sb.c:92); 1-3 (IRIX) and >= 6 fail at :96.
- v4 sb with non-zero compat/ro_compat/incompat/log_incompat words: `xfs_validate_sb_read` returns 0 for a non-v5 sb (xfs_sb.c:198); the words are not used (`xfs_sb_is_v5` guards every feature test) -> silent. Whether the read converter copies them for v4 is `unobserved`.

## check: sb feature words (v5): compat, ro_compat, incompat, log_incompat
- linux:fs/xfs/libxfs/xfs_sb.c:194 xfs_validate_sb_read (v5 only), before the common checks:
  - compat: any set bit (XFS_SB_FEAT_COMPAT_ALL is 0, xfs_format.h:363) -> warns twice, mount continues.
  - ro_compat: bits outside FINOBT|RMAPBT|REFLINK|INOBTCNT (0xf, xfs_format.h:373-382) -> alert; if the mount is not read-only -> -EINVAL (refused read-write); a read-only mount continues (xfs_sb.c:213-226). Remount ro->rw is refused with -EINVAL (linux:fs/xfs/xfs_super.c:2063).
  - incompat: bits outside bits 0-10 (FTYPE..ZONE_GAPS, xfs_format.h:391-416) -> -EINVAL, refused even read-only (xfs_sb.c:227-235).
  - log_incompat: NOT checked by the read verifier. It is checked in the write verifier (xfs_sb.c:370 xfs_validate_sb_write, EFSCORRUPTED) and at log mount / recovery (linux:fs/xfs/xfs_log.c `xlog_clear_incompat` region, read-time path `unobserved`). So an unknown log_incompat bit does not refuse a plain mount by itself; the refusal comes on log recovery or the first superblock write (exact trigger `unobserved`).
- NEEDSREPAIR (incompat 0x10) is a known bit: mount refused with EFSCORRUPTED unless norecovery (xfs_super.c:1835).
- `xfs_validate_sb_common` v5 branch (xfs_sb.c:519-582): blocksize < 1024 (XFS_MIN_CRC_BLOCKSIZE) -> EFSCORRUPTED; `sb_qflags` with XFS_OQUOTA_ENFD|CHKD -> EFSCORRUPTED; SPINODES: `sb_inoalignmt` != (64 * inodesize >> blocklog) -> -EINVAL, `sb_spino_align` non-zero and (> inoalignmt or not a factor of it) -> -EINVAL; no SPINODES and `sb_spino_align` != 0 -> -EINVAL; METADIR: `sb_pad` non-zero -> -EINVAL, then `xfs_validate_sb_rtgroups`; ZONED: `xfs_validate_sb_zoned`.
- `xfs_mountfs` (xfs_mount.c:945): SPINODES and `sb_spino_align` != inode cluster size in fsb -> -EINVAL, mount refused.
- v4 branch (xfs_sb.c:583): `sb_qflags` with PQUOTA/GQUOTA ENFD or CHKD -> EFSCORRUPTED.

## check: sb geometry sanity (xfs_validate_sb_common)
- linux:fs/xfs/libxfs/xfs_sb.c:617-650 xfs_validate_sb_common: one large condition; ANY failing term -> EFSCORRUPTED "SB sanity check failed" (mount refused). Terms:
  - `sb_agcount <= 0`; sectsize outside 512..32768 (linux:fs/xfs/libxfs/xfs_types.h:79-82), sectlog outside 9..15, sectsize != 1<<sectlog;
  - blocksize outside 512..65536, blocklog outside 9..16, blocksize != 1<<blocklog; `sb_dirblklog + sb_blocklog > 16`;
  - inodesize outside XFS_DINODE_MIN_SIZE..MAX_SIZE (256..2048, constants `unobserved` here), inodelog outside min..max, inodesize != 1<<inodelog; `sb_inopblock != howmany(blocksize, inodesize)`; `sb_blocklog - sb_inodelog != sb_inopblog`;
  - agblocks in bytes < XFS_MIN_AG_BYTES (16 MiB) or > XFS_MAX_AG_BYTES (1 TiB) (linux:fs/xfs/libxfs/xfs_fs.h:268-269); `sb_agblklog != highbit32(agblocks-1) + 1` (exact ceil(log2), also for powers of two); computed agcount (= ceil(dblocks/agblocks), 0 if agblocks is 0, xfs_sb.c:607-611) == 0 or != `sb_agcount`;
  - `sb_rextsize * blocksize` outside XFS_MIN_RTEXTSIZE..MAX_RTEXTSIZE (applies with no realtime device too, so rextsize 0 fails); `sb_imax_pct > 100`; `sb_dblocks == 0`; `sb_dblocks > XFS_MAX_DBLOCKS` (agcount*agblocks) or < XFS_MIN_DBLOCKS ((agcount-1)*agblocks + XFS_MIN_AG_BLOCKS 64) (xfs_fs.h:280-282); `sb_shared_vn != 0`.
- Before that (xfs_sb.c:590-604): `sb_logstart == 0` (external log) with no logdev mount option -> -EINVAL; `sb_logstart != 0` with a logdev given -> -EINVAL.
- After it: `sb_logblocks > XFS_MAX_LOG_BLOCKS` (1 Mi blocks) or in bytes > XFS_MAX_LOG_BYTES -> EFSCORRUPTED (xfs_sb.c:658-671); SECTORBIT set: `sb_logsectsize != 1<<sb_logsectlog` -> EFSCORRUPTED; SECTORBIT clear and either non-zero -> EFSCORRUPTED (:678-690); `sb_logsunit > 1` and not a multiple of blocksize, or > XLOG_MAX_RECORD_BSIZE -> EFSCORRUPTED (:692-705); `xfs_validate_rt_geometry` false -> EFSCORRUPTED (:707); DALIGNBIT xor `sb_unit != 0` -> EFSCORRUPTED "SB stripe alignment sanity check failed" (:718-722); `xfs_validate_stripe_geometry` (:1668; may_repair true only for the primary): width > INT_MAX, unit > width, unit != 0 && width == 0, unit == 0 && width != 0, width not a multiple of unit -> false -> EFSCORRUPTED unless a sunit mount option (`m_dalign`) is set; `sb_inodesize` not 256/512/1024/2048 -> -ENOSYS (:732).
- No check here that `sb_unit` fits the AG (only the mount-option path checks AG alignment, xfs_mount.c:323), that `sb_rootino` is in range, or that `sb_dblocks` fits the device (see check: last-sector read). Counters (`sb_icount`, `sb_ifree`, `sb_fdblocks`) are not range-checked on read (comment xfs_sb.c:329-338; write path only, xfs_sb.c:339-345 xfs_validate_sb_write).

## check: realtime geometry (xfs_validate_rt_geometry)
- linux:fs/xfs/libxfs/xfs_sb.c:278 xfs_validate_rt_geometry: ZONED: rextsize must be 1; else rextsize*blocksize within XFS_MIN_RTEXTSIZE..MAX_RTEXTSIZE (values `unobserved`). `sb_rblocks == 0`: rextents, rbmblocks, rextslog, frextents must all be 0, else false (:291-295). With rblocks: rextents != 0, == rblocks/rextsize, rextslog == `xfs_compute_rextslog` (highbit64, xfs_sb.c:1746), rbmblocks == expected (0 for ZONED; METADIR uses rgextents and a block payload minus the rtbuf header), ZONED: rextents a multiple of rgextents. False -> EFSCORRUPTED (mount refused).
- METADIR `xfs_validate_sb_rtgroups` (xfs_sb.c:401): rextsize 0, rgextents too large or < XFS_MIN_RGEXTENTS, rgcount > XFS_MAX_RGNUMBER, rgcount != ceil(rextents/rgextents), EXCHRANGE missing, rgblklog wrong -> -EINVAL. ZONED `xfs_validate_sb_zoned` (xfs_sb.c:463): frextents != 0, rtstart set and < dblocks, rtreserved >= rblocks -> -EINVAL.

## check: last-sector read (sb_dblocks versus the image or device size)
- linux:fs/xfs/xfs_mount.c:402 xfs_check_sizes, from `xfs_mountfs` (:959): `XFS_BB_TO_FSB(XFS_FSB_TO_BB(dblocks)) != dblocks` -> -EFBIG "filesystem size mismatch"; reads the last sector (daddr `d - one sector`) of the data device uncached; read failure -> "last sector read failed", mount refused. A truncated image fails here. With an external log the same is done for the log device (:423-437). Only the last sector is read: an image longer than `sb_dblocks` still mounts. Device size rounding for an image file (loop device) is `unobserved`.

## check: features2 duplicate (sb_bad_features2) and NLINKBIT
- linux:fs/xfs/xfs_mount.c:865 xfs_mountfs: `sb_bad_features2 != sb_features2` (linux:fs/xfs/libxfs/xfs_format.h:312 xfs_sb_has_mismatched_features2) -> warn "correcting sb_features alignment problem", `sb_features2 |= sb_bad_features2`, `m_update_sb = true` (superblock rewritten at mount on a writable fs; ro behaviour `unobserved`). The OR happens after `xfs_validate_sb_*` and after `xfs_sb_version_to_features` (xfs_mount.c:232), so m_features (lazysb, projid32, ftype) come from `sb_features2` alone at read time; whether m_features is recomputed after the OR is `unobserved`. This differs from the reader-kernel-dir trace, which assumed the OR comes first.
- xfs_mount.c:873: v4 with NLINKBIT clear -> set in memory, `m_update_sb`; silent.
- The unknown-bit test (`xfs_sb_good_version`) looks at `sb_features2` only, never `sb_bad_features2`.

## check: sb_inprogress
- Not tested by `xfs_validate_sb_common`. linux:fs/xfs/xfs_super.c:1846 xfs_fs_fill_super: `sb_inprogress` != 0 -> -EFSCORRUPTED, mount refused. Secondary superblocks are not checked (comment :1842). Writer side: linux:fs/xfs/libxfs/xfs_ag.c:476 sets `dsb->sb_inprogress = 1`. `xfs_mountfs` re-checks after log recovery (xfs_mount.c:509).

## check: sb_flags READONLY
- linux:fs/xfs/xfs_super.c:1130 xfs_finish_flags: `sb_flags & XFS_SBF_READONLY` (linux:fs/xfs/libxfs/xfs_format.h:294) and the mount is read-write -> -EROFS "cannot mount a read-only filesystem as read-write" (refused unless -o ro).

## check: summary counters at mount
- The superblock verifier does not range-check them. linux:fs/xfs/xfs_mount.c:526 xfs_mountfs: clean log and (`sb_fdblocks > sb_dblocks` or `!xfs_verify_icount(sb_icount)` or `sb_ifree > sb_icount`) -> counters marked sick (silent). xfs_mount.c:543: LAZYSBCOUNT and unclean log, or sick counters -> `xfs_initialize_perag_data` (linux:fs/xfs/libxfs/xfs_ag.c:44) reads every AGF and AGI (`xfs_alloc_read_agf`, `xfs_ialloc_read_agi`; each header verifier runs and any failure fails the mount) and sums them; `fdblocks (free + flcount + btreeblks) > sb_dblocks` or `ifree > icount` -> EFSCORRUPTED "AGF corruption" (xfs_ag.c:88, mount refused); otherwise the in-core counters are replaced (silent; write-back on a writable mount `unobserved`).
- Without lazysbcount (v4) and with a clean log the on-disk counters are trusted (stale values stay).

## check: AG count and last short AG geometry
- AG block count (linux:fs/xfs/libxfs/xfs_ag.c:135 __xfs_ag_block_count): AG n < agcount-1 -> `sb_agblocks`; the last AG -> `dblocks - n*agblocks`. `xfs_validate_sb_common` enforces `agcount == ceil(dblocks/agblocks)`, so the last AG is 1..agblocks blocks long by that formula.
- `xfs_validate_ag_length` (linux:fs/xfs/libxfs/xfs_alloc.c:3190), used by the AGF and AGI verifiers: with `bp->b_pag` set, `seqno != pag_agno` -> fail; if `length != sb_agblocks`: with a pag, `seqno != sb_agcount - 1` -> fail (only the last AG may be short); `length < XFS_MIN_AG_BLOCKS` (64, linux:fs/xfs/libxfs/xfs_fs.h:259) -> fail; `length > sb_agblocks` -> fail. It compares with `sb_agblocks`, not the computed last-AG size: a last-AG `agf_length` anywhere in 64..agblocks passes the verifier even if it differs from `dblocks - n*agblocks`. Any other comparison of `agf_length` with the superblock at mount: `unobserved` (none found; xfs_ag.c:926 xfs_ag_extend_space ASSERTs agf_length == agi_length, debug only).
- The kernel sb check demands only `dblocks >= (agcount-1)*agblocks + 64` (XFS_MIN_DBLOCKS, xfs_fs.h:281); a tail below 64 blocks is refused (the mkfs folding is in the mkfs trace).
- Growfs: `xfs_ag_extend_space` (xfs_ag.c:896) extends agi_length and agf_length together; the AG-count helper accepts a remainder only if >= XFS_MIN_AG_BLOCKS (xfs_ag.c:885).
- `xfs_initialize_perag` (xfs_ag.c:256) makes one perag per AG with no disk read; headers are read lazily (first allocation or inode access). `xfs_ag_resv_init` reads an AGF at mount when a reservation needs it (linux:fs/xfs/libxfs/xfs_ag_resv.c:313), and `xfs_fs_reserve_ag_blocks` is called at xfs_mount.c:1151; whether a failure there refuses the mount is `unobserved`.
- A damaged AGF or AGI in an AG that is never touched after mount is not detected by mount (except through the counters path above).

## check: AG header placement
- AGFL at sector 3 of the AG: linux:fs/xfs/libxfs/xfs_alloc.c:885-887 xfs_alloc_read_agfl reads one sector at `XFS_AG_DADDR(mp, agno, XFS_AGFL_DADDR(mp))`. The AGF and AGI daddr macros (XFS_AGF_DADDR, XFS_AGI_DADDR) are `unobserved` here (not read). All header reads are one XFS sector (`sb_sectsize`).
- The writer side `xfs_ag_init_headers` (linux:fs/xfs/libxfs/xfs_ag.c:624) belongs to the mkfs/growfs traces.

## check: AGF verifier (xfs_agf_verify, xfs_agf_read_verify)
- linux:fs/xfs/libxfs/xfs_alloc.c:3313 xfs_agf_read_verify: v5 (`xfs_has_crc`) and CRC mismatch over XFS_AGF_CRC_OFF -> EFSBADCRC; else `xfs_agf_verify` failure (or the ALLOC_READ_AGF errortag) -> EFSCORRUPTED. The operation that triggered the read fails (the AG is marked sick); at mount only the paths listed above read the AGF.
- `xfs_agf_verify` (xfs_alloc.c:3240), in order, each -> EFSCORRUPTED:
  1. v5: `agf_uuid != sb_meta_uuid` (:3250); `agf_lsn` rejected by `xfs_log_check_lsn` (:3252).
  2. `xfs_verify_magic`: 'XAGF' (:3256); v4 and v5 use the same magic.
  3. `agf_versionnum != 1` (XFS_AGF_GOOD_VERSION, xfs_format.h:508) (:3259).
  4. `xfs_validate_ag_length(seqno, length)` (:3266; see AG count section).
  5. `agf_flfirst >= xfs_agfl_size`, `agf_fllast >= xfs_agfl_size`, `agf_flcount > xfs_agfl_size` (:3270-3275).
  6. `agf_freeblks < agf_longest` or `agf_freeblks > agf_length` (:3277).
  7. `agf_bno_level < 1` or `agf_cnt_level < 1` or either > `m_alloc_maxlevels` (:3281-3284); m_alloc_maxlevels = `xfs_btree_compute_maxlevels(m_alloc_mnr, (agblocks+1)/2)` (xfs_alloc.c:2391 xfs_alloc_compute_maxlevels, called xfs_mount.c:889).
  8. lazysbcount (always on v5): `agf_btreeblks > agf_length` (:3287). Not checked on a v4 fs without lazysbcount.
  9. rmapbt: `agf_rmap_blocks > agf_length`; `agf_rmap_level < 1` or `> m_rmap_maxlevels` (:3291-3297). Not checked without RMAPBT (the fields are free).
  10. reflink: `agf_refcount_blocks > agf_length`; `agf_refcount_level < 1` or `> m_refc_maxlevels` (:3300-3306). Not checked without REFLINK.
- NOT checked by the verifier: the root block numbers (`agf_bno_root` and the other roots; an out-of-range root is found only when the tree is read), `agf_spare64` and `agf_spare2` (reserved, silent), the v4 tail bytes, `agf_freeblks` against the trees, AGFL index consistency (see next).
- AGFL index consistency (xfs_alloc.c:2557 xfs_agfl_needs_reset, called from `xfs_alloc_read_agf` :3427 on the first read): flfirst/fllast out of range, flcount > size, or the active range (`fllast - flfirst + 1`, wrapping at the size; 0 if flcount is 0) != flcount -> the perag gets XFS_AGSTATE_AGFL_NEEDS_RESET; no error. The first AGFL update resets the list and refills it (xfs_alloc.c:2610 region, warns; leaked blocks until repair). The verifier already rejects out-of-range indices, so the reset path is reached by a flcount-versus-range mismatch with flcount <= size.
- `xfs_agfl_size` (xfs_alloc.c:45): (`sb_sectsize` minus, on v5, sizeof(struct xfs_agfl)) / 4. v4 512-byte sector: 128 slots. The v5 header size is `unobserved` (struct not read; the shorter v5 count follows from it).
- Write side `xfs_agf_write_verify` (xfs_alloc.c:3330) runs the same `xfs_agf_verify`.

## check: AGI verifier (xfs_agi_verify, xfs_agi_read_verify)
- linux:fs/xfs/libxfs/xfs_ialloc.c:2683 xfs_agi_read_verify: v5 CRC mismatch (XFS_AGI_CRC_OFF) -> EFSBADCRC; else `xfs_agi_verify` (or IALLOC_READ_AGI errortag) -> EFSCORRUPTED.
- `xfs_agi_verify` (xfs_ialloc.c:2634): v5 `agi_uuid != sb_meta_uuid`, `agi_lsn` fails `xfs_log_check_lsn`; magic 'XAGI'; `agi_versionnum != 1` (XFS_AGI_GOOD_VERSION, xfs_format.h:509); `xfs_validate_ag_length(agi_seqno, agi_length)`; `agi_level < 1` or `> inobt_maxlevels`; with finobt: `agi_free_level < 1` or `> inobt_maxlevels`; each of the 64 `agi_unlinked[i]` (XFS_AGI_UNLINKED_BUCKETS, xfs_format.h:616) not NULLAGINO must satisfy `xfs_verify_ino`, else EFSCORRUPTED (xfs_ialloc.c:2672-2677).
- NOT checked: agi_count, agi_freecount, agi_newino, agi_dirino, the root values (agi_root, agi_free_root), agi_iblocks and agi_fblocks, `agi_pad32`. `xfs_initialize_perag_data` checks only the summed `ifree > ialloc` (xfs_ag.c:88).
- Write side `xfs_agi_write_verify` (xfs_ialloc.c:2700) runs the same checks.

## check: AGFL verifier (xfs_agfl_verify, xfs_agfl_read_verify)
- linux:fs/xfs/libxfs/xfs_alloc.c:816 xfs_agfl_read_verify: v4 (`!xfs_has_crc`): NO verification (:828) because old mkfs left the AGFL uninitialised; slots are validated only when popped (`xfs_alloc_get_freelist`: `XFS_IS_CORRUPT(!xfs_verify_agbno(bno))` -> EFSCORRUPTED, xfs_alloc.c:3062).
- v5: CRC mismatch (XFS_AGFL_CRC_OFF) -> EFSBADCRC; else `xfs_agfl_verify` (xfs_alloc.c:780): magic 'XAFL' (:791); `agfl_uuid != sb_meta_uuid` (:793); `agfl_seqno != pag_agno` only when a perag is attached (:801); for every one of the `xfs_agfl_size` slots, a value that is not NULLAGBLOCK and is `>= sb_agblocks` -> fail (:804-808; it compares with `sb_agblocks`, not the AG's own length); `agfl_lsn` fails `xfs_log_check_lsn` (:810). -> EFSCORRUPTED.
- The AGFL is read only by allocation or free that needs a freelist block (`xfs_alloc_read_agfl`, :876), not at mount. A slot in range but also in a free-space tree (double owner) is detected by no verifier (other paths `unobserved`).

## check: btree block verifier common (short-form blocks)
- linux:fs/xfs/libxfs/xfs_btree.c:4938 xfs_btree_agblock_verify(bp, max_recs): `bb_numrecs > max_recs` -> fail; left and right siblings each: NULLAGBLOCK ok, else equal to its own agbno -> fail, or not `xfs_verify_agbno` (outside the AG) -> fail (xfs_btree.c:105-121, 4953-4960). There is no minimum for numrecs, no check that siblings point back, no key or record ordering check in the verifier.
- `xfs_btree_agblock_v5hdr_verify` (xfs_btree.c:4913): `!xfs_has_crc` -> fail; `bb_uuid != sb_meta_uuid`; `bb_blkno != buffer daddr`; `bb_owner != pag_agno` (when a perag is attached).
- CRC: `xfs_btree_agblock_verify_crc` (declared linux:fs/xfs/libxfs/xfs_btree.h:420): v5 CRC32C over the block with `bb_crc` zeroed; the offset is `unobserved`.
- DEBUG-only cursor checks (`xfs_btree_check_*`) are off on the standard host; their content is `unobserved`.

## check: bnobt and cntbt block verifier (xfs_allocbt_verify)
- linux:fs/xfs/libxfs/xfs_alloc_btree.c:300 xfs_allocbt_read_verify: CRC bad -> EFSBADCRC; else `xfs_allocbt_verify` failure -> EFSCORRUPTED.
- `xfs_allocbt_verify` (xfs_alloc_btree.c:243), in order: `xfs_verify_magic` against the fs version (v4: 'ABTB' bno / 'ABTC' cnt; v5: 'AB3B' / 'AB3C'; a v5 magic on a v4 fs or the reverse fails; magic values from the buf ops, `unobserved` line) (:252); v5 header check (:255); level: with the perag AGF initialised, `bb_level >= pagf_bno_level` (bnobt) or `>= pagf_cnt_level` (cntbt, picked by the magic) -> fail (:271-292); otherwise (perag not set up: grow, recovery) `bb_level >= m_alloc_maxlevels` -> fail (:293); then `xfs_btree_agblock_verify` with max_recs = `m_alloc_mxr[level != 0]` (leaf max at level 0, node max above) (:296).
- Not in the verifier: `bb_level` agreeing with the parent (cursor-side, DEBUG checks `unobserved`), numrecs minimum, record validity, key and record order.
- Write side `xfs_allocbt_write_verify` (xfs_alloc_btree.c:318): same checks, then the CRC is computed.
- Records per block: `xfs_allocbt_maxrecs` (xfs_alloc_btree.c:565) gives m_alloc_mxr/mnr; the header sizes (16 v4, 56 v5) and key/ptr sizes are `unobserved` here.

## check: free space record check (xfs_alloc_check_irec)
- linux:fs/xfs/libxfs/xfs_alloc.c:252 xfs_alloc_check_irec: `ar_blockcount == 0` -> fail; `!xfs_verify_agbext(pag, startblock, blockcount)` (extent outside [first valid agbno, AG length) or overflow) -> fail. Called from `xfs_alloc_get_rec` (:288) -> `xfs_alloc_complain_bad_rec` (:267): warn "%sbt record corruption in AG %d", marks the btree sick, returns -EFSCORRUPTED. Records are checked only when a cursor reads them; the verifier never looks at records. Out-of-order or overlapping records are not checked here (`unobserved`; found by scrub or xfs_repair).
- `xfs_verify_agbext` (linux:fs/xfs/libxfs/xfs_ag.h:223) forwards to `xfs_verify_gbext` (body `unobserved`). The upper bound is the AG's own length, so in the short last AG a record past `agf_length` fails while the same startblock passes in a full AG (inferred from the group length; body `unobserved`).

## check: cntbt versus bnobt consistency (AGF counters against the trees)
- No kernel read or mount check compares `agf_freeblks`, `agf_longest` or `agf_btreeblks` with the trees, or bnobt with cntbt: none found (the DEBUG block at xfs_alloc.c:3448 compares only the in-core and on-disk AGF). `xfs_alloc_longest_free_extent` (xfs_alloc.c:2406) trusts `pagf_longest`. A mismatch shows as an allocation failure or a later EFSCORRUPTED on a bad record read; scrub (fs/xfs/scrub/alloc.c, outside this unit) and xfs_repair do the cross-checks.

## check: AG usable space
- `xfs_alloc_ag_max_usable` (linux:fs/xfs/libxfs/xfs_alloc.c:135): agblocks minus 4 header sectors (in fsb), the AGFL reserve, 3 root blocks (+1 each for finobt, rmapbt, reflink). It is an allocation-side bound, not a verifier. Whether any reader refuses a record longer than this: `unobserved`.

## check: stripe unit and width mount options
- With `sunit`/`swidth` mount options: `xfs_validate_new_dalign` (linux:fs/xfs/xfs_mount.c:301): not multiples of the block size -> -EINVAL; `sb_agblocks % dalign != 0` -> -EINVAL; no DALIGNBIT -> -EINVAL "cannot change alignment" (mount refused). `xfs_update_alignment` (:350): options equal to the sb -> nothing; otherwise `xfs_check_new_dalign` (:265) may rewrite sb_unit/sb_width. Without options and with DALIGNBIT, the sb values are used (:370). With no options, an AG size that is not a multiple of sb_unit never refuses at mount (the allocator hint only).

## check: root inode sanity at mount
- linux:fs/xfs/xfs_mount.c:1070 xfs_mountfs `xfs_iget(sb_rootino, XFS_IGET_UNTRUSTED)`: failure (inode number out of range, inode core verifier, not allocated) -> "Failed to read root inode", mount refused with the inode error; an inode that is not a directory -> EFSCORRUPTED, mount refused (:1081). `sb_rootino` is not range-checked by the superblock verifier (silent until here). `xfs_rtmount_inodes` (:1095) failure -> "failed to read RT inodes", mount refused; the case of NULLFSINO rbmino/rsumino with `rblocks == 0` is `unobserved`.

## check: sb UUID and meta UUID
- `xfs_uuid_mount` (called xfs_mount.c:925): body `unobserved` (not read). `sb_meta_uuid` is the on-disk value only when the META_UUID incompat bit is set, else a copy of `sb_uuid` (linux:fs/xfs/libxfs/xfs_sb.c:~868, `__xfs_sb_from_disk`); AGF, AGI, AGFL and btree v5 headers are compared with that value.

## check: label and unused superblock bytes
- `sb_fname` read-side check: none found (12 bytes, XFSLABEL_MAX xfs_format.h:90). Bytes after the 512-byte struct and `sb_pad` (non-METADIR) are not checked on read; the v5 CRC covers them (see check: sb crc).

## check: backup superblocks
- The kernel mounts only the primary superblock (daddr 0): `xfs_readsb` reads XFS_SB_DADDR only (linux:fs/xfs/xfs_mount.c:183) and has no fallback to an AG 1 copy. Secondary-sb CRC failures are forgiven when the primary is not v5 (linux:fs/xfs/libxfs/xfs_sb.c:1107-1112). Reading a secondary for growfs or scrub: `unobserved` here. Locating and comparing secondaries is xfs_repair's job (not this unit).

## items without code
- A kernel check that secondary superblocks agree with the primary on mount: none.
- A check of the last AG's `agf_length` or `agi_length` against `dblocks - n*agblocks`: none found.
- Minimum `bb_numrecs` and parent/child level agreement in the block verifier: none.
- Reserved AGF fields (`agf_spare64`, `agf_spare2`) and AGI padding: not checked.
- Cross-check of bnobt, cntbt and AGF counters at mount or read: none.
