# ext4-4k-inv-crypt-008

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-CRYPT-008: EXT4_ENCRYPT_FL (0x800) cleared from the flags of inode 41 (first file of /cases/EXT4-CRYPT-005/subject, an encrypted directory), EXTENTS_FL kept; the context xattr stays on the inode.
