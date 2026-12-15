# ext4-4k-inv-fastcommit-006

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

Break of EXT4-INV-FASTCOMMIT-006: the first name byte of the CREAT tag at offset 168 of block 1031 (name at offset 180, 'subject') set to '/' and the tail crc (offset 1891, crc32c over the commit's tags, computed on the host) recomputed. Block numbers are journal logical blocks of inode 8 read from the parent image (fast commit area blocks 1025-1038, s_maxlen 1040, 16 area blocks).
