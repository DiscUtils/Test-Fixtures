# ext4-4k-verity-encrypt

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

An encrypted directory (v2 policy) holds a 40960-byte file on which the driver enabled fs-verity, so its Merkle tree and descriptor are written encrypted; the tally holds a regular file with both the verity and encrypt inode flags. Eight empty files sit beside it so the encrypted names are many. Observed without the key; the -unlocked twin shares this image.
