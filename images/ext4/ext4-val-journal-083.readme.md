# ext4-val-journal-083

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The log holds a finished transaction with other bytes for a file, and the feature needs_recovery, which asks for a replay, is clear.

A wrong reader: A reader that goes by the start of the log alone replays it and shows the logged bytes; right are the bytes in the file.

Linux empties the log without a replay and shows the file as it is.
