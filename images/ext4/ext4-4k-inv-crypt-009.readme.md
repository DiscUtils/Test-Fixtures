# ext4-4k-inv-crypt-009

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-CRYPT-009: name_len of the first entry (inode 49, byte 24 of block 0, name_len at byte 30) of /cases/EXT4-CRYPT-009/subject (inode 48) set to 8, below the 16-byte minimum of an encrypted name, rec_len kept; the directory block checksum refreshed by a link and unlink of a name, so only the name length breaks.
