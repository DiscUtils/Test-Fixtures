# ext4-val-fastcommit-021

**Facts** (generated from the build log and the tally): a 1 GiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 8320 blocks.

A volume cut by a power-off with unreplayed fast commits. A 128 MiB fallocate is logged as two ADD_RANGE tags ("Long block range split over several fast commit records"), and a file whose name is the bytes e9 ff fe is logged by a CREAT tag (EXT4-VAL-FASTCOMMIT-021). A full sync follows the creation of the first file, so that e2fsck can replay the log.
