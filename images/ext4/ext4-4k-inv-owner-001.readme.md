# ext4-4k-inv-owner-001

**Facts** (generated from the build log and the tally): a 256 KiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, ext_attr, large_file, resize_inode, sparse_super; no journal.

Break of EXT4-INV-OWNER-001: h_i_frag (inode byte 116) of the root inode 2 set to 1 on a Hurd-creator volume without huge_file.
