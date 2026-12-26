# xfs-4k-dirty-extlog

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an external log of 16384 blocks, dirty.

A volume that was cut off while its log was on another disk. Without that disk the changes are lost to a reader: the volume as it lies has no folder of cases, and only a replay from the log device brings it. The checker refuses a dirty log wherever it is, so a copy was mounted read-write and checked after the replay.
