# ext4-val-journal-067

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A dirty journal logs a block of the file v and revokes it in a second transaction, with the revoke bit cleared in the journal superblock, to show that the original recovery reads revoke blocks whatever the feature word says, so the revoked block is not replayed.
