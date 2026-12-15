# ext4-4k-orphan-file-big

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The orphan file (inode 12) is 4 MiB, 1024 blocks, above the 512 blocks the kernel accepts, so the driver refuses to mount the image. The volume was formatted without the feature, mounted once to make the case folder, and the orphan file was then added on the unmounted image with `tune2fs -O orphan_file -E orphan_file_size=4M`. The tally holds the case rule: a regular extent-mapped file of more than 524288 bytes.
