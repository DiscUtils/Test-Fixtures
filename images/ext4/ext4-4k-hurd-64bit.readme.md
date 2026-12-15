# ext4-4k-hurd-64bit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features dir_index, ea_inode, ext_attr, large_file, resize_inode, sparse_super; no journal.

A Hurd volume (creator OS 1, 128-byte inodes) that gained the ea_inode feature through tune2fs, a feature the Hurd compatibility cannot support. The 64bit variant is not here: the kernel refuses to mount a Hurd volume with 64bit, and the build needs a mount on its first boot.
