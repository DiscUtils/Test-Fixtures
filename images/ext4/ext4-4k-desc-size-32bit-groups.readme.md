# ext4-4k-desc-size-32bit-groups

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

A volume without 64bit, with files in several groups, whose s_desc_size says 64. The descriptors are 32 bytes apart all the same.
