# xfs-4k-many-ags

**Facts** (generated from the build log and the tally): a 16 GiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 1024 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 2001 blocks, clean.

A sparse volume cut into over a thousand allocation groups of the smallest size mkfs makes, with a small log. Many folders spread over the groups; a file sits in one of the highest. A reader that limits the number of groups or cuts the group number short does not find it.
