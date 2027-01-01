# ext4-val-4k-hurd

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, resize_inode, sparse_super; no journal.

A volume made by mke2fs -o hurd (creator OS Hurd), written through the ext4 driver and then edited on the host. One file is owned by uid and gid 70000 (the tally shows both above 65535) and one carries a gnu.translator attribute. debugfs set a translator word, a 6-byte file_acl (high half 1) and an author word on three other files, and tune2fs then set huge_file and, last, filetype, so the volume is marked as needing a check.
