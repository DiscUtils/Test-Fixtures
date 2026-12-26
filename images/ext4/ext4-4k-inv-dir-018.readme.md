# ext4-4k-inv-dir-018

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-DIR-018: the rec_len of the first live entry (block offset 32, name_len 16) of the encrypted casefolded directory /cases/EXT4-DIR-028/subject becomes 24, with room for the name but not for the 8-byte hash (the parent's own hash edit is dropped).
