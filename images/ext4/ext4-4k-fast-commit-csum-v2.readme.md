# ext4-4k-fast-commit-csum-v2

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

A crashed volume with fast_commit whose log is empty and whose fast commit area holds one commit, of the new file `first`. The journal superblock was changed on the unmounted image from checksum version 3 to 2, which no kernel writes together with fast commits; the area's own checksum is the same with both.
