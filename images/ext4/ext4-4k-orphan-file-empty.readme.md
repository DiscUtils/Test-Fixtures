# ext4-4k-orphan-file-empty

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The orphan_file feature is set but the orphan file inode (12) has size 0 and no blocks, so the volume has no slots and orphans would have to use the s_last_orphan chain. A default format was edited on the unmounted image with debugfs `punch <12> 0` and `set_inode_field <12> size 0`. The tally holds the case rule (type file, size 0, blockcount 0).
