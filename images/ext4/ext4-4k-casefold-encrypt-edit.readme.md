# ext4-4k-casefold-encrypt-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An encrypted (v2) casefolded directory of three entries on a volume without metadata_csum, so its block has no checksum tail; the stored dirent hash of the first entry (block 1100, offset 56) was overwritten with 0xA5 bytes on the host, which dumps as a5a5 a5a5. s_encoding_flags is left 0 (no no-compat-fallback bit).
