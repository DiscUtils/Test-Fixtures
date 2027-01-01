# ext4-val-4k-edit-inode

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Inode records of a default-feature volume that the kernel driver never writes, made by `debugfs` field edits on the unmounted image: i_extra_isize values (0, 4, 8, 20, 24, 36, 124), flag bits, a non-zero project id without the project feature, unnormalised nanosecond words, link counts of 65100 and of 1 (on a file with 5409 names), an owner of 4294967295, a reserved-byte edit and a bad blocks inode with descending entries. One file was freed by `e2fsck -fy` before the edits (mode 070644), so its inode keeps its size and extent tree with links 0. A file with 5409 names and a link count set to 1 serves no case.
