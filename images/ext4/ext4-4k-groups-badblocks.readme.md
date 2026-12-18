# ext4-4k-groups-badblocks

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

The volume has 256 blocks per group (16 groups) and was formatted by mkfs with a bad-block list file of 13 blocks: 256 and 257 (the backup superblock and the backup descriptor block of group 1) and 3000 to 3010. Inode 1 therefore lists 13 blocks (size 53248, blockcount 104), with the 13th reached through a single indirect block (block 103) at i_block[12]. The list does not include the group 2 start block that would give the group a free count one above its bitmap, because the build kernel logs a bitmap inconsistency for that state at the first mount.
