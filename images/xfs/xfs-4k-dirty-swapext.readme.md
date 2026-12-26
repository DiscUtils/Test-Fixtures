# xfs-4k-dirty-swapext

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, spinodes; an internal log of 4096 blocks, dirty.

Two files with 60 extents each swapped all of their extents, and the volume was cut off before the change left the log. The two inodes in the log carry a flag: the blocks of the extent tree get the new inode as their owner, and those blocks are not in the log themselves.

A reader that replays must change the owner in the tree blocks too, or its own check of the owner fails later. Without a replay each file still has its old content. Linux 7.3, which wrote this log, cannot replay it: the step that changes the owner checks the inode before its checksum is renewed, and the mount fails. The volume opens with `ro,norecovery`.
