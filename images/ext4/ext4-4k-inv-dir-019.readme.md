# ext4-4k-inv-dir-019

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-DIR-019: on a volume that forbids the search without the hash (s_encoding_flags 2), the stored 4-byte dirent hash (block offset 56) after the first entry's name in the encrypted casefolded directory /cases/EXT4-DIR-028/subject becomes 0x01010101.
