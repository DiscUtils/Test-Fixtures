# ext4-4k-inv-crypt-012

**Facts** (generated from the build log and the tally): a 24 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-CRYPT-012: the context of the casefold directory inode 15 (/cases/EXT4-CASEFOLD-009/subject; inode table block 36, record at byte 3584, entry at record byte 164, value at 216) rewritten as a v1 one: e_value_size 40 to 28 and the version byte 2 to 1; inode checksum recomputed.
