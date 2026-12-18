# ext4-4k-meta-bg-no64

**Facts** (generated from the build log and the tally): a 36 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

A meta_bg volume with 32-byte descriptors and 36 groups of 256 blocks (9216 blocks), without resize_inode. Since a 4 KiB block holds 128 such descriptors, the single metablock group is far from full: its descriptor copies sit in groups 0 and 1 only, and the group at the 127th position does not exist. The dump shows group 0 with its descriptor in block 1 and group 1 with its backup descriptor in block 257.
