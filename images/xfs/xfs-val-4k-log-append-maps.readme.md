# xfs-val-4k-log-append-maps

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log: its last records were appended to the log of a cleanly unmounted volume. Some reverse map, reference count, block map and exchange intents have their done items in the log, so recovery drops them. A reader that runs them anyway changes files: the entries include unmaps and changed counts. The others have no done item, and recovery must run them in the order of the log. The block map intents among them move the data of three files from offset 0 to 16384, first the unmap and then the map: a reader that does not finish them returns the data at the old place, and one that runs half of a pair loses it. The reverse map and reference count intents end as they began, so only a wrong count tells of a mistake there. One reverse map intent and one reference count intent are as long as a log record allows.

The view shows what recovery makes of the volume.
