# ext4-grd-inode-029

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The inode of file a says that its extra fields are 288 bytes long, past the end of its record of 256 bytes; the attribute area would then lie in the inode of file b, which has a user attribute and an access list.

A wrong reader: A reader that trusts i_extra_isize shows the attribute and the access list of b at a, or reads outside its buffer.

What fails: the file a: Linux gives EUCLEAN at its name. What still reads: every other object, b with its attribute and its access list among them.
