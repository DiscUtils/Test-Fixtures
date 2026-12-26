# xfs-4k-edit-orphan-fifo

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A FIFO whose link count is 0 although its folder still names it. The inode is on an unlinked list of the first allocation group, as a removed file that is still open would be. The count, the list and the checksums are edited by hand.

Linux lists the name and reports 0 links. A reader that takes the count for the sign of a removed file leaves the name out.
