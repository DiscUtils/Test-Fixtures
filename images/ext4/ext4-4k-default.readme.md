# ext4-4k-default

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The base fixture: what a volume made with mkfs.ext4's defaults can hold, written by the v7.3 driver, with every case the
defaults can carry in one folder per case under `/cases`. It is the first image a reader should open: ordinary files of
every size class and extent shape, directories from linear to htree, names, links, times, owners, special files, xattrs and
ACLs. A few forms the driver never writes on such a volume (linear multi-block directories, an empty xattr block kept,
names of raw bytes) are made afterwards with debugfs on the unmounted image, then a last driver boot deletes the files
whose freed inodes the cases need. The folder of EXT4-CSUM-017 (20 files with 255-byte names) is still here and serves no case; the case is on ext4-1k-dir-no-tail.
