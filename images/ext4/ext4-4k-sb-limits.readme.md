# ext4-4k-sb-limits

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A topic fixture for the superblock limit fields, with every other setting left at the defaults. mkfs sets half the blocks reserved (-m 50), the test filesystem flag, a RAID stride of 16 and a stripe width of 64; tune2fs then sets a maximum mount count of 2, a one-week check interval and the mount option string data=writeback; debugfs finally sets the mount count to 65535, the 16-bit maximum, which is above the maximum count so a check is due. The tally of the image shows all of these fields.
