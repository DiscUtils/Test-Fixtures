# ext4-val-4k-convert-features-off

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_nlink, ext_attr, extent, extra_isize, flex_bg, has_journal, huge_file, large_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume whose dir_index and filetype features were cleared after use, without metadata_csum. An indexed directory keeps its flag and two regular files sit under type bytes of a symlink and a FIFO. A reader that refuses the flag or trusts the bytes gets them wrong.
