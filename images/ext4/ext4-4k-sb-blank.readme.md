# ext4-4k-sb-blank

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume formatted without a label, whose superblock shows an empty volume name, no last-mounted path and a zero mount time, and whose clean journal (start 0, sequence 6) has every log block after the journal superblock zero. The build tooling mounts the image read-write twice (once to create the case folders, once for the steps), so the last-mounted path and the mount time were cleared afterwards on the host with tune2fs -M "" and debugfs "ssv mtime 0"; the log was zeroed by EXT4_IOC_CHECKPOINT with the zero-out flag before the last unmount. The write time is the time of the host edits, not zero.
