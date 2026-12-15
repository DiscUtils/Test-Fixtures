# ext4-4k-journal-data-recovery

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

Mounted with data=journal and shut down with the log flushed, so the log is left unreplayed (needs_recovery set, journal start 9, two commit blocks). The subject file was made on the host with its first four bytes set to the jbd2 magic c0 3b 39 98, then overwritten at offset 8 under data=journal; logdump shows its journaled data block with tag flags 0xb, which includes the escape bit (0x1). The journal checksum is v3 (the volume has metadata_csum).
