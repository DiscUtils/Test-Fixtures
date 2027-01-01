# btrfs-val-inode-015

**Facts** (generated from the build log and the tally): a 128 MiB image.

The inode number cache of kernels before 5.11: an inode without a name; its link count is wrong for the checker, so it has a volume of its own. What a careless reader does with it: Refuses the number, or shows the nameless inode as a file. Right: `here` alone.
