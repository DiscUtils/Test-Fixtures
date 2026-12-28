# btrfs-inv-link-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: Following parents from any inode reaches the subvolume's top directory (256) without repeating: no directory has an entry below itself that leads back to it, and a directory has one entry and link count 1. What a careless reader does with it: Walks d1/d2/d3/f/d2/d3/f and on without end. Right: f is a folder that gives an error, as it is d1 again.
