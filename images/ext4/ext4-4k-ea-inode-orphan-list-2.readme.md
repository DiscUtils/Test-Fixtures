# ext4-4k-ea-inode-orphan-list-2

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, needs_recovery, sparse_super; a journal of 1024 blocks.

An extended-attribute inode (inode 15, EA_INODE_FL set, 5000 bytes) left on the orphan list after a real crash of the VM: the owner file was written with a 5000-byte value, then, on the crashed image, the owner was removed with debugfs, the EA inode's link count, ctime and reference word were set to 0 and s_last_orphan was pointed at it. The tally reads links 0 on the ea_inode-flagged inode 15, with the volume still needing recovery. The volume has no orphan_file, so the chain is the classic one.
