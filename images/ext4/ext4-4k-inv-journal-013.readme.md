# ext4-4k-inv-journal-013

**Facts** (generated from the build log and the tally): a 128 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 4096 blocks.

The journal superblock is version 1, on a volume without 64bit and metadata_csum so that the driver can mount it, and one byte of the compatible feature word, which version 1 does not define, is set. The driver ignores it and reads the file; e2fsck clears the version 2 fields.
