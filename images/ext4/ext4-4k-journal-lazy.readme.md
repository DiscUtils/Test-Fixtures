# ext4-4k-journal-lazy

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Made with `mkfs.ext4 -E lazy_journal_init=1`, then one file and a full commit, then a clean unmount (empty log, `s_start` 0). The build host has no way to pre-fill the device before mkfs, so a host debugfs step wrote the byte 0xa5 over journal blocks 200 to 231 (past the log); those blocks stand for earlier device content and a reader must not treat them as log. Checked with debugfs `bd -f <8>`: block 200 is all 0xa5, block 300 is zero.
