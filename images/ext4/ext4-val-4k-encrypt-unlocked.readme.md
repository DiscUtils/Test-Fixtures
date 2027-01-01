# ext4-val-4k-encrypt-unlocked

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The same image as `ext4-val-4k-encrypt`, read with its two throwaway keys (v1 descriptor and v2 identifier, derived from the owner's slug) added right after the mount. Names, file contents and symlink targets of the encrypted directories then show as plaintext, where the owner's view shows only ciphertext names and no-key placeholders. The directories whose policy names modes the build kernel lacks are empty, so the key changes nothing there.
