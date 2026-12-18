# ext4-4k-no-large-file

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

A volume without the large_file feature that holds two sparse regular files: one of exactly 2147483647 bytes and one of 2147483648 bytes (bit 31 of i_size set). The resize inode is dropped at format time because at 4 KiB blocks mke2fs would otherwise set large_file itself. A final tune2fs step clears large_file after the driver wrote the files, so the image keeps the 2 GiB file with the flag absent. The tally holds both aimed cases (EXT4-FILESIZE-005 and EXT4-FILESIZE-010).
