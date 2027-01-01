# ext4-val-4k-odd-super-values

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, project, resize_inode, sparse_super; a journal of 1024 blocks.

Unusual but valid values in one volume: a creation time in 2186 and a last check in 2050, a creator OS far above the known ones, the uid16 default mount option over owners above 65535, and a project volume's inode whose i_extra_isize 28 puts the attribute magic where i_projid would be. The inode times of / and lost+found read as 1913, as mke2fs stored them under that clock.
