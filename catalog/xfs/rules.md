# Rules for `xfs` records

**Version:** 2, frozen (version 1: end of the pilot, 2026-12-19). **Record format:** version 6. **Changes:** one line per later version:
number, date, the user decision, the migration.

- v1, 2026-12-19: frozen after the dir and log pilot (unattended run). No scope exception found by the pilot; its open
  questions are in `.corpus-work/xfs/PROGRESS.md` "Open decisions" for the user. Area values are lower case. Migration: the
  7 log records with area `LOG` set to `log` (scripted); no other pilot record changes form.
- v2, 2026-12-22: section 3 says which reader word a dirty log that replays normally gets. Default taken in the unattended run, for
  the user to confirm ("Open decisions"). Migration: the dirty-log cases that say `warn-continue` for the routine notices alone
  become `reads-as-valid` (fix units of the audit wave 11 round).

The record, its vocabulary, placement and the general rulings are in `.claude/skills/_shared/record-format.md`, at the version
above. This file holds only what is specific to `xfs`. A rule marked (user, date) is a user decision and is not reopened by a
worker, reviewer or settler.

## 0. Run facts

- Sources: `linux` v7.3, `xfsprogs-dev` v7.3.0, `xfs-documentation` v2025-04-08 under `${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<version>`.
  Authority: `linux` (fs/xfs with libxfs), class `reference-implementation`; xfsprogs shares libxfs and is the reference
  writer and checker beside it (user, 2026-12-19).
- Cut-off: linux `v2.6.12` (the oldest release tag of the git history); xfsprogs `v1.1.0`. Forms only older releases or IRIX
  wrote (superblock versions 1 to 3, directory v1) are refused by the current reader: they are invariants (the reader refuses), and
  the IRIX origin goes in `notes`.
- Areas (the `area` field) and the features they own:
  - `volume`: `XFS-SB` (primary and backup superblocks, versionnum, features2, the feature words, geometry), `XFS-AG` (AGF, AGI,
    AGFL, AG geometry and the last short AG), `XFS-ALLOC` (free space btrees bnobt and cntbt).
  - `inode`: `XFS-INODE` (inode core v1, v2, v3, flags, forks offsets, timestamps incl. bigtime, nrext64 counters),
    `XFS-INOBT` (inobt, finobt, sparse inode chunks).
  - `file`: `XFS-BMAP` (data and attr fork formats: local, extents, btree; unwritten extents; holes), `XFS-SYMLINK` (local and
    remote symlinks), `XFS-SPECIAL` (device, fifo and socket inodes).
  - `dir`: `XFS-DIR` (shortform, block, leaf, node directories, ftype, ascii-ci hashing, hash collisions).
  - `attr`: `XFS-ATTR` (shortform, leaf, node attribute forks, remote values, namespaces), `XFS-PPTR` (parent pointers),
    `XFS-ACL` (the XFS ACL on-disk form).
  - `shared`: `XFS-RMAP` (reverse-mapping btree), `XFS-REFLINK` (refcount btree, shared extents, CoW staging extents).
  - `quota`: `XFS-QUOTA` (quota inodes, dquot blocks, sb_qflags, project quota on v4 and v5).
  - `log`: `XFS-LOG` (internal and external log, record headers, log versions, items, intents, dirty and clean states).
  - `rt`: `XFS-RT` (realtime device: bitmap, summary, rt inodes, rt extents, rtgroups, rt superblock, rtrmap, rtrefcount),
    `XFS-ZONED` (zoned realtime).
  - `metadir`: `XFS-METADIR` (the metadata directory tree and its inodes).
  Invariant areas: `XFS-INV-<FEATURE>` with the same feature names. Cross-area owners: checksums belong to the structure's own
  feature; the v4/v5 distinction is a setting (`requires` / `variants`, section 7), not a feature; the realtime bitmap and summary
  belong to `XFS-RT` even when stored as metadir inodes.
- Audit wave limit: 3 whole-catalog waves, plus one targeted wave on what each fix round touched (corpus-audit).

## 1. Scope

The default scope is conventions section 7, and the goal and its limit are at the top of the conventions.

Format-specific scope (user, 2026-12-19):

- In: v4 and v5 (CRC) filesystems, the realtime device and the external log device, from the first public release the sources
  cover. A fixture may be a set of files: data, external log, realtime.
- Out: the xfs_metadump image format (a format of its own; xfs_mdrestore's output is an XFS image and is in).
- IRIX-only forms: in `notes` of the nearest case or invariant; built by field edits where no Linux writer makes them.

## 2. Writers

Record-format section 9. The entries are `writers` in `catalog/xfs/sources.json`.

- Reference writers: `xfs driver` (linux fs/xfs with libxfs), `mkfs.xfs`, `xfs_repair` (when it repairs), `xfs_admin`,
  `xfs_copy`, `xfs_mdrestore`.
- Common writers and foreign creators: none known (IRIX in `notes` only).
- Reference reader: `xfs driver reader`.
- Debugging tools of this format (never writers; build methods): `xfs_db` (incl. `write`, `fuzz`, `blocktrash`), `xfs_io`
  (drives the driver), `xfs_logprint` (read only), the kernel error injection knobs (errortag) for crash and interrupted states.

## 3. Checker and verdict mapping

Record-format sections 7 and 10.

- Checker: `xfs_repair`. Phase 2 runs `xfs_repair -n -f [-l <log>] [-r <rt>] <data>` first, then
  `xfs_repair -e -f [-l <log>] [-r <rt>] <data>` on a copy, then `-n` again on the repaired copy.

| Verdict | `xfs_repair` result |
|---|---|
| clean | `-n` exit 0 |
| fixed | `-n` exit 1, `-e` exit 4 (or 0), then `-n` exit 0 |
| problem left | `-e` exit 0 or 4, then `-n` exit 1 |
| aborted | exit 1 from a runtime error (do_error) or exit 2 (dirty log, or log head and tail not found) |

- Edges: a dirty log makes the repair run refuse with exit 2 and change nothing; `-L` zeroes the log first (a destructive repair,
  observed separately). `-n` on a dirty log goes on and may report findings that log replay would have fixed. NEEDSREPAIR is
  cleared by a successful repair.
- The log: the XFS log (internal, or on the external log device). The reader replays it on every mount without `norecovery`, also
  `ro`; the checker does not replay it (it refuses, or `-L` zeroes it). A replay by the reader counts as a write.
- A dirty log that the driver replays normally is `reads-as-valid` in a case. "Starting recovery" and "Ending recovery" are routine
  notices about the volume's state, not messages about the form, so they do not count as a logged message in record-format
  section 7; `logical_effect` may mention them. `warn-continue` is for a further warning or error about the form itself, such as a
  torn write whose log head is truncated.
- The reader's open step and read: `mount -t xfs -o ro[,norecovery][,logdev=<f>][,rtdev=<f>]` of loop devices, then file
  reads, `stat`, `getfattr`/`listxattr`, `readlink`, `FS_IOC_FSGETXATTR`; offline `xfs_db -r`.
- Authority and reference reader: one codebase (libxfs is shared); where the kernel and xfsprogs disagree, `expected.reader`
  follows the kernel and `expected.checker` follows xfs_repair; the difference goes in `notes`. Kernel configuration matters:
  v4 filesystems need `CONFIG_XFS_SUPPORT_V4` (default n since 2025) and ASCII-CI needs `CONFIG_XFS_SUPPORT_ASCII_CI`: the standard
  build host enables both, and the record says so in `notes` where the result differs without them.

## 4. Key mapping and build host

Record-format sections 4 and 6.

- Option keys: `<tool>:<option>` for mkfs.xfs, xfs_repair, xfs_admin, xfs_db, xfs_io, xfs_growfs, xfs_quota, xfs_copy,
  xfs_mdrestore, xfs_spaceman; suboptions are values of their option key (`mkfs.xfs:-d` with `agcount=4`); rows of
  `catalog/xfs/keys.tsv`. Mount options: `mount:<option>`.
- Configuration keys: `mkfs.xfs.conf:<section>/<key>` (mkfs -c config files).
- Settings of this format that look like actions: none known. Actions that look like settings: `xfs_admin -U`, `-L`, `-O` change
  the superblock of an existing volume (an operation; the form it leaves is a case).
- Standard build host: Linux v7.3 with `CONFIG_XFS_FS`, `CONFIG_XFS_SUPPORT_V4`, `CONFIG_XFS_SUPPORT_ASCII_CI`, `CONFIG_XFS_RT`,
  `CONFIG_XFS_QUOTA`, `CONFIG_XFS_POSIX_ACL`, `CONFIG_XFS_ONLINE_SCRUB`, `CONFIG_XFS_DEBUG` off; xfsprogs v7.3.0. Named in
  `sources.json` `environment` when Phase 2 builds it.
- Closed-writer base dumps: none.

## 5. Reference kinds

Record-format section 5. The closed list of references a field edit may use to locate an allocator-placed structure:

- the superblock of AG k (k = 0 the primary); the AGF, AGI or AGFL of AG k (sectors 1, 2, 3 of the AG)
- inode N (by number, or the inode of path P); its core, data fork, or attr fork (at di_forkoff * 8 into the literal area)
- extent record n of the data or attr fork of inode N; the bmbt block at level l, index n, of inode N
- the root (or the block at level l, index n) of the bnobt, cntbt, inobt, finobt, rmapbt or refcountbt of AG k
- the directory entry of path P; the directory data, leaf, node or free block n of directory D
- the attribute entry with name A of inode N; the remote value block of that entry
- the dquot of type T and id X
- log record n of the internal or external log; the log item n of that record
- the realtime superblock; the header of rtgroup g; the rt bitmap or summary block n; the root of the rtrmapbt or rtrefcountbt
  of rtgroup g
- the metadir inode of path P

Locators: `catalog/xfs/locators.tsv`. Edit values: big-endian integers written as numbers (`0x...` or decimal) with the field
width from the struct list; byte strings as hex; fills as `fill <byte> <length>`. Checksum handling is stated per edit (v5:
recompute the CRC32C or leave it stale on purpose). Expressions of named fields of the base are allowed for derived offsets
(`sb_agblocks * sb_blocksize`).

## 6. Objects and granularity

Record-format section 11.

- Objects: volume (superblock, AG headers, geometry); free space (bnobt, cntbt, AGFL); inode (core, inobt, finobt, sparse chunks);
  data fork (local, extents, bmbt); directory (shortform, block, leaf, node, free index); attribute fork (shortform, leaf, node,
  remote values, parent pointers); symlink; special file; rmap; refcount and shared extents; quota (dquot, quota inodes);
  log (record headers, items, intents); realtime (bitmap, summary, rtgroups, rt btrees, rtsb); zoned realtime; metadir.
- Granularity: one case per on-disk form that changes how a reader interprets the structure (a fork format, a block form, a
  version, a feature bit's layout change, a threshold). The v4 and v5 forms of one structure are one case with a v4/v5 variant
  where only the header and checksum differ, two cases where the layout differs (inode v2 against v3, dir2 against dir3 headers
  with different entry layout).

## 7. Format-specific rulings

- `area` is the area name in lower case (`dir`, `log`, ...), as in section 0 (v1).

- The superblock version (v4 or v5) is a setting: `requires` names `mkfs.xfs:-m crc=0` or `crc=1`; a case that exists in both
  is written once with `variants` (pre-flight, 2026-12-19, from the user's scope ruling).
- A fixture with an external log or a realtime device is a set of files named by role: `data` (the data device), `log` (the external log) and `rt` (the realtime device).

## 8. Scoped view keys

The view keys that only XFS has (`_shared/fixture.md` section 4), one row per key; the texts are `REGISTRY` in
`.claude/skills/corpus-xfs/scripts/phase2.py`, and `observe.py` writes the rows of a fixture's keys to
`.corpus-work/xfs/observe/<slug>.registry.md`. A key the plug-in adds goes in both. Not yet reviewed by the user.

- **Source** is `reader` for every key: the v7.3 kernel driver in the build VM, on a read-only mount: `norecovery`, or of a dirty log one that replays it. The values of the
  bytes themselves are the tally's facts (`catalog/xfs/facts.md`), read by `tally_xfs.py` from the disk; the second oracle compares
  the pairs the Meaning column names.
- **Kind** is `named` (a word or a list of flag names), `number` or `object` (a structure).

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `xfs:ag_geometry` | Volume: XFS_IOC_AG_GEOMETRY of each AG; pairs with the fact xfs:ag.headers (length, icount, ifreecount) | `object` | list of {length, freeblks, icount, ifree}, by AG | `reader` |
| `xfs:blksize` | Entry: statx stx_blksize | `number` | bytes | `reader` |
| `xfs:blocks` | Entry: statx stx_blocks (di_nblocks and delayed blocks); pairs with the fact xfs:inode.nblocks | `number` | 512-byte units | `reader` |
| `xfs:bulkstat` | Entry: XFS_IOC_BULKSTAT of the inode, any type: extents (bs_extents64), aextents, forkoff, the bytes of the fork offset, extsize_blks, cowextsize_blks; pairs with the facts xfs:inode.nextents, anextents and forkoff (8-byte units) | `object` | {extents, aextents, forkoff, extsize_blks, cowextsize_blks} | `reader` |
| `xfs:counts` | Volume: XFS_IOC_FSCOUNTS: freedata, freertx, freeino, allocino (the in-core counters) | `object` | {freedata, freertx, freeino, allocino} | `reader` |
| `xfs:fiemap` | Entry: FS_IOC_FIEMAP of the data; file only, a directory has no such call; a realtime file's physical offsets are on the realtime device; pairs with the fact xfs:data.extents (touching extents joined) | `object` | list of {logical, physical, length} in bytes with flags (FIEMAP_EXTENT_* names, lowercase) | `reader` |
| `xfs:fiemap_xattr` | Entry: FS_IOC_FIEMAP with FIEMAP_FLAG_XATTR (the attribute fork); file only | `object` | as xfs:fiemap | `reader` |
| `xfs:fsx_cowextsize` | Entry: FS_IOC_FSGETXATTR fsx_cowextsize; file and dir only; pairs with the fact xfs:inode.cowextsize | `number` | bytes | `reader` |
| `xfs:fsx_extsize` | Entry: FS_IOC_FSGETXATTR fsx_extsize; file and dir only; pairs with the fact xfs:inode.extsize | `number` | bytes | `reader` |
| `xfs:fsx_nextents` | Entry: FS_IOC_FSGETXATTR fsx_nextents, the data fork's extents in core (a local fork counts as size/16); file and dir only; pairs with the fact xfs:inode.nextents | `number` | count | `reader` |
| `xfs:generation` | Entry: FS_IOC_GETVERSION (di_gen); file and dir only; pairs with the fact xfs:inode.generation | `number` | u32 | `reader` |
| `xfs:geometry` | Volume: XFS_IOC_FSGEOMETRY; pairs with the facts xfs:sb.* (blocksize, agblocks, agcount, logblocks, sectsize, inodesize, imax_pct, dblocks, rblocks, rextents, logstart) | `object` | struct xfs_fsop_geom by field name without version, uuid, sick and checked; sizes as the driver gives them; flags: list of XFS_FSOP_GEOM_FLAGS_* names, lowercase, of which `attr` and `quota` say only what is in use | `reader` |
| `xfs:log_recovery` | Volume: the kernel log lines of the log recovery this mount did; null when it did none (norecovery) | `object` | list of the lines, without time and device | `reader` |
| `xfs:mount_options` | Volume: the superblock options /proc/self/mountinfo shows for the view mount | `named` | list of option words as the driver prints them | `reader` |
| `xfs:projid` | Entry: FS_IOC_FSGETXATTR fsx_projid; file and dir only; pairs with the fact xfs:inode.projid | `number` | u32 | `reader` |
| `xfs:rdev` | Entry: statx rdev major and minor, for a device node; null otherwise; pairs with the fact xfs:inode.rdev | `number` | [major, minor] | `reader` |
| `xfs:rtgroup_geometry` | Volume: XFS_IOC_RTGROUP_GEOMETRY of each realtime group; null without groups | `object` | list of {length, writepointer}, by group | `reader` |
| `xfs:statfs_bavail` | Volume: statfs f_bavail | `number` | blocks | `reader` |
| `xfs:statfs_bfree` | Volume: statfs f_bfree | `number` | blocks | `reader` |
| `xfs:statfs_blocks` | Volume: statfs f_blocks: sb_dblocks less an internal log; sb_rblocks when the root directory has rtinherit | `number` | blocks | `reader` |
| `xfs:statfs_bsize` | Volume: statfs f_bsize; pairs with the fact xfs:sb.blocksize | `number` | bytes | `reader` |
| `xfs:statfs_ffree` | Volume: statfs f_ffree | `number` | inodes | `reader` |
| `xfs:statfs_files` | Volume: statfs f_files | `number` | inodes | `reader` |
| `xfs:statfs_flags` | Volume: statfs f_flag of the read-only view mount | `named` | list of ST_* names, lowercase | `reader` |
| `xfs:statfs_frsize` | Volume: statfs f_frsize | `number` | bytes | `reader` |
| `xfs:statfs_namemax` | Volume: statfs f_namemax | `number` | bytes | `reader` |
| `xfs:statx_attributes` | Entry: statx stx_attributes (masked by stx_attributes_mask) | `named` | list of STATX_ATTR_* names, lowercase | `reader` |
| `xfs:xflags` | Entry: FS_IOC_FSGETXATTR fsx_xflags; file and dir only; pairs with the facts xfs:inode.flag.* and xfs:inode.flag2.* | `named` | list of FS_XFLAG_* names, lowercase | `reader` |
