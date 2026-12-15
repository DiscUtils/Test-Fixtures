# ext4-4k-inv-crypt-010

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-CRYPT-010: the 2-byte length prefix of the encrypted fast symlink inode 257 (s20 of /cases/EXT4-CRYPT-023/subject, i_size 22, from the parent's listing and stat) set to 0 by writing i_block[0] to 0.
