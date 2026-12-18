# ext4-4k-orphan-file-small

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The orphan file (inode 12) is made with the smallest requested size, `-E orphan_file_size=1`. The tally shows it as a single extent of length 1, so the file is one block long. The volume is otherwise clean and holds no orphans.
