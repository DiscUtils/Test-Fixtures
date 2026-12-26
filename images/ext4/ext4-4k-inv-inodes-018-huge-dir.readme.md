# ext4-4k-inv-inodes-018-huge-dir

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_dir, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INODES-018: the size of a one-block directory on a large_dir volume becomes 8 TiB plus one block. A reader that walks every block up to i_size goes over two billion holes and seems to hang.
