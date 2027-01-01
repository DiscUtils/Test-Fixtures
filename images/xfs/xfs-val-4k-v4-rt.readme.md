# xfs-val-4k-v4-rt

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, lazysbcount, projid32; an internal log of 2048 blocks, clean; an external realtime section of 16384 blocks.

A version 4 volume with a realtime device. Three things stand on it that look like more than they are.

One file lies on the realtime device in 40 pieces. That is too many for its inode, so the list of the pieces is in blocks of its own, and those are on the data device. A reader that goes to the realtime device for them finds no list.

The two links are for readers that do not stop at the size, or do not look at the version of the inode. Behind the first target its block still holds the end of an older one, and byte 127 of the second link's inode is a letter of its target, not a flag.
