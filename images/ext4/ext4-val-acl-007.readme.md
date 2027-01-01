# ext4-val-acl-007

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Three files carry access ACLs that posix_acl_valid would refuse, to show that the original driver returns an ACL as stored without testing its tag order, e_perm or named id. They share one disk because the kernel was seen to read all three alike.
