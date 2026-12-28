# btrfs-inv-symlink-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: A symlink has an inline extent item at key offset 0 whose data is at least as long as the inode size. What a careless reader does with it: Returns 100 bytes as the target, the most of them from outside the item. Right: `target`.
