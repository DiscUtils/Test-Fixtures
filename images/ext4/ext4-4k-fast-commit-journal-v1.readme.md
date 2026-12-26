# ext4-4k-fast-commit-journal-v1

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, resize_inode, sparse_super; a journal of 1040 blocks.

Made without a journal (so the VM could mount it for `/cases`), then `tune2fs -O has_journal -J v1_superblock` added the journal on the unmounted image; nothing mounts it afterwards, because the driver refuses a version 1 journal on a fast_commit volume. Checked with debugfs `bd -f <8> 0`: the journal superblock has blocktype 3 and `s_num_fc_blks` 16, and the journal feature words are empty (`logdump -S` therefore shows fast commit length 0). The image was made by the tune2fs route; the mke2fs route was not built.
