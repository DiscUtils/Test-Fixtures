# ext4-64k-inline-big-inode

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 64 KiB blocks, 16384-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

Three regular files of 4097, 5000 and 8000 bytes were written by the driver and stayed inline, their system.data values holding 4037, 4940 and 7940 bytes, so each inline read length is above 4096. This needs an inode body larger than 4 KiB; the volume was formatted without a journal.
