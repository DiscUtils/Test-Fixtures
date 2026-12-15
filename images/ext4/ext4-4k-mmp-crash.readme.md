# ext4-4k-mmp-crash

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

A volume with multiple mount protection whose power was cut while it was mounted, so the MMP block is left in the running state: the sequence number is 1, the value kmmpd wrote first, not the clean or fsck marker. The check interval is 10, the start value (twice the 5-second update interval), not a value measured over a longer run, and the node name is the build VM's. The journal still needs recovery.
