# ext4-1k-e2fsprogs-1-42-meta-bg

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, meta_bg, resize_inode, sparse_super, uninit_bg; a journal of 4096 blocks.

mke2fs 1.42.4 accepts meta_bg together with resize_inode when -E resize names a size above the volume (here 1200000 blocks), a pair later releases refuse and e2fsck 1.47.4 reports as incompatible. The reserved GDT area is kept small (resize 1200000 gives 4 blocks) so that the resize inode's blocks do not overlap the root directory block, which a larger reservation does on this release. The resize inode itself is not a valid one in this layout (e2fsck 1.47.4 reports illegal blocks in inode 7).
