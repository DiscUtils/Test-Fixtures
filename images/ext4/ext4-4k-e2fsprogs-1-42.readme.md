# ext4-4k-e2fsprogs-1-42

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, quota, resize_inode, sparse_super, uninit_bg; a journal of 1024 blocks.

Older writer: formatted by mke2fs of e2fsprogs 1.42.4 (built with --enable-quota) and finished by its tune2fs. It holds the
pre-i_projid extra_isize 28 in the superblock (the removed case "Older, smaller superblock hint for the extra field size of new inodes" (see EXT4-INODE-003)) and in the inodes mke2fs made (lost+found, EXT4-INODE-003), quota
usage counted over every inode with links (the resize and journal inodes are charged to id 0: 10 inodes where the current rule
gives 8, the removed case "Early tools counted reserved system files in the usage totals"), the bitmaps of a last flex group of two groups placed 16 apart (the removed case "Old tool leaves small gaps between the packed tables of the last groups" (see EXT4-ALLOC-031)) and s_lastcheck written by
`tune2fs -T 21100101000000` as the 32-bit word 0x0754FD00 with s_lastcheck_hi 0 (the removed case "Volume time after 2106 stored by an old tool without its high byte"). The view, dump and checker run use
the pinned e2fsprogs 1.47.4 and kernel v7.3, which created /cases.
