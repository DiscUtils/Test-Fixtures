# ext4-4k-resize

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The volume was formatted at 8 MiB and grown offline by resize2fs to 4096 blocks (16 MiB, the image size in the manifest; the size in the facts paragraph is the format size). After the resize the superblock holds no Overhead clusters value, which mke2fs had stored at format time. It is the reader case for s_overhead_clusters of zero on an otherwise default volume.
