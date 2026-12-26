# ext4-4k-journal-dev-fresh

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The point of this fixture is its second file, `-img1`: an 8 MiB external journal device straight from `mke2fs -O journal_dev`, never attached to a volume, so its journal superblock counts 0 users and `s_users` is empty. The image beside it is an ordinary volume with an internal journal, there only because a fixture opens with one.
