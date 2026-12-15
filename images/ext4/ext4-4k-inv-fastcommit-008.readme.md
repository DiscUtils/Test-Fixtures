# ext4-4k-inv-fastcommit-008

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

Break of EXT4-INV-FASTCOMMIT-008: fc_len of the PAD tag ending block 1036 (tag at offset 4026, fc_len at 4028) shortened from 66 to 64 so that 2 bytes remain unused after it; the tail crc of that commit (block 1038 offset 344) recomputed. Block numbers are journal logical blocks of inode 8 read from the parent image (fast commit area blocks 1025-1038, s_maxlen 1040, 16 area blocks).
