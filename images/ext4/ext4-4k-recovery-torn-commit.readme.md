# ext4-4k-recovery-torn-commit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The journal (checksum v3) holds one committed, unreplayed transaction (sequence 7: descriptor at journal block 1, one data block, commit block at 3, `s_start` 1) written by debugfs journal commands. Bytes 512 to the end of the commit block were then overwritten with 0xA5, leaving h_chksum[0] as written. A crc32c over the block fails, while the one over the 60-byte header with the rest zero still matches the stored value (checked with a script on the image).
