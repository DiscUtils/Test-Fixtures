# Trace: mkfs.xfs, options not in mkfs.xfs.md (xfsprogs-dev v7.3.0)

Source paths are relative to xfsprogs-dev:v7.3.0. Line numbers are mkfs/xfs_mkfs.c unless a path is given. Older eras: no stub names one; `unobserved`. Common machinery: parse_subopts runs each `-x a=b,c` through the letter's table (`subopt_tab`, :2318) into `cli`; numeric values go through getnum (range, power-of-2 and size-suffix `convert` checks from the table; failure prints an "illegal value" or range message, usage, exit 1). A table `conflicts` pair gives "Cannot specify both X and Y", usage, exit 1. Bare numeric flag keys mean 1 (`defaultval = 1`); keys with SUBOPT_NEEDS_VAL need a value. Entry and defaults: see mkfs.xfs.md "entry and defaults".

## mkfs.xfs:-b size
- Table bopts (:286): one key `size`; convert (size suffixes), power of 2, XFS_MIN_BLOCKSIZE 512 .. XFS_MAX_BLOCKSIZE 65536 (libxfs/xfs_types.h:74-77, logs 9..16). block_opts_parser (:1777) -> cli->blocksize.
- validate_blocksize (:2515): default dft.blocksize 4096; outside range "illegal block size %d", usage, exit 1; CRC and blocksize < XFS_MIN_CRC_BLOCKSIZE (1024, xfs_types.h:78): "Minimum block size for CRC enabled filesystems is 1024 bytes.", usage. So v5 takes 1024..65536; 512 only with `-m crc=0`.
- Sector interplay (validate_sectorsize :2425): blocksize < sectorsize -> "block size %d cannot be smaller than sector size %d", usage.
- On disk: sb_blocksize, sb_blocklog (:5451), sb_inopblock = blocksize/inodesize (:5460), sb_dirblklog (see -n size in mkfs.xfs.md). File length of an image = dblocks * blocksize. Blocksize scales the AG minimum (XFS_AG_MIN_BLOCKS = 16 MiB >> blocklog, include/xfs_multidisk.h:29) and the inode-size limits (-i size). Host page-size mount limits are a reader matter: `unobserved`.

## mkfs.xfs:-d agcount
- Table dopts (:337): `agcount` 1..XFS_MAX_AGNUMBER (libxfs/xfs_fs.h:273), conflicts agsize and concurrency; data_opts_parser (:1862) -> cli->agcount.
- calculate_initial_ag_geometry (:4184): precedence data_concurrency > agsize > agcount > solid-state concurrency (-1) > calc_default_ag_geometry. agcount: agsize = ceil(dblocks / agcount).
- align_ag_geometry (:4227): if dsunit (or device atomic-write unit, or max_atomic_write) is set and agsize % dsunit != 0, agsize is rounded up to a multiple (down if above XFS_AG_MAX_BLOCKS); agcount is recomputed unless `-d agcount` was given. If agsize is a multiple of swidth, swidth != sunit and agcount > 1: a warning when agcount or agsize was explicit, else agsize shifts by one sunit. A last AG smaller than XFS_AG_MIN_BLOCKS is dropped (dblocks reduced, agcount--), asserted not to happen with explicit agcount (:4338-4343).
- validate_ag_geometry (:1435), each usage + exit 1: "agsize (%lld blocks) too small, need at least %lld blocks" (< 16 MiB worth), "agsize ... too big, maximum is %lld blocks" (> XFS_AG_MAX_BLOCKS = (1 TiB - 1) >> blocklog), "agsize ... too big, data area is %lld blocks" (agsize > dblocks), "last AG size %lld blocks too small, minimum size is %lld blocks", "%lld allocation groups is too many, maximum is %lld". agcount=1 passes here but validate_supported (:3560) refuses agcount < 2 without --unsupported.
- Writes: sb_agcount (:5455, :5527), sb_agblocks = agsize (:5453), sb_agblklog = log2_roundup(agsize) (:5454), sb_dblocks; the last AG is short. Per-AG layout: mkfs.xfs.md base section.

## mkfs.xfs:-d agsize
- Key `agsize`: convert, XFS_AG_MIN_BYTES (16 MiB, include/xfs_multidisk.h:27) .. XFS_AG_MAX_BYTES (1 TiB, :28); conflicts agcount and concurrency. Kept as a string (getstr) and resolved later.
- calculate_initial_ag_geometry (:4189-4203): bytes not a multiple of blocksize -> "agsize (%s) not a multiple of fs blk size (%d)", usage; agsize /= blocksize; agcount = ceil(dblocks / agsize). Then align_ag_geometry: when dsunit rounds it, "agsize rounded to %lld, sunit = %d" is printed.
- validate_ag_geometry refusals as under agcount (agsize > dblocks: image too small).
- Writes sb_agblocks, sb_agblklog (non-power-of-2 agsize gives agblklog = ceil log2, so the inode-number AG shift is wider than agsize), sb_agcount.

## mkfs.xfs:-d sunit, swidth, su, sw, noalign
- Table dopts: `sunit`/`swidth` in 512-byte units, 0..UINT_MAX; `su` (convert, bytes) and `sw` (count of su). Conflicts: noalign x sunit, swidth, su, sw; sunit x su, sw; swidth x su, sw; su x sunit, swidth. Parser :1884-1898 (noalign -> sb_feat.nodalign).
- calc_stripe_factors (:3574): only one of sunit/swidth: "both data sunit and data swidth options must be specified"; only one of su/sw: "both data su and data sw options must be specified", usage. su*sw (512-B units) > INT_MAX: "data stripe width (%lld) is too large of a multiple of the data stripe unit (%d)". libxfs_validate_stripe_geometry (body not read: `unobserved`) failing -> usage. sunit/su explicitly 0 with swidth 0 = noalign.
- Not a multiple of blocksize: user values -> "%s: Stripe unit(%d) or stripe width(%d) is not a multiple of the block size(%d)", exit 1; probed device values are silently cleared. Device values are used only for data >= 1 GiB and only when no sunit was given; an image file reports no stripe (`unobserved`).
- Writes: sb_unit = dsunit, sb_width = dswidth in fs blocks (DTOBT; sb setters :5541-5542). Also: agsize aligned (see agcount); the root inode number is computed from sunit (libxfs_ialloc_calc_rootino(mp, sb_unit), :5801); internal log start aligns to sunit and an internal v2 log takes lsunit = dsunit (mkfs.xfs.md -l).

## mkfs.xfs:-d file, name, size
- `file` 0..1 (bare 1) -> data.isfile; `name` string. `size` convert, minimum XFS_AG_MIN_BYTES, max LLONG_MAX; kept as string (cli->dsize) and resolved by calc_dev_size (:3254) to dblocks (rounding of a non-multiple of blocksize: body `unobserved`). Image file: ftruncate to dblocks*blocksize (mkfs.xfs.md). Below 300 MiB mkfs refuses without `--unsupported` (long option "unsupported", table :6114, flag cli.is_supported default 1 at :6103; message "Filesystems formatted with --unsupported are not supported!!" :3497; guard in mkfs.xfs.md).
- Writes sb_dblocks (after any dropped short last AG, see agcount).

## mkfs.xfs:-d sectsize
- Key `sectsize` (power of 2, 512..32768, xfs_types.h:79-82); conflicts `-s size`, `-s sectsize`. Parser :1899 -> cli->sectorsize only (the log sector size stays at its own default, unlike `-s`). See mkfs.xfs:-s.

## mkfs.xfs:-d rtinherit, projinherit, extszinherit, cowextsize, daxinherit
- Parser :1902-1932 builds cli->fsx (struct fsxattr, :1133) for the ROOT DIRECTORY: rtinherit -> FS_XFLAG_RTINHERIT; projinherit=N -> fsx_projid and PROJINHERIT (0..UINT_MAX); extszinherit=N -> fsx_extsize and EXTSZINHERIT (cleared when 0); cowextsize=N -> fsx_cowextsize and COWEXTSIZE (cleared when 0); daxinherit -> FS_XFLAG_DAX.
- Guards: cowextsize without reflink: "cowextsize not supported without reflink support", usage (:3117). validate_extsize_hint (:3364): libxfs_inode_validate_extsize fails -> "illegal extent size hint %lld, must be less than %u." (min(XFS_MAX_BMBT_EXTLEN, agblocks/2)); with rtinherit also validated as a realtime file: "... and a multiple of %u." (sb_rextsize). validate_cowextsize_hint (:3416) likewise. Zoned: rtinherit defaults on (:3057) unless given.
- Writes: applied to the root directory inode (call that applies cli->fsx to the root inode: not located, `unobserved`): di_flags RTINHERIT/PROJINHERIT/EXTSZINHERIT, di_extsize, di_projid, di_flags2 COWEXTSIZE with di_cowextsize, and DAX. Field offsets in libxfs/xfs_format.h xfs_dinode.

## mkfs.xfs:-d concurrency
- `concurrency` 0..INT_MAX (bare 1), conflicts agcount, agsize; > 0 (or -1 on solid-state devices) selects calc_concurrency_ag_geometry (:4116), which sizes AGs by CPU count; body `unobserved`. Host-dependent, so not reproducible.

## mkfs.xfs:-i size, perblock
- Table iopts: `size` power of 2, XFS_DINODE_MIN_SIZE 256 .. XFS_DINODE_MAX_SIZE 2048 (xfs_format.h:1081-1084); `perblock` power of 2, 2..65536/256; they conflict. Parser :1942.
- validate_inodesize (:3206): perblock -> inodelog = blocklog - log2(perblock); else size; else default 512 (CRC) / 256 (v4). CRC and < 512: "Minimum inode size for CRCs is 512 bytes" (validate_sb_features :2821 and :3224), usage. Then size > blocksize/XFS_MIN_INODE_PERBLOCK (2, multidisk.h:17), perblock < 2, or outside 256..2048: "illegal inode size %d" plus "allowable inode size with %d byte blocks is between %d and %d", exit 1 (no usage).
- Writes sb_inodesize, sb_inodelog, sb_inopblock (:5458-5460); chunks of 64 inodes take 64*inodesize bytes; sb_inoalignmt as in mkfs.xfs.md base. Core size (176 v5 / 100 v4) and fork layout: libxfs, `unobserved`.

## mkfs.xfs:-i maxpct
- `maxpct` 0..100, value required; cli->imaxpct default -1 (:6108). calculate_imaxpct (:4771): explicit value used as is (0 = no limit); else 25 below 1 TiB, 5 below 50 TiB, else 1. Writes sb_imax_pct (:5532).

## mkfs.xfs:-i align
- `align` 0..1 (bare 1); default inode_align true. On v5, 0: "Inodes always aligned for CRC enabled filesystems", usage (:2829). On v4, off: no ALIGNBIT in sb_versionnum and sb_inoalignmt 0 (sb_set_features, mkfs.xfs.md base cites :4809-4816); exact lines for the off case `unobserved`.

## mkfs.xfs:-i attr
- `attr` 0..2, value required -> attr_version (default 2). CRC with != 2: "V2 attribute format always enabled on CRC enabled filesystems", usage (:2845). On v4: 2 sets ATTR2 in sb_features2; 1 leaves it clear; meaning of 0 `unobserved`. Per-inode forkoff is libxfs, not traced.

## mkfs.xfs:-i projid32bit
- `projid32bit` 0..1 (bare 1), default on. CRC with 0: "32 bit Project IDs always enabled on CRC enabled filesystems", usage (:2851). v4: PROJID32BIT in sb_features2 (mkfs.xfs.md base).

## mkfs.xfs:-i sparse
- `sparse` 0..1, default on (v5). v4 explicit -> "sparse inodes not supported without CRC support", usage; else silently off (validate_sb_features). On: INCOMPAT_SPINODES; sb_spino_align takes the cluster-alignment value already in sb_inoalignmt, and sb_inoalignmt = XFS_INODES_PER_CHUNK (64) * inodesize >> blocklog (sb_set_features, :4887-4900 as in mkfs.xfs.md). Off: sb_spino_align 0.

## mkfs.xfs:-i nrext64
- `nrext64` 0..1, default on. v4 explicit -> "64 bit extent count not supported without CRC support", usage; else off. On: INCOMPAT_NREXT64 in sb_features_incompat (sb_set_features); inode flag di_flags2 NREXT64 is set by libxfs on new inodes (`unobserved`).

## mkfs.xfs:-i exchange
- `exchange` 0..1, default on. v4 explicit -> "exchange-range not supported without CRC support", usage. On: INCOMPAT_EXCHRANGE. Forced on when parent pointers are on and `-i exchange` is not given, and when metadir is on (explicit off with metadir -> "metadir not supported without exchange-range support", usage) (validate_sb_features, :3070-3140).

## mkfs.xfs:-i max_atomic_write
- `max_atomic_write` string; requires reflink: "max_atomic_write option not supported without reflink support", usage. Aligns agsize when smaller than an AG (align_ag_geometry) and is checked by validate_max_atomic_write (:5194) and validate_max_atomic_write_ags (:5236); bodies and the on-disk effect `unobserved`.

## mkfs.xfs:-m finobt
- `finobt` 0..1, default on. v4 explicit -> "finobt not supported without CRC support", usage; else off. On (v5): RO_COMPAT_FINOBT, a finobt root block in each AG after the inobt (xfs_format.h:1649), agi_free_root/level. Off: no flag, the rmap root moves down a block (:1747), and `inobtcount` is silently off or, if explicit, "inode btree counters not supported without finobt support", usage.

## mkfs.xfs:-m rmapbt, reflink
- Both 0..1, default on. v4 explicit -> "rmapbt not supported without CRC support" / "reflink not supported without CRC support", usage. On: RO_COMPAT_RMAPBT / RO_COMPAT_REFLINK, per-AG rmap and refcount roots (mkfs.xfs.md base).
- With a realtime section (rt device or internal rtstart): reflink with an explicit `-r extsize` -> "reflink not supported on realtime devices with rt extent size specified" (explicit) else off; blocksize < 4096 -> "reflink not supported on realtime devices with blocksize %d < %d" (explicit) else off; reflink or rmapbt without metadir: both options and metadir explicit -> "... not supported on realtime devices without metadir feature", usage; only the feature explicit -> metadir forced on; neither explicit -> the feature is turned off. Zoned: explicit reflink -> "reflink not supported on realtime devices with zoned mode specified", else off. validate_rtextsize: reflink with rt extents > 1 block -> "reflink not supported on realtime with extent sizes > 1", usage.

## mkfs.xfs:-m bigtime
- `bigtime` 0..1, default on. v4 explicit -> "timestamps later than 2038 not supported without CRC support", usage. On: INCOMPAT_BIGTIME; inode flag di_flags2 BIGTIME and the big timestamp encoding are libxfs (`unobserved`).

## mkfs.xfs:-m inobtcount
- `inobtcount` 0..1, default on. v4 explicit -> "inode btree counters not supported without CRC support"; without finobt explicit -> "inode btree counters not supported without finobt support", usage; else silently off. On: RO_COMPAT_INOBTCNT; AGI block counters written by libxfs AG init (`unobserved`).

## mkfs.xfs:-m metadir
- `metadir` 0..1, default on. v4 explicit -> "metadata directory not supported without CRC support", usage. On: INCOMPAT_METADIR, sb_bad_features2 not set (sb_set_features), sb_rgcount/sb_rgextents/sb_rgblklog from the rt group geometry (:4926-4931); metadata directory inode (mkfs.xfs.md). Off: classic sb_rbmino, sb_rsumino and quota inode numbers (NULLFSINO at :5525; quota inodes 0 at :5539), sb_rgcount 1, sb_rgextents 0.
- Forced on by: zoned (explicit off -> "zoned realtime device not supported without metadir support"), persistent quota flags (explicit off -> "persistent quota flags not supported without metadir support"), reflink/rmapbt on an rt device (above). Metadir forces exchange on.

## mkfs.xfs:-m uuid
- Value required; platform_uuid_parse failure -> illegal(value, "m uuid"), exit 1. Sets cli->uuid -> cfg->uuid -> sb_uuid (:5510); default random (mkfs.xfs.md). The UUID is stamped in every v5 AG header, btree block and the log headers.

## mkfs.xfs:-m quota flags (uquota, gquota, pquota, uqnoenforce, gqnoenforce, pqnoenforce)
- 0..1 (bare 1); xquota x xqnoenforce conflict per type. toggle_qflag (:2059) clears the type's ACCT|ENFD bits, then sets the flag when the value is non-zero: xquota -> ACCT|ENFD, xqnoenforce -> ACCT only (:2124-2150). Accumulates in cli->sb_feat.qflags.
- v4 with any qflag -> "persistent quota flags not supported without CRC support", usage. v5 without metadir: metadir forced on unless explicit off (error above).
- Writes sb_qflags (:5540), sb_uquotino/gquotino/pquotino 0 (:5539); the quota inodes under the metadir are created in proto.c (`unobserved`).

## mkfs.xfs:-m autofsck
- Value 0/1 (isdigit) or a word via fsprop_autofsck_read (:2107-2120; accepted words `unobserved`, libfrog not read); bad word -> illegal(value, "m autofsck"). v4 explicit -> "autofsck not supported without CRC support". Effects on rmapbt/parent pointers: mkfs.xfs.md -m. Stored as a root-directory property by set_autofsck (:5929).

## mkfs.xfs:-r rtdev, name, file
- Table ropts: `rtdev` and `name` are the same destination (xi->rt.name) and conflict each other; `file` 0..1 -> rt.isfile (rtdev_opts_parser :2249-2265). A regular-file rt device is sized by `-r size` (check_device_type :1347; missing-size message `unobserved`). The rt section exists when rt.name (or an internal rtstart) is set.
- Classic fields: sb_rblocks, sb_rextsize (:5480-5481), sb_rextents (:5520), sb_rbmino/sb_rsumino (:5525). With metadir the bitmap and summary are per-group metadata inodes. validate_rtdev (:4040): `unobserved`. A mount needs `rtdev=` (reader trace).

## mkfs.xfs:-r extsize
- `extsize` convert, XFS_MIN_RTEXTSIZE 4 KiB .. XFS_MAX_RTEXTSIZE 1 GiB (xfs_format.h:1312-1314); conflicts zoned. validate_rtextsize (:3285): not a multiple of blocksize -> "illegal rt extent size %lld, not a multiple of %d", usage; rtextblocks = bytes >> blocklog. Default: reflink with rt -> 1 block (blocksize < 4096 -> "reflink not supported on rt volume with blocksize %d", usage); zoned -> 1; else the rt device stripe width when usable (not `noalign`, not a file rt device, 4 KiB < bytes <= 1 GiB), else 4096 >> blocklog when blocksize < 4096, else 1 block. Zoned with explicit extsize: "rt extent size not supported on realtime devices with zoned mode", usage.
- Writes sb_rextsize (:5481), sb_rextents = rtblocks / rtextblocks (:5520), sb_rgextents = rgsize / rtextblocks.

## mkfs.xfs:-r size
- `size` convert string, 0..LLONG_MAX, resolved with the rt device into cfg->rtblocks; rtextents = rtblocks / rtextblocks (remainder unused). rtblocks 0 with metadir: rgcount 0, rgsize = 1 TiB worth of blocks rounded down to the extent (:4592-4599). Writes sb_rblocks (:5480), sb_rextents (:5520). Behaviour of `-r size` without a device: `unobserved`.

## mkfs.xfs:-r rgcount, rgsize
- Only with metadir (calculate_rtgroup_geometry :4577: else rgcount = rgsize = 0). `rgcount` 1..XFS_MAX_RGNUMBER; `rgsize` convert bytes; they conflict each other and `concurrency`. rgsize: not a multiple of blocksize -> "rgsize (%s) not a multiple of fs blk size (%d)", usage; rgsize /= blocksize; rgcount = ceil(rtblocks/rgsize). rgcount: rgsize = ceil(rtblocks/rgcount). Neither: rtblocks < 2 extents -> one short group; concurrency path; else calc_rgsize_extsize_power (:4402) / _nonpower (:4362) (bodies `unobserved`).
- validate_rtgroup_geometry (:4541), usage each: rgsize > XFS_MAX_RGBLOCKS "realtime group size (%llu) must be less than the maximum (%u)"; rgsize % rtextblocks "... not a multiple of rt extent size"; rgsize <= rtextblocks "must be at least two realtime extents"; rgcount > XFS_MAX_RGNUMBER "realtime group count ... must be less than the maximum".
- Writes sb_rgcount (:4929), sb_rgextents = rgsize/rtextblocks (:4930), sb_rgblklog = libxfs_compute_rgblklog (:4931); rtbmblocks per group = ceil((rgsize/rtextblocks) / (8 * (blocksize - sizeof xfs_rtbuf_blkinfo))) (:4650).

## mkfs.xfs:-r zoned, start, reserved, noalign, concurrency
- `zoned` 0..1, conflicts extsize; `start` conflicts rtdev; validate_zoned (:2747) body and zone geometry (calculate_zone_geometry :4683) `unobserved`. Without zoned: `start` -> "internal RT section only supported in zoned mode", `reserved` -> "reserved RT blocks only supported in zoned mode", usage. Zoned forces metadir, turns reflink off, defaults rtinherit on (validate_sb_features). Writes (:4932-4937): INCOMPAT_ZONED, sb_rtstart = rtstart*512/blocksize, sb_rtreserved = rtreserved/blocksize; INCOMPAT_ZONE_GAPS when zone_gaps (set elsewhere, `unobserved`).
- `noalign` disables the stripe-derived rt extent size (validate_rtextsize). `concurrency` (rt): conflicts rgcount, rgsize; calc_concurrency_rtgroup_geometry (:4470) `unobserved`; host-dependent.

## mkfs.xfs:-s size, sectsize
- Table sopts: `size` and `sectsize` are aliases (sector_opts_parser :2297); power of 2, 512..32768; conflict each other and `-d sectsize`. Sets BOTH cli->sectorsize and cli->lsectorsize.
- validate_sectorsize (:2425): outside 512..32768 "illegal sector size %d", usage; blocksize < sector "block size %d cannot be smaller than sector size %d", usage; sector < device logical sector "illegal sector size %d; hw sector is %d", usage (a file's reported sector size `unobserved`). Unset: device physical sector size (blocksize between logical and physical: warns and uses logical).
- Writes sb_sectsize (:5448) and sb_sectlog; SECTORBIT in sb_versionnum only when a sector > 512 (mkfs.xfs.md). AG headers sit in sector-sized slots: AGF at 1 sector, AGI at 2, AGFL at 3 times sectsize. Log sector: mkfs.xfs.md -l sectsize.

## mkfs.xfs:-L
- strlen(optarg) > sizeof(sb_fname) (12) -> illegal(optarg, "L"), usage, exit 1 (:6217); so a label of up to 12 characters is stored, no NUL when 12. Stored by memcpy of min(12, len) into a zeroed sb_fname (:5515-5516). A longer label is refused, never truncated. sb_fname offset in xfs_dsb: `unobserved`.

## mkfs.xfs:-q
- `-q` sets quiet (:6228): suppresses the geometry summary and discard progress; no on-disk effect. `-N` (dry run) creates nothing; whether it grows a missing image file: `unobserved`.

## mkfs.xfs:-K
- `-K` sets discard = 0 (:6224-6225); default discard = 1 (:6086). discard_devices (:3862) calls discard_blocks (:1589) on data, rt and log devices; errors are ignored (:1604). For a regular image file the file is created with O_TRUNC and nothing is discarded, so `-K` makes no on-disk difference for images; on a block device it leaves old content in place. Whether discard is skipped for files in code: `unobserved` (check_device_type read only by name).
