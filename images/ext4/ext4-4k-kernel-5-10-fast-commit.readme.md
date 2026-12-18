# ext4-4k-kernel-5-10-fast-commit

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

Older driver: a fast_commit volume mounted by the v5.10 kernel (commit=600), one full commit (`sync`), then two fsyncs that wrote
fast commits, and the VM powered off with the volume mounted. In the fast-commit area the first commit is HEAD, an INODE tag of
164 bytes for the inline-data file (inode number plus 128 + i_extra_isize bytes, the pre-v5.16 form, EXT4-FC-026) and a TAIL whose
length ends at byte 4095, leaving the block's last byte outside the tag (EXT4-FC-013); the second commit's 30 CREAT and INODE
pairs need a PAD that also ends at byte 4095 (EXT4-FC-017). The journal needs recovery; the view is v7.3's read-only, no-load
reading of the unrecovered volume. EXT4-FC-065 (a CREAT in an encrypted directory) was not made: the v5.10 fsync of a file created
in a v2-encrypted directory wrote no fast commit in this build.
