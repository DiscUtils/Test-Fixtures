# ext4-4k-inline-encrypt

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A 40-byte inline-data file whose inode was edited on the host to carry both the encrypt and the inline_data flags (0x10000800) and a hand-written 28-byte v1 context xattr (01 01 04 00, then filler bytes) next to the empty system.data, with the inode checksum recomputed. The dump shows inode 15 with both flags and both xattrs.
