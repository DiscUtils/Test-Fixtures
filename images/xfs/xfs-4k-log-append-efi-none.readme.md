# xfs-4k-log-append-efi-none

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log that ends in an intent to free extents which names none, and no done item. No writer makes it. Recovery takes it as work with nothing to do: the driver mounts the volume, and it is sound after the replay. The record was put after the head of a clean log.
