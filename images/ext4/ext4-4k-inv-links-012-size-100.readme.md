# ext4-4k-inv-links-012-size-100

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

Break of EXT4-INV-LINKS-012: a fast symlink of a one-byte target gets i_size 100; the target byte read as a number is a block of another file. A program with the mistake: one that decides by i_size below 60 reads the target text as a block pointer and returns 100 bytes of another file as the target.
