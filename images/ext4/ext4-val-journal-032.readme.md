# ext4-val-journal-032

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The log, with checksums of version 3, holds two transactions that were never replayed, both with new bytes for the file a. The time in the second commit block is zeroed and its checksum left as it was, so it fails, and the second transaction is not valid. The file has the bytes of the first transaction. Those of the second show a reader that replays it all the same.
