# ext4-val-crypt-022-unlocked

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The image of ext4-val-crypt-022 read with its key loaded: the file whose first block is zeros on the disk, in plain text. It exists so that a reader that takes such a block for a hole has an expected result to differ from.
