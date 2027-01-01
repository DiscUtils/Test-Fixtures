# ext4-val-htree-018

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, resize_inode, sparse_super; a journal of 1024 blocks.

Past form: htree directory of two or more index levels on a metadata_csum volume after ext2fs_link cleared INDEX_FL: dx_root rewritten as a leaf block holding the new entry and a dirent tail, dx_node blocks left ending in their dx_tail

A wrong reader: A reader that lists a part of the names without an error, or reads the bytes of a former index block as entries, misreads the folder.

Linux reads the folder block by block, because the index flag is clear. A former index block has no names; Linux logs that it has no checksum and goes on: all 259 names are listed and open.
