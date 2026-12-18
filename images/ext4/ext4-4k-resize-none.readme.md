# ext4-4k-resize-none

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 2 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The volume keeps the resize_inode feature and resize inode 7, but its reserved descriptor blocks are used up: `s_reserved_gdt_blocks` is 0 (dumpe2fs then prints no "Reserved GDT blocks" line). mke2fs reserved one block (`-E resize=25600`, 2 KiB blocks, 256-block groups) and an offline resize2fs to 16640 blocks spent it on a new descriptor block. A reader must not take the resize inode as proof that blocks are reserved.
