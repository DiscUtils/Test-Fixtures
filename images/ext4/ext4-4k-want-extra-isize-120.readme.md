# ext4-4k-want-extra-isize-120

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

`s_want_extra_isize` was set to 120 with debugfs `ssv` before the volume was populated, so the inodes the driver made afterwards have i_extra_isize 120 and 8 bytes left in the 256-byte record for the xattr magic and terminator. The tally holds the case rule (inode size 256 and i_extra_isize 120). The subject file carries no attribute.
