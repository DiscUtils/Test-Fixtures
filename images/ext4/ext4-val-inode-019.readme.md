# ext4-val-inode-019

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, project, resize_inode, sparse_super; a journal of 1024 blocks.

Project ids without any quota inode: the feature gate alone lets the driver store i_projid. A directory carries project id 42 and the project-inherit flag, another directory carries only the flag, and each holds a child created after the flag was set. The superblock has s_prj_quota_inum 0.
