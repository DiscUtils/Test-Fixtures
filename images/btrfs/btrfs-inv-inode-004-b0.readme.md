# btrfs-inv-inode-004-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The inode of a character device, block device, FIFO or socket has no file extent item. What a careless reader does with it: Sees a size and an extent and returns s as a file of 100 bytes. Right: a FIFO without data.
