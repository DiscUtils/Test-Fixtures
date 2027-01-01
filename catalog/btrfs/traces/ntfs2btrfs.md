# Writer trace: ntfs2btrfs 20260810

Read for one question only: which forms does it leave that Linux tools do not write, or write only rarely. It is no authority for
the format. All claims are read from source; nothing was run. Compared with `linux:` and `btrfs-progs:` v7.3. Line numbers without
a file are `ntfs2btrfs:src/ntfs2btrfs.cpp`.

## 1. What it writes

- **Input limits** (:3691 `convert`): NTFS cluster a multiple of 4096 and at most 1 MiB. The sector size stays 4096, so every form
  below that depends on the cluster size needs clusters above 4 KiB. Device size is the NTFS size rounded down to 4096.
- **Super block** (:887 `write_superblocks`): generation 1, node size 16384, sector size 4096; incompat MIXED_BACKREF,
  BIG_METADATA, EXTENDED_IREF, SKINNY_METADATA, NO_HOLES, plus COMPRESS_LZO or COMPRESS_ZSTD by option; compat_ro 0, no log, no
  backup roots; any of the four checksum types. Copies at 64 KiB, 64 MiB, 256 GiB and 1 PiB where they fit (:980).
- **Chunks** (:246 `create_data_chunks`, :419 `add_chunk`, :456 `allocate_metadata`): all SINGLE. One data chunk per 128 MiB region
  that is in use; logical address = device offset + 1 MiB (:142); the first starts at 1 MiB and is 127 MiB long (:357); the last is
  cut to 64 KiB (:263). Metadata chunks 128 MiB, system 32 MiB.
- **Moved clusters** (:3518 `protect_cluster`, :3564 `protect_superblocks`): the first MiB, the super block areas and the tail are
  copied elsewhere; files and the image point to the copies.
- **Trees** (:3734-3806): root, extent, chunk, device, FS, data relocation, checksum, image (256) and UUID. No free space tree or
  cache, no quota.
- **Image** (:1218 `add_image_subvol`, :1274 `create_image`): read-only subvolume `image` at index 2 of the root, with one file
  `ntfs.img` over the whole old volume; the files share its extents.
- **Inodes** (:2015 `add_inode`): number = MFT record + 257 (:149); mode 0755, 0644 or symlink 0644, or uid, gid, mode, rdev from the
  WSL attributes (:2508-2597); times by :1607 `win_time_to_unix`; `-d` sets NODATACOW and NODATASUM (:2888).
- **Names** (:1617 `link_inode`, :1141 `add_inode_ref`): DIR_ITEM, DIR_INDEX and INODE_REF; hard links are more records in
  one INODE_REF, never INODE_EXTREF; a name above 255 bytes is cut (:2219).
- **Attributes** (:1918 `set_xattr`): `security.NTACL`, `user.DOSATTRIB`, `user.reparse` (directories only, :3165), a named stream as
  `user.<stream>` (:2107-2199), `security.capability`.
- **Extents**: data left in place is mapped as it lies, cut at 128 MiB (:2951); sparse parts and parts beyond the valid data length
  have no item (:2905-2949); rewritten data (NTFS-compressed, resident, symlink targets) is inline up to 2048 bytes (:3090), else in
  regular extents up to 128 MiB, or 128 KiB compressed by zlib, LZO or zstd (:2963-3089, compress.cpp).
- **Checksums** (:3333 `calc_checksums`): over used data, not for NODATASUM.
- **Rollback** (rollback.cpp) reads the btrfs volume and restores NTFS; it leaves no btrfs form.

## 2. Forms it alone writes

| # | Area | Structure, field and exact form | Written at | Linux writer | Linux reader | btrfs check | Reader mistake it would catch |
|---|---|---|---|---|---|---|---|
| 1 | dir | Duplicate name in one directory: two DIR_INDEX items, and two records in the one DIR_ITEM, with the same name and different targets. (a) The NTFS root holds an entry named exactly `image`: record 1 is the subvolume 256 (index 2), record 2 the converted inode. (b) Two long NTFS names in one directory whose UTF-8 form, cut to 255 bytes, is equal (the source has a FIXME for it) | ntfs2btrfs:src/ntfs2btrfs.cpp:1645 link_inode; :1218 add_image_subvol; :2219 (cut) | linux:fs/btrfs/dir-item.c:230 btrfs_check_dir_item_collision and :22 insert_with_overflow (-EEXIST); btrfs-convert picks a free name, btrfs-progs:convert/main.c:1143 link_image_subvolume | accept: linux:fs/btrfs/tree-checker.c:548 check_dir_item has no duplicate check; readdir lists both, lookup takes the first record (dir-item.c:369 btrfs_match_dir_item_name), so in (a) the file is hidden behind the subvolume | error `dup filename`, not repairable: btrfs-progs:check/main.c:1449 check_for_dupe_filenames; mode-lowmem.c:1897 | A reader that fills a dictionary keyed by name throws on the second entry, so the whole directory (here the root) cannot be listed. |
| 2 | file | Regular extents past the end of the file. (a) NTFS clusters above 4 KiB: the last extent's num_bytes is whole clusters (64 KiB clusters, size 5000: num_bytes 65536, not 8192). (b) A non-directory with a reparse point that is no symlink and with non-resident data: size is the length of the reparse buffer, but the extents of the original data stay, whole EXTENT_DATA items after the end included | ntfs2btrfs:src/ntfs2btrfs.cpp:2951 add_inode (mapped extents); :2855 (size from the reparse buffer) | linux:fs/btrfs/inode.c:1374 cow_file_range aligns to one sector; inode-item.c:566 btrfs_truncate_inode_items cuts to one sector. Rare elsewhere: a size that lags at a crash without NO_HOLES (file-item.c:46), ext4 blocks past the end taken over by btrfs-progs:convert/source-ext2.c:334 iterate_file_extents. Preallocated (type 2) extents past the end are common and another form | accept: the read stops at the inode size (linux:mm/filemap.c:2821; fs/btrfs/extent_io.c:1063) | clean: only an end below the size is looked for (btrfs-progs:check/main.c:883; mode-lowmem.c:2247) | A reader that returns whole extents, or takes the length from the last extent, returns bytes after the end of the file or overruns a buffer of the inode's size. |
| 3 | inode | Symlink target in a regular extent: target above 2048 UTF-8 bytes, one EXTENT_DATA of type 1, data zero-padded to 4 KiB; compressed if a compression option is on and a cluster is saved | ntfs2btrfs:src/ntfs2btrfs.cpp:2859, :2963 add_inode | linux:fs/btrfs/inode.c:9071 btrfs_symlink (inline always, -ENAMETOOLONG above the limit); btrfs-progs:convert/source-ext2.c:404 and mkfs/rootdir.c:390 add_symbolic_link (inline) | refuse the target: -EUCLEAN `regular/prealloc extent found for non-regular inode` (linux:fs/btrfs/inode.c:7329 btrfs_get_extent); the rest of the volume reads | error `file extent too large`, not repairable: btrfs-progs:check/main.c:1800; mode-lowmem.c:2140 | A reader that takes the target from the bytes after the 21-byte extent header returns the disk_bytenr and length fields as the target. |
| 4 | inode | Device, FIFO or socket inode with data: size is the length of the NTFS reparse buffer and an inline EXTENT_DATA holds that buffer, beside the mode (and rdev) from the WSL attributes | ntfs2btrfs:src/ntfs2btrfs.cpp:2508-2597 (mode, rdev); :2855, :3090 (size, inline item) | linux:fs/btrfs/inode.c:7026 btrfs_mknod (size 0, no extent item); btrfs-convert copies data for regular files and symlinks only | accept: init_special_inode, data never read, size shown as stored (linux:fs/btrfs/inode.c:4269) | error `bad file extent`, not repairable: btrfs-progs:check/main.c:848; mode-lowmem.c:2123 | A reader that decides by size or by the presence of data that an inode is a regular file exposes a device or FIFO as a small file. |
| 5 | inode | Time before 1970 stored as a huge positive second count (unsigned wrap): FILETIME 0 gives sec 1833029933770, nsec 955161600, about year 60056; in atime, mtime, ctime and otime | ntfs2btrfs:src/ntfs2btrfs.cpp:1607 win_time_to_unix | Rarely, not never: Linux stores an earlier date as negative seconds; a value this large only when a program sets it (linux:fs/attr.c:468 timestamp_truncate, no limit set in fs/btrfs/super.c:965), and never in otime that way | accept as is: linux:fs/btrfs/inode.c:4120 btrfs_read_locked_inode | clean: times are not checked | A reader that converts to a date type that ends at year 9999 throws, and the file cannot be listed or opened. |
| 6 | file | LZO extent with segments of one NTFS cluster, not one sector: clusters above 4 KiB and `-c lzo`. Each segment expands to cluster_size bytes, padding before a length word is applied at cluster_size boundaries (a length word may cross a 4 KiB boundary), and disk_num_bytes is rounded up to the cluster | ntfs2btrfs:src/compress.cpp:98 lzo_compress; called at ntfs2btrfs.cpp:3017 | linux:fs/btrfs/lzo.c:307 and :249 (one sector per segment); btrfs-progs:mkfs/rootdir.c:590-625 (the same) | refuse the read, mount is fine: linux:fs/btrfs/lzo.c:448 (-EUCLEAN, a sector or more of slack), :480 (-EIO, segment too big), or the decompressor's output overrun after :511 (-EIO) | clean: data is checked by checksum only, not decompressed | A reader that places segment n at n * 4096 of its output returns wrong data and no error, where Linux gives an I/O error. |

Notes for the catalog:

- Form 1 breaks BTRFS-DMG-DIR-017 (names in one directory are unique), form 6 a rule that a segment expands to at most one sector.
  Forms 1 and 4 are errors for the checker although the Linux reader accepts them.
- Form 4: that WSL itself leaves a reparse point beside a device or FIFO mode is `unobserved`; the converter only needs both present.
- Form 6: whether NTFS allows compressed files (attribute or WOF) with clusters above 4 KiB is `unobserved`; `-c lzo` also
  recompresses the data of files that are rewritten for other reasons, and the source refuses no such volume.

## 3. Looked at and dropped

Also written by btrfs-convert, so no new form:

- Image subvolume whose file shares extents with the files, moved super block areas (btrfs-progs:convert/main.c:1299, :1341).
- Data left where the old file system put it, extents not in file order: the same.

Written by Linux too:

- SINGLE metadata and system chunks, logical address different from the device offset: `mkfs.btrfs -m single` and any later chunk.
- Super block copy fields, cache_generation 0 without a cache (btrfs-progs:mkfs/common.c:498), all four checksum types.
- Sparse and never-written parts without items: NO_HOLES. Also a reparse file whose data is all sparse: a plain hole.
- Inline data up to 2048 bytes, inline symlinks, extents up to 128 MiB, 128 KiB compressed extents, NODATACOW and NODATASUM.
- Several records in one INODE_REF, several names of one hash in one DIR_ITEM, DIR_INDEX from 2 or 3.
- LZO with 4 KiB clusters: the framing is the one Linux uses.

Differs, but no reader mistake can be named:

- First chunk of 127 MiB, last chunk in 64 KiB steps, a 32 MiB system chunk: ordinary chunk items.
- No backup roots, generation 1 everywhere, total_bytes below the partition size, no free space tree or cache.
- FS tree root item without a UUID, UUID tree with the image only: a file reader reads neither.
- Label copied with the wrong length (:853), so bytes after its NUL may be left over: a reader stops at the first NUL.
- zlib and zstd extents rounded up to a cluster above 4 KiB, so more than a sector of zeros follows the stream: decoders stop at its end.
- Symlink mode 0644 where Linux has 0777; `user.DOSATTRIB` on symlinks, which the VFS refuses to read (linux:fs/xattr.c:155).
- Contents of the NTFS attributes: ordinary xattr items; the fixed name hashes in the source were recomputed and are right.
- Names with an unpaired surrogate become U+FFFD: ordinary UTF-8.
- Time 0 on the root directory and the image file: 1970.
- rdev from LXATTRB copied unconverted (:2572), from $LXDEV converted (:2548): a wrong value, not another form.
- Order and generation of extent items: `space` area; a file reader does not read them.

Refused by the Linux reader, from odd input; leads for an invariant only:

- Data chunk of length 0 when the used tail of the device is below 64 KiB (:263, :360): refused, linux:fs/btrfs/tree-checker.c:996.
- Mode from `$LXMOD` passed through without a type or with unknown bits: refused, linux:fs/btrfs/tree-checker.c:1208 check_inode_item.

Out of scope: send streams, zoned, experimental features (constants only), encryption (encrypted NTFS files are skipped, :2064).
