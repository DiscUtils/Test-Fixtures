# ext4-4k-inline-nojournal-edit

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

Two 20-byte inline files were written by the driver, then edited on the unmounted image to the state a cut inline-to-extent conversion leaves without a journal: the inline flag is cleared, the extent flag set, system.data removed and i_size still 20. `subject` has an empty extent root; `subject-extent` has a one-extent root naming block 900, which the group's free list shows as unallocated.
