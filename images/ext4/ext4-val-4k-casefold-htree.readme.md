# ext4-val-4k-casefold-htree

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Indexed casefolded directories: names that are not valid UTF-8, the case pair U+A7C7 and U+A7C8 that the volume's Unicode version does not know, and names whose dx hash needs normalization. A reader that hashes another form of a name lists it but cannot open it.
