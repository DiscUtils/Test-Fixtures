# ext4-4k-encrypt-several-keys-unlocked

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The image of `ext4-4k-encrypt-several-keys`, observed with three of its four throwaway keys added after the mount. The view lists plaintext names and contents in v1-a, v1-b and v2-c; v2-d stays locked, since its key is left out.
