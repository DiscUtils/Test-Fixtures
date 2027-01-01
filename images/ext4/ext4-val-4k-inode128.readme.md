# ext4-val-4k-inode128

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Inodes of the old 128-byte layout, with no extra fields: times are signed 32-bit seconds, there is no creation time and no in-inode attribute space. The files carry times at both 32-bit edges and a stored change counter in the 32-bit word only. Attributes live only in an external block, whose header hash is left unset by the writer. It checks that a reader handles inode checksums that only have their low 16 bits.
