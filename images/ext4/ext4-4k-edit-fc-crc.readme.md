# ext4-4k-edit-fc-crc

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-FC-056: Fast commit whose TAIL tag carries the expected transaction id but a CRC that does not match the running CRC of the commit's tags (the fast-commit block was . That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Case EXT4-FC-056 on a hand-written area: block 0 (journal block 1025) holds one commit, HEAD, INODE, CREAT and a TAIL whose tid is the journal's sequence (64) and whose fc_crc is the correct crc32c with all 32 bits inverted (checked with an independent crc over the block). Nothing follows it, so a scan has no earlier valid TAIL to fall back on. The journal start is 1 and its first log block is empty.
