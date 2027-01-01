# Writer trace: WinBtrfs v1.10

Read for one question only: which forms does it leave that Linux tools do not write, or write only rarely. It is no authority for
the format. All claims are read from source; nothing was run. Compared with `linux:` and `btrfs-progs:` v7.3. Not read in full:
the free space, balance and extent tree code, and the ACL code (searched for its writers only).

## 1. What it writes

- **Formatter** (`winbtrfs:src/ubtrfs/ubtrfs.c:1044 write_btrfs`): one SYSTEM and one METADATA chunk, DUP, or SINGLE on an SSD; no
  DATA chunk unless mixed; sub_stripes 0 (:416). Trees root, chunk, extent, device, checksum (empty), FS and data relocation; no
  UUID tree. Generation 1; cache_generation -1 (:804); no backup roots.
- **Default features**: format.exe (the DLL) sets EXTENDED_IREF and SKINNY_METADATA (:158) beside MIXED_BACKREF and BIG_METADATA;
  `winbtrfs:src/mkbtrfs/mkbtrfs.c:94` adds NO_HOLES and the free space tree.
- **Mount** (`winbtrfs:src/btrfs.c:4658 log_root`): a log tree is not replayed but dropped (log_root 0); the driver writes none.
- **Chunks** (`winbtrfs:src/write.c:367 alloc_chunk`): 64 KiB stripes; sub_stripes 0 for DUP and RAID0, 1 for the others, 2 for RAID10; logical
  gaps are filled again (:119 `find_new_chunk_address`).
- **Super block** (`winbtrfs:src/flushthread.c:2404 write_superblocks`): all copies; backup roots move down, the newest in slot 3 (:2189).
- **Names** (`winbtrfs:src/treefuncs.c handle_batch_collision`): DIR_ITEM and DIR_INDEX; a hash collision is appended to the item;
  INODE_REF, then INODE_EXTREF when the item is full.
- **Attributes**: `user.DOSATTRIB` (hex text), `security.NTACL`, `user.EA`, `user.reparse`, `user.casesensitive`, `btrfs.compression`;
  a named stream is the attribute `user.<stream>` (`winbtrfs:src/create.c:2691 create_stream`), size limited by the leaf.
- **Extents** (`winbtrfs:src/write.c:4418 write_file2`): inline up to 2048 bytes, always the whole file when written; else regular extents, compressed in
  parts of 128 KiB (`winbtrfs:src/compress.c:874 write_compressed`); PREALLOC from an allocation size; hole items without NO_HOLES
  (`winbtrfs:src/flushthread.c:5266`).
- **Symlinks** (`winbtrfs:src/reparse.c:179 set_symlink`): the target through the same file writer, never compressed
  (`winbtrfs:src/btrfs_drv.h:1674 write_fcb_compressed`).
- **Subvolumes** (`winbtrfs:src/fsctl.c:254 do_create_snapshot`): root item, references and UUID tree as Linux; the UUID tree is made when absent.

## 2. Forms it alone writes

Rows 3, 4 and 5 are refused by Linux, row 2 is an error for the checker only; the others are accepted by both. Rows 2 and 3 need a setting or an order of calls that the row names.

| # | Area | Structure, field and exact form | Written at | Linux writer | Linux reader | btrfs check | Reader mistake it would catch |
|---|---|---|---|---|---|---|---|
| 1 | file | Inline extent compressed with LZO or zstd (compression 2 or 3) in a volume whose super block incompat flags lack COMPRESS_LZO (0x8) or COMPRESS_ZSTD (0x10). Files up to 2048 bytes with the property `btrfs.compression` = `lzo` or `zstd`, or the registry option CompressType; it lasts until some larger compressed extent sets the flag | winbtrfs:src/write.c:4325 compress_inline picks the type and sets no flag; only winbtrfs:src/compress.c:874 write_compressed sets it (:963) | Rarely: the mount option, property and defrag set the flag first (linux:fs/btrfs/disk-io.c:3234 compress_type; linux:fs/btrfs/props.c:340 btrfs_set_fs_incompat; defrag.c:1480), and so does mkfs (btrfs-progs:mkfs/rootdir.c:875). Only an encoded write (ioctl, `btrfs receive` of a v2 stream) stores compressed data and sets none (linux:fs/btrfs/inode.c:10095 __cow_file_range_inline) | accept: the type comes from the extent item, the flag is not looked at (linux:fs/btrfs/inode.c:7192 read_inline_extent) | clean: nothing under check/ names the two flags; the inline item passes btrfs-progs:check/main.c:1760 max_inline_size | A reader that chooses its decompressors from the super block flags refuses the file, or returns the compressed bytes as content. |
| 2 | file | Inline extent larger than one sector: type 0 at offset 0, ram_bytes 4097 up to about 16 KiB (node size less headers), uncompressed or compressed. Only with the registry option MaxInline raised above 4096 (default 2048) | winbtrfs:src/registry.c:173 max_inline (capped by the node size only); winbtrfs:src/write.c:4551 make_inline | linux:fs/btrfs/inode.c:543 can_cow_file_range_inline: never above the sector size | accept, but cut (uncompressed): the tree checker has no upper limit (linux:fs/btrfs/tree-checker.c:207 check_extent_data_item), the item counts as one sector (linux:fs/btrfs/file-item.c:1428 sectorsize), so bytes from 4096 on read as zeros. LZO with several segments is refused with -EUCLEAN (linux:fs/btrfs/lzo.c:543 lzo_decompress) | error, file extent too large: btrfs-progs:check/main.c:1777 I_ERR_FILE_EXTENT_TOO_LARGE; mode-lowmem.c `too large inline extent size` | A reader that copies the inline data into a buffer of one sector overruns it; one that returns all ram_bytes differs from Linux, which gives zeros after byte 4095. |
| 3 | file | Hole item at an unaligned file offset, without NO_HOLES: EXTENT_DATA key offset 10, type 1, disk_bytenr 0, num_bytes and ram_bytes 4086, between an inline extent of 10 bytes and a PREALLOC extent at 4096. Made by an allocation size of 8192 or more set on an empty file, then a write of 10 bytes. Volumes of format.exe have no NO_HOLES by default | winbtrfs:src/flushthread.c:5266 last_end (end of an inline extent = ram_bytes, not rounded); :4509 insert_sparse_extent; preallocation at winbtrfs:src/fileinfo.c:3585 extend_file, inline over the first sector at winbtrfs:src/write.c:4758 excise_extents | linux:fs/btrfs/inode.c:5319 btrfs_cont_expand: a hole starts at the size rounded up to the sector | refuse: -EUCLEAN `unaligned file_offset` for the whole leaf (linux:fs/btrfs/tree-checker.c:219 unaligned file_offset), so every item in that leaf is lost | error: the leaf fails btrfs-progs:kernel-shared/tree-checker.c:247 unaligned file_offset, is still used after its last copy (btrfs-progs:kernel-shared/disk-io.c:389 candidate_mirror), then overlap and bad extent (btrfs-progs:check/main.c:1746 I_ERR_FILE_EXTENT_OVERLAP) | A reader that maps by sector (offset / 4096) places the hole over sector 0 and returns zeros in place of the 10 inline bytes. |
| 4 | inode | Symlink target in a regular extent: target above 2048 UTF-8 bytes, one uncompressed EXTENT_DATA of type 1, disk_num_bytes rounded up to 4 KiB, inode size = target length; no limit at 4095 bytes. The same form as row 3 of ntfs2btrfs.md | winbtrfs:src/reparse.c:277 write_file2 (in set_symlink, no length test); winbtrfs:src/write.c:4551 make_inline | linux:fs/btrfs/inode.c:9045 btrfs_symlink (inline always, -ENAMETOOLONG from the sector size on); btrfs-progs:mkfs/rootdir.c:390 add_symbolic_link; btrfs-progs:convert/source-ext2.c:404 S_ISLNK | refuse: -EUCLEAN `regular/prealloc extent found for non-regular inode` when the target is read (linux:fs/btrfs/inode.c:7329 regular/prealloc; reached from linux:fs/btrfs/extent_io.c:1114 get_extent_map); the rest of the volume reads | error, file extent too large: btrfs-progs:check/main.c:1807 I_ERR_FILE_EXTENT_TOO_LARGE; btrfs-progs:check/mode-lowmem.c:2140 S_ISLNK | A reader that takes the target from the bytes after the 21-byte extent header returns the disk_bytenr and length fields as the target. |
| 5 | inode | XATTR_ITEM with name_len 256 or 257: a named stream whose name takes 251 or 252 UTF-8 bytes in fewer than 85 UTF-16 units (84 characters of 3 bytes: `user.` + 252 = 257) | winbtrfs:src/btrfs.c:5822 check_file_name_valid measures the UTF-8 length only from 85 units on (:5852); winbtrfs:src/create.c:2723 check_file_name_valid (create); winbtrfs:src/fileinfo.c:1903 check_file_name_valid (rename) | The VFS allows names up to 255 bytes (XATTR_NAME_MAX); the tree checker tests the same limit on what it writes and reads (linux:fs/btrfs/tree-checker.c:622 XATTR_NAME_MAX) | refuse: -EUCLEAN `dir item name len too long` for the whole leaf (linux:fs/btrfs/tree-checker.c:548 check_dir_item), so other inodes in that leaf are lost too | message from btrfs-progs:kernel-shared/tree-checker.c:611 XATTR_NAME_MAX; the leaf is still used after its last copy (btrfs-progs:kernel-shared/disk-io.c:389 candidate_mirror); exit status unobserved | A reader that keeps the name length in one byte, or the name in a buffer of 255 bytes, cuts the name or overruns. |
| 6 | inode | Time before 1970 stored as a large positive second count (unsigned wrap): 1960-01-01 is sec 1844358788170, nsec 955161600 (about year 60000), not -315619200; in otime, atime, mtime and ctime when a program sets such a date. The same form as row 5 of ntfs2btrfs.md | winbtrfs:src/btrfs_drv.h:977 win_time_to_unix (unsigned subtraction and division); winbtrfs:src/fileinfo.c:202 win_time_to_unix | Rarely: Linux stores an earlier date as negative seconds; a value this large only if a program sets it | accept as is: the seconds are copied into the inode (linux:fs/btrfs/inode.c:4120 inode_set_atime) | clean: no time field is tested in btrfs-progs:check/main.c:924 process_inode_item | A reader that converts to a date type that ends at year 9999 throws, and the file cannot be listed or opened. |
| 7 | volume | Label of exactly 256 bytes with no NUL: all of the label field (super block offset 299 to 554) is text, and the next byte is the low byte of cache_generation | winbtrfs:src/btrfs.c:1411 BTRFS_LABEL_SIZE (refuses only above 256); the formatter: winbtrfs:src/ubtrfs/ubtrfs.c:794 BTRFS_LABEL_SIZE | At most 255 bytes: linux:fs/btrfs/ioctl.c:4118 BTRFS_LABEL_SIZE; linux:fs/btrfs/sysfs.c:1105 BTRFS_LABEL_SIZE; btrfs-progs:mkfs/main.c:1632 BTRFS_LABEL_SIZE; btrfs-progs:common/filesystem-utils.c:69 BTRFS_LABEL_SIZE | accept: the volume mounts; the ioctl returns the first 255 bytes with a warning (linux:fs/btrfs/ioctl.c:4078 btrfs_ioctl_get_fslabel); the sysfs file prints up to a NUL, so past the field (sysfs.c:1080) | clean: check does not look at the label; dump-super stops at 256 (btrfs-progs:kernel-shared/print-tree.c:2260 BTRFS_LABEL_SIZE) | A reader that looks for the NUL past the field appends bytes of cache_generation to the label, or throws when it finds none in the field. |

Row 4 is the form of `traces/ntfs2btrfs.md` row 3; Linux refuses both at `linux:fs/btrfs/inode.c:7329`.

## 3. Looked at and dropped

Linux writes the same:

- Inline extent beside PREALLOC or regular extents, size above the inline length (with NO_HOLES): `fallocate` over a small inline file leaves the
  same (`linux:fs/btrfs/file.c:3150 btrfs_wait_ordered_range` writes the inline extent, then the loop allocates after it). A form for area `file`, not alone WinBtrfs's.
- sub_stripes 0: older mkfs.btrfs; held by BTRFS-VAL-CHUNK-008.
- Chunk addresses in gaps, chunks of other sizes: a reader maps through the chunk items either way.
- Hash collisions, INODE_REF overflow to INODE_EXTREF, `..` with index 0, directory size 2 x name length.
- Subvolume and snapshot root items, UUID items, received fields.
- Regular compressed extents (framing, zero padding to the sector, 128 KiB parts) and the flag they set.
- PREALLOC extents past the end of the file (`fallocate` with KEEP_SIZE).

No reader mistake that can be named:

- No DATA chunk after formatting. Linux keeps one (`linux:fs/btrfs/block-group.c:1663 list_is_singular`; `linux:fs/btrfs/volumes.c:3844
  btrfs_may_alloc_data_chunk`), but with no data extent there is no address to map.
- No UUID tree, no backup roots, cache_generation -1 at format time; root items with a zero UUID and zero times; root directory otime 0.
- Backup roots with the newest in slot 3: they are chosen by generation.
- Rename inside a directory keeps the index number: any unused number is valid.
- Extents trimmed or merged at flush (`winbtrfs:src/flushthread.c:4733 rationalize_extents`): the result is an ordinary extent.
- Bytes after the end of the file in the last sector are not cleared by a truncation: the size cuts them, as for any file.
- A log tree dropped, not replayed: the volume afterwards has no log; what was in it is lost, not malformed.
- Text of `user.DOSATTRIB`, `security.NTACL`, `user.EA`, `user.reparse`: values of ordinary attributes; a btrfs reader returns them as bytes.
- Device nodes and symlinks through its own mknod call (`winbtrfs:src/fsctl.c:3782`): odd inputs of a private interface.

Not possible on reading the code: a compressed symlink target (`write_fcb_compressed` is false for symlinks).

Out of scope: send streams, zoned volumes, experimental features, encryption.
