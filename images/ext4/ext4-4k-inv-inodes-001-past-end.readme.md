# ext4-4k-inv-inodes-001-past-end

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INODES-001: file a has i_extra_isize 288, past the end of its 256-byte record, so that its attribute area would be that of file b in the next slot, which has a user attribute and an ACL.
