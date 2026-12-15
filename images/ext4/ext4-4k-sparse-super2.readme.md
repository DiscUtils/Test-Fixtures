# ext4-4k-sparse-super2

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, sparse_super2; a journal of 1024 blocks.

A sparse_super2 volume of 8 groups of 2048 blocks with two backup groups (num_backup_sb=2): s_backup_bgs is 1 and 7, so groups 3 and 5 carry no backup, unlike sparse_super (1, 3, 5, 7). The backup superblocks, group descriptors and the 127 reserved GDT blocks of the resize inode sit at blocks 2048 and 14336 only. The group size is 2048 blocks because with 256-block groups the build's 16-group image came out with meta_bg and without resize_inode. Only the two-backup form is here; the 0 and 1 backup forms and the two-group clamp of EXT4-BG-004 need other images.
