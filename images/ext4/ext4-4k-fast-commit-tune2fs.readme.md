# ext4-4k-fast-commit-tune2fs

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1280 blocks.

The volume was made with a 5 MiB journal and without fast_commit, mounted once by the driver, and `tune2fs -O fast_commit` was then run on the unmounted image; nothing mounted it afterwards. The tally shows `ext4:jsb.raw_num_fc_blks` 0 (the journal superblock's own bytes), journal start 0 and no fast-commit incompat flag in the journal superblock. `dumpe2fs` nevertheless prints "Fast commit length: 256" (`ext4:jsb.fast_commit_length`), because libe2p substitutes the default when the field is 0 and the superblock has fast_commit.
