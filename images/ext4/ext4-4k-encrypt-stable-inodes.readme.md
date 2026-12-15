# ext4-4k-encrypt-stable-inodes

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, stable_inodes; a journal of 1024 blocks.

Two encrypted directories on a volume with encrypt and stable_inodes, each holding a file: subject has a v2 policy with the IV_INO_LBLK_64 flag and subject32 one with IV_INO_LBLK_32 (context bytes 02 01 04 08 and 02 01 04 10 checked with debugfs ea_get). The volume features stable_inodes and encrypt are both on.
