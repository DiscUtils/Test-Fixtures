# ext4-1k-e2fsprogs-1-41

**Facts** (generated from the build log and the tally): a 128 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features dir_index, ext_attr, extent, filetype, has_journal, resize_inode, sparse_super, uninit_bg; a journal of 4096 blocks.

Older writer: a bare `mke2fs` of e2fsprogs 1.41.0 (its ext2 profile, no flex_bg) with has_journal, extent and uninit_bg. That
release leaves BLOCK_UNINIT on every group but the last and the groups holding a descriptor backup (EXT4-BG-019), writes the
journal inode block-mapped although the volume has extents (EXT4-JOURNAL-053), and gives the 256-byte inodes it makes
i_extra_isize 28 with i_crtime 0 (EXT4-TIME-019). The image is 128 MiB (16 groups) so that groups the driver's Orlov spreading of
/cases never touches keep their BLOCK_UNINIT; at 64 MiB the v7.3 mount used all three such groups. The UUID and hash seed are not
pinned: mke2fs 1.41.0 has no -U and no hash_seed option.
