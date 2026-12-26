# ext4-4k-inv-crypt-003

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-CRYPT-003: filenames mode byte (context byte 2) set to 1 (a contents mode); the v1 context of inode 207 (first file of /cases/EXT4-CRYPT-012/subject; inode table block 46, record at byte 3584, context at record byte 228, from imap/inode_dump -x of the parent), then the inode checksum recomputed.
