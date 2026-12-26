# xfs-4k-zoned-reset

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes, zoned; an internal log of 16384 blocks, clean; an external realtime section of 327680 blocks.

A zone of the realtime device is full, and its counter of used blocks says 0. A power loss between the counter's last change and the reset of the zone leaves this. The mount takes the zone as empty. Here the file and the reverse map records of its blocks are still in place, because the image was made by an edit of the counter.

A reader that only reads files should not depend on the counter; one that trusts it may take the file's blocks for free.
