# ext4-64k-htree

**Facts** (generated from the build log and the tally): a 1 GiB image; ext4 with 64 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

This fixture holds a hashed directory on 64 KiB blocks that the Linux driver grew past the 8188 leaves its dx root can index,
so the tree has one interior node level, whose fake entry spans the whole 64 KiB block (rec_len stored as EXT4_MAX_REC_LEN).
The driver made 1.8 million hard links with 255-byte names in it, then all but every 600th were unlinked: ext4 never frees
directory blocks, so the directory keeps its 10235 blocks while it lists 2522 entries.
