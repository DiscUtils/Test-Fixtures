# ext4-4k-csum-off

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super, uninit_bg; a journal of 1024 blocks.

The volume was made with metadata_csum and orphan_file, a file and a file with a 160-byte xattr (an external block) were written by the driver, and tune2fs -O ^metadata_csum ran on the unmounted image. Checked on the image: the inode of `/cases/EXT4-INODE-037/subject` keeps non-zero l_i_checksum_lo and i_checksum_hi, the xattr block of `/cases/EXT4-XATTR-042/subject` keeps a non-zero h_checksum, and the orphan file's block ends with ob_magic and a non-zero ob_checksum. s_checksum_type was set to 1 afterwards by a debugfs field edit (the byte reads 01).
