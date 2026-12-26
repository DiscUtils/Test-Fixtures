# ext4-1k-meta-bg-no-sparse

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file; a journal of 1024 blocks.

meta_bg without sparse_super: the second descriptor block lies behind the backup superblock of group 16. Files of groups 16 and above are lost to a reader that misses the step.
