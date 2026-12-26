# ext4-4k-inv-xattr-022-acl-tag

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A broken image: the named-user entry of an access ACL has the unknown tag 3. It is for an ACL decoder whose default branch takes the entry as a short one.
