# ext4-4k-verity-encrypt-unlocked

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

The image of ext4-4k-verity-encrypt observed with the directory's key added, so the driver view shows the names and plaintext of the encrypted verity file that the locked fixture can only show as ciphertext.
