# ext4-4k-extent-max-unwritten

**Facts** (generated from the build log and the tally): a 640 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, sparse_super, sparse_super2; no journal.

Two preallocated files that were never written: one of 32767 blocks, the longest unwritten extent there is (ee_len 0xFFFF), and one of 32768 blocks, which takes a second extent for its last block. Some of the blocks below hold old bytes.
