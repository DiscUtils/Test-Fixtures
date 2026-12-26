# ext4-4k-bigalloc-c256m

**Facts** (generated from the build log and the tally): a 4 GiB image; ext4 with 4 KiB blocks, 262144 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

This fixture holds the largest bigalloc cluster the Linux driver mounts: 256 MiB, so one cluster is 65536 blocks of 4 KiB. At
this cluster size mke2fs keeps s_clusters_per_group at (block size - 1) * 8 = 32760 instead of 32768, so blocks per group stay
below 2^32. The image is a 4 GiB sparse file of 16 clusters, 9 of them still free after the build. It has no journal because
mke2fs 1.47.4 cannot create one at this cluster size ("Invalid argument passed to ext2 library while trying to create
journal").
