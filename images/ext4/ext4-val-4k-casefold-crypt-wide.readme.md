# ext4-val-4k-casefold-crypt-wide

**Facts** (generated from the build log and the tally): a 24 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, stable_inodes; a journal of 1024 blocks.

Two forms of encrypted folders that a reader can get wrong. e2fsck -D has given '.' and '..' of the casefolded folder 20 bytes each, and an IV_INO_LBLK_32 file sits on an inode whose hash makes the IV wrap inside the file. Read the unlocked twin for names and contents.
