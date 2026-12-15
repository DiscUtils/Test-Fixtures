# ext4-4k-inv-alloc-020

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-ALLOC-020: group 0's bg_itable_unused set from 2031 to 2039 (the group's free inode count, parent dump) so the unused tail starts at inode 2058 while inode 2064, in use, lies in it; descriptor checksum recomputed.
