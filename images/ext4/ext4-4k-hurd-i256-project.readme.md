# ext4-4k-hurd-i256-project

**Facts** (generated from the build log and the tally): a 256 KiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, ext_attr, large_file, project, resize_inode, sparse_super; no journal.

A Hurd-created volume with 256-byte inodes and the project feature. Each inode has i_extra_isize 0, yet the project id bytes at offset 156 hold real values: 7 on a file set by ioctl, and 9 on a directory with project inheritance and on the file created inside it. A reader that looks at the project id only when i_extra_isize covers it will see 0 for these inodes. The driver set the bytes regardless.
