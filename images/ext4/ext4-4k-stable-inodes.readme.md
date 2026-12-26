# ext4-4k-stable-inodes

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, stable_inodes; a journal of 1024 blocks.

The stable_inodes compat feature set by mkfs without the encrypt feature or any encrypted inode; the tally holds ext4:sb.feature.stable_inodes. It separates the feature bit from the policies that use it.
