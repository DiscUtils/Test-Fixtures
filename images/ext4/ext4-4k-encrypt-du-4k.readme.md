# ext4-4k-encrypt-du-4k

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An encrypted directory whose v2 policy states data units of 4096 bytes (log2 12), the block size, where writers leave 0 for the same thing. The file has 5000 bytes, so two blocks. It is listed without the key here; `ext4-4k-encrypt-du-4k-unlocked` shows the name and the bytes that a reader with the key must return.
