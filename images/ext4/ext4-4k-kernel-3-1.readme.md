# ext4-4k-kernel-3-1

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Older driver: an MMP volume without metadata_csum (v3.1 refuses it) whose every mount and file is the v3.1 kernel's. Its kmmpd
copied the OS name, `Linux`, into mmp_nodename where later kernels write the host name (EXT4-MMP-008), and wrote the clean
sequence at the unmount. A written block at the start of an unwritten extent was split off and merged into the initialized
left neighbour, the v3.0 and v3.1 path (initialized 4-5, unwritten 6-11 in a depth-1 tree, EXT4-EXTENTS-030; ext4-4k-kernel-3-6
holds the right-neighbour form). EXT4-EXTENTS-025 cannot be made here: v3.1 already caps s_maxbytes at (2^32 - 1) blocks.
