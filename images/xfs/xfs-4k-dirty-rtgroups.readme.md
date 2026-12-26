# xfs-4k-dirty-rtgroups

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty; an external realtime section of 16384 blocks.

A dirty log the driver wrote on a volume with realtime groups: bitmap, summary and realtime btree buffers, the logged roots of the realtime btrees, a label change that neither superblock holds yet, and a copy-on-write staging extent left on the realtime device.

The realtime device is a second disk. The trees of a realtime group have their roots in inodes, which the log holds in another form than the disk.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
