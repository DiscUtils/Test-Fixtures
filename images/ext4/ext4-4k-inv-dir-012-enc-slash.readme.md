# ext4-4k-inv-dir-012-enc-slash

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A broken image: the only name of an encrypted folder decrypts to 'a/b'. It is for a reader that checks names only before it decrypts them; the unlocked twin shows what the driver does with the key.
