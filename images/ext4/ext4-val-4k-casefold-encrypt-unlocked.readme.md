# ext4-val-4k-casefold-encrypt-unlocked

**Facts** (generated from the build log and the tally): a 24 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The image of `ext4-val-4k-casefold-encrypt`, observed with the throwaway key added after the mount, so the view lists the plaintext names and contents of its five encrypted casefolded directories (including the 255-byte name and the 6500-entry two-level htree) beside the owner's view of the same directories without the key. It exists so a reader can compare the ciphertext names and stored hashes on disk with the names the key reveals.
