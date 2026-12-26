# ext4-4k-htree-unsigned-names

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume whose superblock says the directory hash takes name bytes as unsigned, with an indexed folder of ASCII and UTF-8 names. A reader that hashes them as signed lists the UTF-8 names but does not find them.
