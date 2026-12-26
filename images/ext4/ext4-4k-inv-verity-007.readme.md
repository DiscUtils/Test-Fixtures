# ext4-4k-inv-verity-007

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

Break of EXT4-INV-VERITY-007: a file of 18432 bytes with a 1024-byte Merkle block (added by extra parent steps; 4096-byte file system blocks) has file block 4 byte 3072 (file byte 19456, a 1024-byte block fully past EOF in the page that spans EOF) set to 1.
