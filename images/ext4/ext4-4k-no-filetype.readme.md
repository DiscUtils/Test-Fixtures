# ext4-4k-no-filetype

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume made with filetype off (otherwise the ext4 defaults), so directory entries of the root, lost+found and the cases folders are plain ext4_dir_entry records with a zero type byte. The tally holds the rule of no filetype feature with directory inodes.
