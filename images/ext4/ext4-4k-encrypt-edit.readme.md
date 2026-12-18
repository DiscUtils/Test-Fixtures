# ext4-4k-encrypt-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Encrypted directories (version 2 policies) whose metadata was edited on the unmounted image with debugfs. Superblock encrypt_algos slots 2 and 3 hold 2 and 3; a character device, a block device and a FIFO in an encrypted directory carry the encrypt flag and a copy of the donor file's context; a FIFO carries the encrypt flag and no context; the first data block of an encrypted file is zeroed on disk; and one encrypted directory entry has its name length cut to 149 bytes (its block checksum rewritten). The tally shows the context xattr on the three special files and none on the fifo with the bare flag.
