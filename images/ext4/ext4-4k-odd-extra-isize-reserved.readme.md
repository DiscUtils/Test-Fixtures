# ext4-4k-odd-extra-isize-reserved

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Two valid unusual values. Inodes made under debug_want_extra_isize=128 end their extra area at the end of the record, and the reserved-block owner (uid 70000, gid 80000) needs the high halves of the superblock fields.
