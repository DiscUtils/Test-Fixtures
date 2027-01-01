# xfs-val-4k-log-append-xattrs

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log of attribute intents. Parent pointer set, remove and replace and user, root and secure attribute sets (a 255-byte name, a one-byte name, a 65536-byte value split over three records) are all released by done items, so a reader that redoes them shows extra or wrong attributes. One user attribute set has no done item: after replay the file has the attribute. The superblock has the log-incompatible xattr bit set.

A change of mode stands behind the parent pointer items, so a reader that stops at them shows the old mode.
