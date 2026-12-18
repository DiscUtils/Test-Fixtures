# ext4-4k-edit-extents

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Extent trees edited on the unmounted image with debugfs. A file with a depth-4 tree and a file with a depth-5 tree (the tally finds both), and the journal inode with a depth-5 tree, are made by splitting the root repeatedly so that each level holds one entry. Other files carry a root or block-node eh_max below the capacity, adjacent extents left unmerged in one leaf and across two leaves, and non-zero reserved bytes (ei_unused, eh_generation) in the root. These are forms no writer reaches within a small image.
