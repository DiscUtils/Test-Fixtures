# ext4-4k-kernel-2-6-28-journal

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, resize_inode, sparse_super; a journal of 1024 blocks.

EXT4-JOURNAL-052: an internal journal in inode 14, not 8. The volume was formatted without a journal, and v7.3 wrote the 1024-block file /cases/EXT4-JOURNAL-052/subject. The v2.6.28 driver mounts a volume without a journal only when given journal=<inode>, and it then turns that file into the journal (ext4_create_journal). That mount runs in one v2.6.28 boot through the initramfs route (corpus-ext4 vm/oldvm.sh, which resolves the inode number on the host before the boot).
