# ext4-4k-encrypt-ioctl

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

The volume was formatted with 256-block groups and without the encrypt feature; the feature was then set in the primary superblock only, by a `debugfs` feature edit on the unmounted image (the kernel's tune ioctl and the set-policy route were not usable: see below). Checked with `dumpe2fs`: the primary lists encrypt, the backup at block 256 does not, and s_encrypt_algos is untouched. It holds the encrypt feature without any encrypted inode and a primary that is ahead of its backups in the feature word. The image was not written by the kernel's ioctl, which would also have updated the backups.
