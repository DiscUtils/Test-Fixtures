# ext4-4k-state-errors

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A clean volume whose superblock was then edited on the host (debugfs, nothing mounts it afterwards) to read "clean with errors": error count 2, different first and last records (inodes 11 and 12, lines 1500 and 1600), time high words 1 so both error times fall in 2159, and error code 5 (EFSCORRUPTED) in both records. The two function names are exactly 32 bytes with no terminator; debugfs cannot write such a name or an error code, so those bytes were written with zap_block, and a last ssv recomputed the superblock checksum. No kernel error produced the record: it is a field edit.
