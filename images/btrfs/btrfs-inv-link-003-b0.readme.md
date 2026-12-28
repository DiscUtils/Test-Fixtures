# btrfs-inv-link-003-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: In a subvolume tree the link count of an inode equals the number of its names, the records of its INODE_REF and INODE_EXTREF items; the old inode number cache inode (objectid -12, BTRFS-INODE-015: link count 1, no name), which Linux reads and btrfs check reports and relinks, does not count as valid. What a careless reader does with it: Stops looking for names after the first, or takes bb and ccc for other files. Right: three names of one inode, whose count says 1.
