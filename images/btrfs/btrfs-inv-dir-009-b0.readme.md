# btrfs-inv-dir-009-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The inode that a directory entry's INODE_ITEM location names exists in the same subvolume. What a careless reader does with it: Takes the first item at or after the one it looks for, and shows a with the mode, time, size and bytes of e; or shows an empty file. Right: an error for a, as inode 260 is not there.
