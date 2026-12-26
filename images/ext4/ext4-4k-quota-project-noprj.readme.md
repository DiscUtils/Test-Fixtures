# ext4-4k-quota-project-noprj

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, project, quota, resize_inode, sparse_super; a journal of 1024 blocks.

The project feature was set at format time and the user and group quota files were added afterwards with tune2fs -Q usrquota,grpquota, so inodes 3 and 4 are quota files while the dump shows no project quota inode line. It tests a reader that must not infer a project quota file from the project feature.
