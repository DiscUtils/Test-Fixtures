# Trace: the tools as writers beside mkfs.btrfs.md (mkfs options it lacks, btrfstune, btrfs-convert, btrfs commands), v7.3

Read from source; nothing was run. `P:` = btrfs-progs v7.3, `L:` = linux v7.3 `fs/btrfs/`. Already elsewhere: `-n`, `-s`, `-M`, `-O` and its guards, `-L`/`-U` limits, `--subvol` (ro, default), csum names in `traces/mkfs.btrfs.md`; `btrfstune -S` (seed) in `traces/driver-dev.md`; reflink, verity, compression by the driver in `traces/driver-file.md`; set-default, read-only in `traces/driver-subvol.md`.

## mkfs.btrfs option: --csum / --sectorsize / -n / -L / -U [BTRFS-CSUM BTRFS-SB]

- `--csum` and `--checksum` are the same option (P:mkfs/main.c:1574-1576): see mkfs.btrfs.md, other guards. `csum_type`: crc32c 0, xxhash 1, sha256 2, blake2 3.
- `--sectorsize` = `-s`; `-n` small: floor max(sectorsize, 4096); `-L`, `-U`: no further branches beyond mkfs.btrfs.md.

## mkfs.btrfs option: --rootdir file data [BTRFS-FILE BTRFS-SYMLINK]

- Empty file: no extent. Inline when size <= BTRFS_MAX_INLINE_DATA_SIZE and size < sectorsize (P:mkfs/rootdir.c:1544): up to **4095** bytes on 4 KiB sectors; the driver's 2048 `max_inline` default does not apply. nbytes = size.
- Symlink: inline extent of target plus NUL; ram_bytes = nbytes = length + 1 (P:mkfs/rootdir.c:390).
- Regular extents: at most 1 MiB each (`MAX_EXTENT_SIZE`, P:mkfs/rootdir.c:732), num_bytes rounded up to the sector. Source holes are found by SEEK_DATA/SEEK_HOLE and passed to the hole insert (with no-holes: no item), up to 1 GiB a step (P:mkfs/rootdir.c:930).

## mkfs.btrfs option: --compress [BTRFS-COMP]

- Values `no`, `zlib`, `lzo`, `zstd`, each with `:level` (lzo 1; 0 = default); over the maximum is refused (P:mkfs/main.c `parse_compression`). Without `--rootdir`: refused.
- Inline-size file: compressed inline if the helper succeeds, else plain inline (P:mkfs/rootdir.c:1544-1610).
- Regular: tried only when the data run is longer than one sector (P:mkfs/rootdir.c:930); input per extent at most `BTRFS_MAX_COMPRESSED` (P:mkfs/rootdir.c:860). Incompressible at the start of a file: inode flag NOCOMPRESS set, plain extents. A file that compressed gets inode flag COMPRESS (P:mkfs/rootdir.c:898).
- Never compressed: NODATACOW or NODATASUM files, NOCOMPRESS files, any file under `--reflink`.
- No `btrfs.compression` xattr is added by this option (no setter seen in rootdir.c).

## mkfs.btrfs option: --inode-flags [BTRFS-INODE BTRFS-CSUM]

- `flags:path`, flags `nodatacow`, `nodatasum` (comma list); other flag or no colon: refused; needs `--rootdir` (P:mkfs/main.c:1287).
- `nodatacow`: inode NODATACOW, and NODATASUM only on a regular file; `nodatasum`: NODATASUM (P:mkfs/rootdir.c:1727). A NODATASUM file has no checksum items.
- Applied to the named inode; inheritance by entries below a flagged directory was not read.

## mkfs.btrfs option: --reflink / --shrink [BTRFS-FILE]

- `--reflink`: needs `--rootdir`; data goes into the image with FICLONERANGE (P:mkfs/rootdir.c:744), so source and image must share a file system that supports it. Block-aligned ranges only; a last partial block is copied. On disk: ordinary regular extents, **not** shared inside the image.
- `--shrink` needs `--rootdir` (effect on layout not traced).

## btrfstune: common guards [BTRFS-SB]

- One option group per run; unmounted only; refused while a replace or balance is recorded; `-m -M -u -U` refused with a device missing (P:tune/main.c:340-470). A failed step: "btrfstune failed", exit 1.

## btrfstune option: -m / -M (metadata_uuid) [BTRFS-DEV BTRFS-SB]

- `set_metadata_uuid` (P:tune/change-metadata-uuid.c:51). Refused on a seed. Commit 1 sets super flag CHANGING_FSID_V2; commit 2 writes the ids and clears it.
- First change: incompat METADATA_UUID, `metadata_uuid` = old fsid, `fsid` = new. Again: only `fsid` changes. Changing back to metadata_uuid: bit cleared, field zeroed. Tree block headers are not rewritten.
- Stopped between: flag CHANGING_FSID_V2 on the devices written; the kernel refuses the scan. Rerun finishes it.

## btrfstune option: -u / -U (rewrite fsid) [BTRFS-SB BTRFS-DEV]

- Refused while METADATA_UUID is active; asks unless `-f` (P:tune/change-uuid.c:235).
- Order: supers get flag CHANGING_FSID and the new fsid; the new chunk tree uuid is stored in the root tree root's header; tree blocks (from the extent tree) rewritten one by one; device items in the chunk tree; supers again; flag cleared.
- Stopped midway: flag CHANGING_FSID, tree blocks with old and new fsid mixed; refused by the kernel. Rerun resumes.

## btrfstune option: -r / -x / -n [BTRFS-LINK BTRFS-FILE]

- One commit that only ORs incompat EXTENDED_IREF / SKINNY_METADATA / NO_HOLES into the super (P:tune/main.c:50). Existing hole items and extent records stay: with `-n`, explicit hole items and gaps can both be present.

## btrfstune option: --convert-to-block-group-tree / --convert-from-block-group-tree [BTRFS-SPACE]

- To: needs free space tree VALID; sets NO_HOLES; commit 1 creates tree 11 and sets flag CHANGING_BG_TREE; items move from the last block group backwards, a commit each 16; end: flag cleared, compat_ro BLOCK_GROUP_TREE set (P:tune/convert-bgt.c:33).
- From: the reverse (P:tune/convert-bgt.c:157).
- Stopped midway: flag CHANGING_BG_TREE, block group items split between extent tree and tree 11; refused by the kernel; rerun resumes.

## btrfstune option: --convert-to-free-space-tree [BTRFS-SPACE]

- Refused if FREE_SPACE_TREE_VALID. Clears a stale v2 tree, then the v1 cache, then builds tree 10 and sets both compat_ro bits and cache_generation 0 in one commit (P:tune/main.c:68, P:kernel-shared/free-space-tree.c `btrfs_create_free_space_tree`). No super flag marks a stop; a stop before the last commit leaves no cache or v2 bits as before.

## btrfstune option: --csum [BTRFS-CSUM]

- `#if EXPERIMENTAL` only (P:tune/main.c:315): a normal build does not have it.
- Phases (P:tune/change-csum.c): (1) root tree item (-13 CSUM_CHANGE, TEMPORARY_ITEM 248, new type) and flag CHANGING_DATA_CSUM, committed (:332); new data sums stored under objectid -13 (:236); (2) old data sums deleted, new items renamed to the csum objectid (:463), flag becomes CHANGING_META_CSUM; (3) tree blocks rewritten with the new sum (:610); (4) super `csum_type` = new, flags cleared, item deleted.
- Stopped midway: either flag refuses the mount. Data phase: `csum_type` old, both sum sets in the tree. Metadata phase: blocks with old and new sums mixed, `csum_type` old. Rerun with the same type resumes (:1008).
- Quota options (`--enable-simple-quota`, `--remove-simple-quota`) not traced.

## base: btrfs-convert from ext4, defaults [BTRFS-FILE BTRFS-CHUNK BTRFS-SUBVOL]

- Defaults: data checksums on, inline on, xattrs on, crc32c, nodesize max(page size, 16 KiB), label empty (`-l` sets, `-L` copies) (P:convert/main.c:1904-1916, :1354). Sector size = ext block size (must be >= 4096).
- Allowed `-O`: mixed_backref, default_subvol, big_metadata, extref, skinny-metadata, no-holes, free-space-tree, block-group-tree, quota (P:common/fsfeatures.h:64). No mixed-bg, raid56.
- Refused source: needs journal recovery; no filetype feature; unsupported ro_compat (P:convert/source-ext2.c:42).
- Chunks (P:convert/main.c:672, :924; P:convert/common.c:812): used source ranges grown to >= 32 MiB become DATA chunks, each <= min(1 GiB, 10 % of the device), **logical = physical**; SYSTEM 4 MiB and METADATA 32 MiB taken from free space, also 1:1. All single (no profile bits). Chunks allocated later need not be 1:1. No chunk covers 0..1 MiB or the 64 KiB at super copies 1 and 2 (reserved ranges, P:convert/source-fs.c:35).
- Free space: built as free space tree at the end (P:convert/main.c:1169).
- Subvolume 256 `ext2_saved` (also for ext4; name gets a digit on collision), entry in the top directory, holds file `image` (inode 257, mode 0400, inode flag READONLY) (P:convert/main.c:798, :1113). The subvolume root itself is made writable (`btrfs_make_subvolume(..., false)`, P:convert/main.c:976).
- `image` (P:convert/main.c:225, :798): size = device size; used blocks as regular extents with disk_bytenr = file offset, each <= 128 MiB and within one block group; unused ranges are holes: **no item** with no-holes (P:kernel-shared/file-item.c `btrfs_insert_file_extent`), explicit disk_bytenr 0 items with `^no-holes`.
- Reserved ranges of `image`: used source blocks there are copied to newly allocated extents (disk_bytenr != file offset); the rest hole (P:convert/main.c:365). Source super and group descriptors in the first 1 MiB are read through these.
- Rollback (`-r`): left out.

## btrfs-convert: files of the converted volume [BTRFS-FILE BTRFS-INODE BTRFS-DIR BTRFS-XATTR]

- Inode number = ext inode + 254 (root 2 -> 256; `lost+found` 11 -> 265). Reserved ext inodes skipped. generation = transid = 1; otime 0; nanoseconds only from large ext inodes; dirs nlink 1, size = sum of 2 * name length; rdev copied for special files (P:convert/source-ext2.c:788).
- Flags copied: APPEND, SYNC, IMMUTABLE, NODUMP, NOATIME, DIRSYNC.
- Names: DIR_ITEM, DIR_INDEX from 2 in ext directory iteration order, INODE_REF.
- File extents share the image's data extents (extent refs 2): disk_bytenr = start of the image's extent, `offset` into it, ram_bytes = disk_num_bytes = the whole image extent (P:convert/common.c:1005, P:convert/source-fs.c:248). So partly used extents are normal. Data in reserved ranges points at the relocated copy.
- ext4 unwritten (preallocated) extents become holes (P:convert/source-ext2.c:307). No PREALLOC items.
- Inline choice (P:convert/source-ext2.c:387): inline on, data is one run starting at block 0, size <= min(leaf limit, sectorsize - 1): inline, uncompressed, the block copied (no shared extent). `-n`: never, except fast symlinks.
- Symlinks: fast ones always inline, **no NUL** (size = nbytes = length); ones with a data block go through the extent path with inline and csum forced on (P:convert/source-ext2.c:484).
- No compression. Holes: as for `image`.

## btrfs-convert option: -d (no data checksums) [BTRFS-CSUM]

- `image` gets READONLY|NODATASUM, every regular file NODATASUM; directories and symlinks do not get the flag from this option. No csum items for file data (P:convert/main.c:798, P:convert/source-ext2.c:971).
- With checksums, sums are computed once over the image's ranges (holes none); files share them.

## command: btrfs filesystem label, btrfs property set label [BTRFS-SB]

- Longer than 255 bytes refused (P:common/filesystem-utils.c:65). Mounted: SET_FSLABEL; `strscpy` into the super label and commit (L:ioctl.c:4102): no zero fill past the NUL is guaranteed by the call, so bytes of an older longer label can remain.
- Unmounted: `strncpy_null` into the super label, one commit (P:common/filesystem-utils.c:78).

## command: btrfs property set compression [BTRFS-XATTR BTRFS-COMP]

- fsetxattr `btrfs.compression` (P:cmds/property.c:171); driver: value stored verbatim as XATTR_ITEM (L:props.c `btrfs_set_prop`). Valid: any value that **starts with** zlib, lzo or zstd (so `zstd:3`, or junk after the name, is stored as given; L:compression.c `btrfs_compress_is_valid_type`), or exactly `no`, `none`; else EINVAL.
- Effect (L:props.c `prop_compression_apply`): algorithm: inode flag COMPRESS, lzo/zstd set their incompat bit at once; `no`/`none`: flag NOCOMPRESS. Empty value: xattr removed, both flags cleared. Existing extents are not rewritten.

## command: btrfs quota enable [--simple], qgroup limit [BTRFS-SPACE]

- Ioctl QUOTA_CTL (L:qgroup.c:997). Status item flags ON; full quota: also INCONSISTENT and a rescan is started; `-s`: SIMPLE_MODE, incompat SIMPLE_QUOTA, enable_gen = transid + 1, no INCONSISTENT (L:qgroup.c:1100-1117). Extents written before enable_gen have no owner reference.
- `qgroup limit` writes the qgroup's limit item through ioctl QGROUP_LIMIT; a limit already reached only affects later writes.

## command: btrfs rescue [BTRFS-LOG]

- `zero-log`: sets super `log_root` and level to 0 in all supers, nothing else (P:cmds/rescue.c:182): fsynced changes are lost; the log blocks stay on disk unreferenced.
- No stub of the areas read here names another rescue command; super-recover, chunk-recover, fix-device-size: not traced.

## Corrections to the stubs

- BTRFS-VAL-EXTENT-013: unused ranges of `image` are holes without items on a default (no-holes) convert; the subvolume is `ext2_saved` for ext4 too.
- BTRFS-VAL-EXTENT-002: a 4095-byte inline extent needs no raised `max_inline` when `mkfs.btrfs --rootdir` writes it.
- BTRFS-DMG-CSUM-014: `btrfstune --csum` exists only in an experimental build, so a normal build reaches the state by field edit.
