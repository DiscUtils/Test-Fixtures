# ext4-64k-encrypt

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 64 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

A volume whose block size (64 KiB) is larger than the 4 KiB page size of the build kernel, with the encrypt feature switched on by tune2fs after the format. The Linux driver refuses to mount this combination, so the observed view is the volume line alone with state "refused". It exists as the refused case of the encrypt-with-large-blocks rule.
