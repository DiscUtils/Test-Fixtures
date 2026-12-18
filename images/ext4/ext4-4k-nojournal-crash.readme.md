# ext4-4k-nojournal-crash

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

A journal-less volume whose power was cut while it was mounted: the superblock state is "not clean" without the error flag, because the driver clears the valid bit at mount when there is no journal. Two regular files of 6000 bytes were open and unlinked at the crash; the tally finds both inodes (14 and 15) with i_links_count 0, a regular-file mode and no i_dtime line in debugfs, on no orphan list and with the directory entries gone. The image is the disk as left: nothing was replayed or checked.
