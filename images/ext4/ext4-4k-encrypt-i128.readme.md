# ext4-4k-encrypt-i128

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An encrypted directory (v2 policy) with a file, a directory and a symlink on 128-byte inodes, so each encryption context is stored in an external xattr block; the tally holds the encrypt flag, the context xattr in a block and the 128-byte inode size.
