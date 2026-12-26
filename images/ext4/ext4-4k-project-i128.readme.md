# ext4-4k-project-i128

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, project, resize_inode, sparse_super; a journal of 1024 blocks.

The project feature is set on a volume whose inodes are 128 bytes, so none can hold i_projid (offset 156). mke2fs and tune2fs refuse this combination, so the flag was set with a debugfs `feature project` on the unmounted image after a normal 128-byte-inode format. The tally holds the case rule (project feature and inode size 128).
