# ext4-4k-quota-big

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

The user quota inode 3 was edited on the unmounted image to a size of 2^31 bytes (the tally holds inode.size=2147483648) and the dqi_blocks word at file byte 20 now reads 0x00200000, 2097152 (checked by reading the file with a scratch debugfs). The file stays sparse: only its original two filesystem blocks are mapped, so the image stays 8 MiB. It tests a reader on the largest quota file e2fsprogs accepts.
