# ext4-4k-e2fsprogs-1-42

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, quota, resize_inode, sparse_super, uninit_bg; a journal of 1024 blocks.

Older writer: formatted by mke2fs of e2fsprogs 1.42.4 (built with --enable-quota) and finished by its tune2fs. It holds the
pre-i_projid extra_isize 28 in the superblock (EXT4-SB-036) and in the inodes mke2fs made (lost+found, EXT4-INODE-003), quota
usage counted over every inode with links (the resize and journal inodes are charged to id 0: 10 inodes where the current rule
gives 8, EXT4-QUOTA-030), the bitmaps of a last flex group of two groups placed 16 apart (EXT4-BG-010) and s_lastcheck written by
`tune2fs -T 21100101000000` as the 32-bit word 0x0754FD00 with s_lastcheck_hi 0 (EXT4-SB-049). The view, dump and checker run use
the pinned e2fsprogs 1.47.4 and kernel v7.3, which created /cases.
