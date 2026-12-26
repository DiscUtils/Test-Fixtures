# ext4-4k-inv-fastcommit-008

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

Break of EXT4-INV-FASTCOMMIT-008: fc_len of the PAD tag ending the first fast commit area block shortened by 2, so that 2 bytes remain unused behind it, and the crc of that commit's tail computed again. The base is small: the first fast commit holds 40 new files and spans blocks, so no tail is counted before the PAD. The crc differs in every build, so the command file is written from the built image.
