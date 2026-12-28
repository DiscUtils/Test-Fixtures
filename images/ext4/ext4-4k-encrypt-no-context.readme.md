# ext4-4k-encrypt-no-context

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

One encrypted directory holds two regular files written by the driver. The context xattr of one of them, inode 16, was then removed with debugfs on the unmounted image, so it keeps the encrypt flag without a context (the removed case "File marked encrypted whose encryption settings are missing" (see EXT4-INV-CRYPT-014)). The other file keeps its context and is the control. The observation is made without the key.
