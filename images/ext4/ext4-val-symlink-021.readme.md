# ext4-val-symlink-021

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

This disk holds one fast symlink whose ten target bytes are not valid UTF-8. It replaces the case that stood on the shared default disk, where the target was valid UTF-8 and so could not show the mistake. A reader that turns the target into text must still give back the stored bytes.
