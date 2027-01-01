# ext4-val-htree-001

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, resize_inode, sparse_super; a journal of 1024 blocks.

metadata_csum enabled over a full htree index node (dx_countlimit count == limit, no room for a dx_tail): the node is left unchanged without a dx_tail, the directory is not rewritten, and VALID_FS is cleared so e2fsck -D is asked for

A wrong reader: A reader that meets the full index blocks without a checksum tail lists only part of the names of /cases/EXT4-CONVERT-013/node and /cases/EXT4-CONVERT-013/subject without an error, or refuses the whole volume.

Linux 3.16 leaves the index aside, reads the blocks one by one and gives all 251 and 255 names. Linux 4.19 and later give an error for the folder, because the full index block has no room for a checksum.
