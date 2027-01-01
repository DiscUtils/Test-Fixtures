# ext4-val-extent-008

**Facts** (generated from the build log and the tally): a 256 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, sparse_super, sparse_super2; no journal.

1 KiB blocks without a journal, reserved GDT blocks or backups past group 1 (sparse_super2), so groups 2 to 15 are one free run: a file of 32768 contiguous blocks (one extent of the maximum initialized length) and a file of 33204 contiguous blocks (more than one extent can hold).
