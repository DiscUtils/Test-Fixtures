# ext4-4k-convert-csum

**Facts** (generated from the build log and the tally): a 24 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, resize_inode, sparse_super; a journal of 1024 blocks.

Two directories of 255-byte names were filled by the driver on a volume without metadata_csum, then tune2fs -O metadata_csum ran on the unmounted, checked volume. In `subject` the single htree root is full (debugfs htree_dump: count 508, limit 508); in `node` a second-level dx_node is full (count 511, limit 511); neither has room for a checksum tail, and the superblock state is left not clean. The reader mount refuses both directories (readdir EBADMSG from dx_probe), which the view records. The volume has no orphan file: a stale orphan-block checksum makes the kernel refuse the mount, so that case is not made here.
