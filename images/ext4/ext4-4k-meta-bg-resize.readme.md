# ext4-4k-meta-bg-resize

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Made without resize_inode with one full descriptor block (16 groups of 256 one-KiB blocks), then grown online by the driver from 4 to 8 MiB. Having no reserved descriptor blocks, the kernel switched the volume to meta_bg with `s_first_meta_bg` 1: descriptor block 0 stays in the classic place after each superblock, descriptor block 1 follows the meta_bg layout. A reader has to handle both layouts on one volume.
