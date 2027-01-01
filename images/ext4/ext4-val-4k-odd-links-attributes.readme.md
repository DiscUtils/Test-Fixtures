# ext4-val-4k-odd-links-attributes

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Symlinks that loop or have repeated slashes, device, FIFO and socket inodes with attributes, and a root directory with its own mode, attributes and ACL. A reader that resolves links naively or treats these inodes and the root as special gets them wrong.
