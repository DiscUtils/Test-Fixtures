# ext4-4k-inv-xattr-025

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-025: the EA inode that holds the 5000-byte value of user.big of /cases/EXT4-INV-XATTR-025/owner given an in-inode xattr area: the magic 0xEA020000 written at byte 160 of the inode (behind i_extra_isize 32), the inode checksum computed again; i_file_acl stays 0. user.small of the same file is in the owner's inode.
