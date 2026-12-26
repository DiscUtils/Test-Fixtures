# Trace: kernel metadata directory reader (linux v7.3, fs/xfs)

Pointers: `linux:fs/xfs/<path>:<line> <symbol>`. Outcomes: REFUSE-MOUNT (superblock verify returns -EINVAL/-EFSCORRUPTED, mount fails), EFSCORRUPTED (error to caller; the inode verifier fails the inode read, the caller decides), MOUNT-ERROR (the load error is returned out of `xfs_mountfs`), SILENT (no check). `unobserved` = the code read does not settle it. Scope: kernel readers only; xfs_repair and online scrub are outside this unit (`unobserved`). Older eras: no stub names one: `unobserved`.

Note on stub pointers: many stub line numbers do not match v7.3 (e.g. `xfs_inode_buf.c:542` is the first test of `xfs_dinode_verify_metadir`, `xfs_sb.c:567` is the METADIR block inside `xfs_validate_sb_common`); this trace uses the lines read.

Metatype values: UNKNOWN 0, DIR 1, USRQUOTA 2, GRPQUOTA 3, PRJQUOTA 4, RTBITMAP 5, RTSUMMARY 6, RTRMAP 7, RTREFCOUNT 8, MAX 9 (as the stubs quote linux:fs/xfs/libxfs/xfs_format.h:859 xfs_metafile_type; that header range was not re-read here). Flag sets: `XFS_METAFILE_DIFLAGS` = IMMUTABLE|SYNC|NOATIME|NODUMP|NODEFRAG; `XFS_METADIR_DIFLAGS` adds NOSYMLINKS (linux:fs/xfs/libxfs/xfs_metafile.h:12-20).

## check: sb metadir feature bit (v5 only)
- `XFS_FEAT_METADIR` is derived from `sb_features_incompat & XFS_SB_FEAT_INCOMPAT_METADIR` only after `if (!xfs_sb_is_v5(sbp)) return features;`, so on a v4 superblock the bit does not become a feature (linux:fs/xfs/libxfs/xfs_sb.c:151,184 xfs_sb_version_to_features). The METADIR sb-fields block is inside the `xfs_sb_is_v5` branch (linux:fs/xfs/libxfs/xfs_sb.c:519,567 xfs_validate_sb_common), and METADIR is inside `XFS_SB_FEAT_INCOMPAT_ALL`, so the unknown-bits test does not fire. Stub XFS-INV-METADIR-002 says "refused" for a v4 sb; this code shows no refusal for the bit alone on v4: SILENT as far as read; any other refusal: `unobserved`.
- Incompat bits outside ALL: warn "Superblock has unknown incompatible features", -EINVAL, REFUSE-MOUNT (linux:fs/xfs/libxfs/xfs_sb.c:227 xfs_validate_sb_common).
- `__xfs_sb_from_disk`: with the bit set, reads `sb_metadirino`, `sb_rgblklog`, `sb_pad`, `sb_rgcount`, `sb_rgextents` and sets `sb_rbmino = sb_rsumino = NULLFSINO` (linux:fs/xfs/libxfs/xfs_sb.c:882-888). Without it: `sb_metadirino = NULLFSINO`, `sb_rgcount = 1`, `sb_rgextents = 0` (linux:fs/xfs/libxfs/xfs_sb.c:890-894). The disk value of `sb_metadirino` is ignored on a classic fs. SILENT.
- Geometry report: `XFS_FSOP_GEOM_FLAGS_METADIR` set iff `xfs_has_metadir` (linux:fs/xfs/libxfs/xfs_sb.c:1584-1585 xfs_fs_geometry).

## check: sb metadir padding
- METADIR sb with any non-zero byte in `sb_pad[7]` (linux:fs/xfs/libxfs/xfs_format.h:182 and :275 declarations): warn "Metadir superblock padding fields must be zero.", -EINVAL, REFUSE-MOUNT (linux:fs/xfs/libxfs/xfs_sb.c:567-572 xfs_validate_sb_common). Runs before `xfs_validate_sb_rtgroups`.

## check: sb rtgroups geometry (xfs_validate_sb_rtgroups)
Runs for every v5 METADIR sb (with or without an rt volume), in this order, each -EINVAL with a warning, REFUSE-MOUNT (linux:fs/xfs/libxfs/xfs_sb.c:401-461 xfs_validate_sb_rtgroups, called at :574):
1. `sb_rextsize == 0`: "Realtime extent size must not be zero."
2. `sb_rgextents > XFS_MAX_RGBLOCKS / sb_rextsize`: "Realtime group size (%u) must be less than %u rt extents."
3. `sb_rgextents < XFS_MIN_RGEXTENTS`: "must be at least %u rt extents."
4. `sb_rgcount > XFS_MAX_RGNUMBER`: "Realtime groups (%u) must be less than %u."
5. `howmany_64(sb_rextents, sb_rgextents) != sb_rgcount`: "do not cover the entire rt section".
6. EXCHRANGE incompat bit clear: "Realtime groups feature requires exchange-range support."
7. `sb_rgblklog != xfs_compute_rgblklog(sb_rgextents, sb_rextsize)` (`xfs_highbit64(rgextents*rextsize - 1) + 1`, linux:fs/xfs/libxfs/xfs_sb.c:395): "Realtime group log (%d) does not match expected value".
Values of XFS_MAX_RGBLOCKS, XFS_MIN_RGEXTENTS, XFS_MAX_RGNUMBER: `unobserved`. Whether a metadir fs with no rt volume passes check 3 (rgextents would be what mkfs writes): `unobserved`.

## check: sb quota inode fields under metadir
- `sb_uquotino`, `sb_gquotino`, `sb_pquotino` forced to NULLFSINO in core; on-disk values ignored (linux:fs/xfs/libxfs/xfs_sb.c:750-756 xfs_sb_quota_from_disk). SILENT. Quota inodes are found by `quota/user|group|project`: see trace `reader-kernel-quota`, sections `check: sb quota fields translation on read (v4)` and `check: metadir quota inodes`.

## check: mount metadir root (xfs_mount_setup_metadir)
- With `xfs_has_metadir`, `xfs_mountfs` calls `xfs_mount_setup_metadir` before reading the root inode (linux:fs/xfs/xfs_mount.c:1060-1063 xfs_mountfs). It calls `xfs_metafile_iget(mp, sb_metadirino, XFS_METAFILE_DIR, &m_metadirip)`; on error warns "Failed to load metadir root directory, error %d" and returns it: MOUNT-ERROR (linux:fs/xfs/xfs_mount.c:644-656 xfs_mount_setup_metadir).
- `xfs_metafile_iget` -> `xfs_trans_metafile_iget` (linux:fs/xfs/xfs_icache.c:842-886, :888-901):
  - `xfs_iget` returns -EFSCORRUPTED or -EINVAL (bad inode number, inode verifier failure): "whine": error "metadata inode 0x%llx type %u is corrupt", sick `XFS_SICK_FS_METADIR`, -EFSCORRUPTED (:853-855, :876-883). Other iget errors are returned as they are (:856).
  - `i_nlink == 0`: bad_rele, EFSCORRUPTED (:859).
  - Mode not a directory for type DIR, or not regular for every other type (`inode_wrong_type`): EFSCORRUPTED (:862-867).
  - On a metadir fs: inode lacks `XFS_DIFLAG2_METADATA` (:869), or `ip->i_metatype != requested type` (:871): EFSCORRUPTED. In-core `i_metatype` is loaded only for a v3 inode with the METADATA flag (linux:fs/xfs/libxfs/xfs_inode_buf.c:221-222 xfs_inode_from_disk).
- The root inode `sb_rootino` is read after this; failure is a separate mount error "Failed to read root inode" (linux:fs/xfs/xfs_mount.c:1069-1076).
- `sb_metadirino == sb_rootino + 1`: no kernel check read; `unobserved` for any kernel refusal.
- `sb_metadirino` = NULLFSINO or 0 on a METADIR fs: goes through `xfs_iget`; the errno is `unobserved`; the load fails either way.

## check: dinode verifier entry (version and metatype aliasing)
In `xfs_dinode_verify` (linux:fs/xfs/libxfs/xfs_inode_buf.c:597), each failure returns a fail address, so the inode read fails: EFSCORRUPTED.
- v2 inode with `di_metatype != 0`: fail (the field overlaps old `di_onlink`) (linux:fs/xfs/libxfs/xfs_inode_buf.c:635-636). With zero it is valid. v1 inode: the same bytes are `di_onlink`, used as the link count on read (:218-220); the zero-size dir/symlink check for a v1 inode fails if the field is non-zero (:659-662).
- v3 inode without `XFS_DIFLAG2_METADATA` and `di_metatype != 0`: fail (:637-638; the flag test is `xfs_dinode_is_metadir`, linux:fs/xfs/libxfs/xfs_format.h:1257). Applies on every filesystem, metadir or not.
- v3 inode with the METADATA flag: `xfs_dinode_verify_metadir` is called after the reflink, cowextsize and bigtime checks (linux:fs/xfs/libxfs/xfs_inode_buf.c:782-785). It is reached only after the earlier generic checks (v3 CRC, `di_ino`, uuid, fork format, extsize) passed, so a field edit must keep the inode CRC valid.
- After it: a non-META_BTREE data fork with `nextents + naextents == 0 && nblocks != 0` fails (:788-791).

## check: dinode verify metadir (xfs_dinode_verify_metadir)
Called only when `di_flags2 & XFS_DIFLAG2_METADATA`. Failure -> EFSCORRUPTED. Tests, in order (linux:fs/xfs/libxfs/xfs_inode_buf.c:535-593; the function starts at :535, the tests below are in the order read):
1. `!xfs_has_metadir(mp)`: fail (:542). A METADATA-flagged inode on a classic or v4 fs is invalid.
2. `di_version < 3`: fail (:546); defensive, since the verifier returns before the v3 checks for version < 3 (:760).
3. `di_metatype >= XFS_METAFILE_MAX` (9): fail (:549). 9 and 0xFFFF both fail. 0 to 8 pass here; metatype 0 on a metadata inode is SILENT at the verifier (the type is compared only by `xfs_trans_metafile_iget`, xfs_icache.c:871).
4. `(flags2 & NREXT64) && di_nrext64_pad != 0`: fail (:552). `!(flags2 & NREXT64) && di_flushiter != 0`: fail (:553-554).
5. Mode neither directory nor regular: fail (:557).
6. `mode & 0777`: fail (:560); first invalid value 0001.
7. `di_dmevmask || di_dmstate`: fail (:563).
8. `di_uid || di_gid`: fail (:571). `di_projid` is not tested here.
9. Directory: `(flags & XFS_METADIR_DIFLAGS) != XFS_METADIR_DIFLAGS` fail. Regular file: `(flags & XFS_METAFILE_DIFLAGS) != XFS_METAFILE_DIFLAGS` fail (:575-582). Extra flag bits are allowed; each missing bit alone fails.
10. `flags2 & XFS_DIFLAG2_DAX`: fail (:586-588).
- Other flags2 bits (REFLINK, COWEXTSIZE, BIGTIME, NREXT64) with METADATA: no restriction here; the generic v3 checks apply (reflink and cowextsize need the fs feature; reflink needs a regular file; bigtime needs the fs feature) (linux:fs/xfs/libxfs/xfs_inode_buf.c:732-775).

## check: dinode data fork FMT_META_BTREE
- `xfs_dinode_verify_fork`, case `XFS_DINODE_FMT_META_BTREE`: fail if `!xfs_has_metadir`; fail if the METADATA flag is clear; then by `di_metatype`: RTRMAP needs `xfs_has_rmapbt`, RTREFCOUNT needs `xfs_has_reflink`, any other metatype fails (linux:fs/xfs/libxfs/xfs_inode_buf.c:454-478 xfs_dinode_verify_fork). EFSCORRUPTED. The data fork switch runs for regular, symlink and directory modes (:700-707); the attr fork with `di_forkoff != 0` (:709-713).
- `xfs_dinode_verify_forkoff`: a META_BTREE fork with `di_forkoff != 0` needs `xfs_has_metadir && xfs_has_parent`, else fail; then the usual `di_forkoff >= LITINO>>3` bound (linux:fs/xfs/libxfs/xfs_inode_buf.c:495-503).
- Mode and fork format must pair as for any inode; the extra mode restriction (regular or directory) comes from the metadir function above.

## check: metadir path lookup (xfs_metadir_lookup / xfs_metadir_load)
`xfs_metadir_load` looks up `path` in the parent with ftype `XFS_DIR3_FT_UNKNOWN`, then calls `xfs_trans_metafile_iget` (linux:fs/xfs/libxfs/xfs_metadir.c:127-146 xfs_metadir_load; lookup at :63-124 xfs_metadir_lookup).
- Parent is not a directory (`!S_ISDIR(i_mode)`): sick `XFS_SICK_FS_METADIR`, EFSCORRUPTED.
- Shutdown: -EIO.
- Directory lookup error (`xfs_dir_lookup_args`, `XFS_DA_OP_OKNOENT`): returned as it is; an absent name is -ENOENT, which callers such as the quota loader treat as "not present".
- `!xfs_verify_ino(args.inumber)`: sick, EFSCORRUPTED.
- `xname->type != XFS_DIR3_FT_UNKNOWN && xname->type != args.filetype`: sick, EFSCORRUPTED. `xfs_metadir_load` passes UNKNOWN, so the entry's ftype is not compared on load; which callers pass a real type (create and link paths): `unobserved`. A wrong ftype read through `xfs_metadir_load` is SILENT at the lookup; the child is still checked by mode and metatype in `xfs_trans_metafile_iget` (see `check: mount metadir root`).
- `..` of the rtgroups or quota directory: no check in the read path (`xfs_metadir_load`, `xfs_rtginode_load_parent` do not look at it): SILENT; scrub only (outside this unit).

## check: rtgroups directory and rtgroup inodes at mount
- Only when `xfs_has_rtgroups` and `sb_rgcount > 0`: `xfs_rtginode_load_parent` loads `rtgroups` under `m_metadirip` as type DIR into `m_rtdirip`; `m_metadirip` NULL -> sick, EFSCORRUPTED; other errors as in `xfs_metadir_load` (linux:fs/xfs/xfs_rtalloc.c:1706-1716 xfs_rtmount_inodes; linux:fs/xfs/libxfs/xfs_rtgroup.c:592-604). An error out of `xfs_rtmount_inodes` is MOUNT-ERROR for this step; the caller's handling in `xfs_mountfs`: `unobserved`.
- With `sb_rgcount == 0` the directory is not looked up at mount: a missing or corrupt `rtgroups` is SILENT.
- Per rtgroup, `xfs_rtmount_rtg` loads the inodes (linux:fs/xfs/xfs_rtalloc.c:1720-1727; body `unobserved`). `xfs_rtginode_load` (linux:fs/xfs/libxfs/xfs_rtgroup.c:441-500): returns 0 if that inode type is not enabled for the group (:451); on an rtgroups fs `m_rtdirip` NULL -> EFSCORRUPTED (:474-477); the name comes from `xfs_rtginode_path(rgno, type)` (format `unobserved`; the stubs give `<rgno>.bitmap`, `.summary`, `.rmap`); loaded with `xfs_metadir_load` and the type's metafile type (:482); an error marks the group sick and is returned; then the data fork format must be in the type's `fmt_mask`, else EFSCORRUPTED (:493-497).
- Classic (non-rtgroups) fs: bitmap and summary come from `sb_rbmino` / `sb_rsumino` through `xfs_trans_metafile_iget` (:454-470); the METADATA-flag and metatype tests apply there only if `xfs_has_metadir` (xfs_icache.c:868).
- Whether `i_projid` (the rtgroup number) is compared with the group number on load: `unobserved`. The contents of `xfs_rtginode_ops` (masks, names): `unobserved`.

## check: metadata inode that lacks the flag
- A named metadata inode (`sb_metadirino`, rtgroup files, quota files) without `XFS_DIFLAG2_METADATA` on a metadir fs: `xfs_trans_metafile_iget` bad_rele -> EFSCORRUPTED (linux:fs/xfs/xfs_icache.c:868-870). The inode verifier does not require the flag of any inode; with the flag set, the metadir rules above apply.
- Whether a user-visible path hides inodes that carry the flag, and `XFS_BULK_IREQ_METADIR` bulkstat behaviour: `unobserved`.

## check: metadir tree shape (no rt, no quota, empty)
- Mount looks at the metadir contents only for `rtgroups` (when `sb_rgcount > 0`) and the quota directory (when quota is on; quota trace). An empty metadir root is SILENT. A missing `quota` directory with quota off: no lookup.
- What the kernel's own creation sets, so the verifier rules above match its output: mode `&= ~0777`, uid and gid root, `XFS_METADIR_DIFLAGS` for a directory else `XFS_METAFILE_DIFLAGS`, DAX flag cleared, METADATA flag set, `i_metatype` set (linux:fs/xfs/libxfs/xfs_metafile.c:44-62 xfs_metafile_set_iflag).

## check: zoned requires metadir
- Mount with the zoned feature and no METADIR: "metadir feature required for zoned realtime devices.", mount refused (linux:fs/xfs/xfs_super.c:1948-1950); errno and enclosing function `unobserved`.

## unobserved summary
- Values of XFS_MAX_RGBLOCKS, XFS_MIN_RGEXTENTS, XFS_MAX_RGNUMBER; `xfs_rtginode_ops` masks and path names; caller handling of an `xfs_rtmount_inodes` failure; errno for a NULLFSINO `sb_metadirino`; scrub (`scrub/metapath.c`) and xfs_repair outcomes; bulkstat/geometry ioctls beyond the flag.
