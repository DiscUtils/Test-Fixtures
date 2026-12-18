# ext4-4k-inv-quota-013

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-QUOTA-013: dqb_id of the first entry of quota data block 5 (file byte 5136 = file block 1, byte 1040; the entry of id 0) set to 1, so it sits on the path of id 0 but names id 1.
