# ext4-4k-inv-alloc-011

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-ALLOC-011: a one-block file (fallocate of /cases/EXT4-ALLOC-012/subject/f001, an empty file of the parent) whose first extent start is moved to block 34, the first block of group 0's inode table (parent dump).
