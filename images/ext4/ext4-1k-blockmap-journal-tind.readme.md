# ext4-1k-blockmap-journal-tind

**Facts** (generated from the build log and the tally): a 160 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 67584 blocks.

This fixture holds a block-mapped journal inode 8 long enough to need the triple indirect block i_block[14]: with 1 KiB blocks
the direct, single and double indirect slots map 65804 blocks and the 66 MiB journal has 67584. A reader that walks the journal
through the inode's block map must follow three levels of indirection for its last 1780 blocks. 1 KiB blocks keep the image at
160 MiB; the same form at 4 KiB needs a journal over 4 GiB.
