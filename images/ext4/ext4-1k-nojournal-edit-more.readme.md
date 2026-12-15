# ext4-1k-nojournal-edit-more

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, resize_inode, sparse_super; no journal.

1 KiB blocks without a journal or metadata_csum, edited as an interrupted write leaves it: group 0 free-block count set without its bitmap, an htree root whose count no longer names the second leaf, an extent leaf split whose new leaf no index names.
