# ext4-val-super-024

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume whose s_flags holds both hash bits (exactly 0x3) over /cases/EXT4-VAL-SUPER-024/subject, an indexed folder of 300 names that start with the bytes c3 a9. The folder was hashed with the unsigned variant (s_flags 0x2 during the mount), which both references choose when the unsigned bit is set; a reader that prefers the signed bit misses the names.
