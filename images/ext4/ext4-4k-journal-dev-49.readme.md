# ext4-4k-journal-dev-49

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; an external journal.

The external journal device `-img1` says it has 49 users, but its superblock lists only 48 UUIDs: this volume's UUID and the UUIDs of 47 throwaway volumes. The list fills the 1 KiB superblock, and the 49th attach wrote its UUID past the end of mke2fs's buffer, so that UUID never reached the disk. The writer is e2fsprogs 1.47.4 built without _FORTIFY_SOURCE; the pinned build aborts at that copy. A reader that walks s_users by s_nr_users must stop at the end of the superblock.
