# ext4-4k-edit-htree

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Three directories of 320 entries each were created by the driver on a volume without metadata_csum, so each is an indexed directory with a dx_root at block 0 and no checksum tail. Each was then edited on the unmounted image: in HTREE-012 the first dx_entry block number reads 0x10000001 (bit 28 set), in HTREE-017 dx_root_info unused_flags is 0xFE, and in the directory of the HTREE-018 folder the dx_root count was lowered from 2 to 1, so the second leaf block is no longer reachable through the index. The directory in the folder of HTREE-018, with its count lowered to 1, serves no case; EXT4-HTREE-018 is on ext4-1k-htree-one-leaf.
