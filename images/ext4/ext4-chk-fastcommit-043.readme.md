# ext4-chk-fastcommit-043

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

The first tag of the fast commit area has bit 0 of fc_features set, a feature that no version of the format defines; the checksum of the commit is right.

A wrong reader: A reader that does not look at fc_features applies a commit that it does not understand and shows its changes.

What fails: the volume: Linux refuses the mount. What still reads: nothing: the mount is refused, so no path of the volume can be read.
