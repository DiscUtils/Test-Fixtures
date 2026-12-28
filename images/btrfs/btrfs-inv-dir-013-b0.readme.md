# btrfs-inv-dir-013-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: In a subvolume tree the size in a directory's inode item is twice the sum of the name lengths of the directory's entries, 0 for an empty directory. What a careless reader does with it: Takes d for empty, as its size is 0. Right: zebra, apple and mango.
