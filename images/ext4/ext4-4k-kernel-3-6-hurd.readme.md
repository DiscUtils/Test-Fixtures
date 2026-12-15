# ext4-4k-kernel-3-6-hurd

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, flex_bg, large_file, resize_inode, sparse_super; no journal.

Older driver: a Hurd-creator volume (mke2fs -o hurd, 128-byte inodes, no journal) mounted with i_version by the v3.6 kernel,
which writes the inode version into osd1, the field the Hurd reads as the translator block (EXT4-HURD-002): the directory and
file it made carry translator words 8 and 6. Kernels from v3.15 skip osd1 on Hurd volumes. The view, dump and checker run use the
pinned kernel v7.3 and e2fsprogs 1.47.4.
