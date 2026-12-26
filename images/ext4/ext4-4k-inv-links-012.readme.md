# ext4-4k-inv-links-012

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-LINKS-012: i_size of a fast symlink becomes 6, its text stays 18 bytes long. A reader that takes i_size bytes without comparing shows the target 'target' and takes the link for sound.
