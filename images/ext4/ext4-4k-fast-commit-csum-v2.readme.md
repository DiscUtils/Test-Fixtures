# ext4-4k-fast-commit-csum-v2

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

Case EXT4-FC-062: after one mount and unmount (which leave the journal on checksum v3, sequence 7, start 0) the journal was reopened on the host with debugfs `journal_open -c -v 2`, so the journal superblock now has the v2 incompat flag, no v3 flag, checksum type crc32c and a checksum debugfs recomputed. The fast commit area (16 blocks) was left empty: no kernel or e2fsprogs writer ever produced v2 together with fast commits, and the log holds no transaction.
