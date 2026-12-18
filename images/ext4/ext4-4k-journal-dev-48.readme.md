# ext4-4k-journal-dev-48

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; an external journal.

The external journal device `-img1` is full: its journal superblock counts 48 users (JBD2_USERS_MAX), the first this volume's UUID and the other 47 the UUIDs of throwaway volumes mke2fs attached one by one after the driver had written this one. Every slot of `s_users` is filled. Linux refuses to mount the volume with this journal (it supports one user); a reader has to handle the full user table itself.
