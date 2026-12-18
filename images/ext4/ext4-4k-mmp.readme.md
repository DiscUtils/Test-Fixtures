# ext4-4k-mmp

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The base volume with multiple mount protection on, after one read-write mount and unmount and then a host e2fsck. The MMP block, last rewritten by e2fsck, holds a clean sequence, update and check intervals of 5 seconds, a checksum, the build host's name and the image path cut at 32 bytes as the device name. Its 1024-byte structure sits at the start of a 4096-byte block.
