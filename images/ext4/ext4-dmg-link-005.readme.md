# ext4-dmg-link-005

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, resize_inode, sparse_super; no journal.

A folder has two names in one folder: the entry dup names the same inode as d1, as a rename leaves it that was cut short on a volume without a journal.

A wrong reader: A reader that remembers the folders it has seen leaves out dup and what is in it, or fails the second name.

Linux lists both names with one inode number and reads the file under each.
