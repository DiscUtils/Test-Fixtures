# ext4-4k-resize-int-itable

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-RESIZE-012: resize2fs stopped while moving inode tables: the descriptors of already moved groups name the new inode table, the other groups the old one (mixed old/new in. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A volume left by `resize2fs IMG 25000` (grow from 8192 to 25000 one-KiB blocks, which needs a larger descriptor table and so moves the inode tables of the backup groups), aborted by the test_io channel at the first write of block 791, the copy of group 3's new inode table. In the image the descriptors of groups 0 and 1 name their new tables (blocks 23 and 279), while groups 2 and 3 and all later ones still name the old tables (515, 773, 1027, ...); the superblock still says 8192 blocks and the state is "clean with errors". The groups are 256 blocks each, with 1 KiB blocks instead of 4 KiB so that 98 groups fit in 24 MiB.
