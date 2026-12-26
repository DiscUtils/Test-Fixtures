# ext4-1k-e2fsprogs-1-45

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, resize_inode, sparse_super; a journal of 1024 blocks.

A two-level htree directory of 300 names on a metadata_csum volume into which debugfs 1.45.6 linked one more name: ext2fs_link of that release cleared INDEX_FL and left the former index blocks in the directory. The 42 names behind the first of these blocks were removed before, so no lookup has to pass it for a name.
