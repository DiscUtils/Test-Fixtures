# ext4-4k-mmp-removed

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume that was made with multi-mount protection and then had it removed by tune2fs -O ^mmp on the unmounted image. The mmp feature bit is gone and the former MMP block (block 1066) is free in the bitmap, but its bytes are not erased: it still carries the MMP magic and the sequence 0xE24D4D50 (FSCK) that tune2fs left. It is for readers that must not mistake a stale block for a live protection record.
