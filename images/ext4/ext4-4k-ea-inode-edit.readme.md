# ext4-4k-ea-inode-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

ea_inode volume edited on the host with debugfs. Inode 18 is the EA inode of the file under EXT4-XATTR-023 (inode 17) with i_mtime 17 and the owner's i_generation 7; inode 19 (EXT4-XATTR-053) has a non-zero e_value_offs in its in-inode EA-inode entry, which debugfs refuses to list while e2fsck accepts the volume. A third file (EXT4-XATTR-041 folder, untagged) holds a 65537-byte user.big value in an EA inode that debugfs cannot read back.
