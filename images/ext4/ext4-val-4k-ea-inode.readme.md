# ext4-val-4k-ea-inode

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Attribute values too large for the inode body or the xattr block live in EA inodes here: user values of 5000, 8192 and 65536 bytes, a 510-entry access ACL, and a trusted value on a fast symlink. The same 5000-byte value is set on two files in one mount session so that one EA inode has several owners, and two files carry an 8192-byte value behind a filler attribute so that a shared xattr block names an EA inode (the tally shows xattr.shared with an 8192-byte value). It is the volume for readers of the ea_inode feature: value reads through e_value_inum, reference counts, and the EA inode's own flag and type.
