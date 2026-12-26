# xfs-4k-dirty-meta-uuid

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, meta_uuid, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A UUID changed by xfs_admin -U, then a small dirty log: one checkpoint in one record, whose header carries the new UUID and whose logged inodes the old one.

The headers of the log carry the new UUID, the inodes in it the old one. Both are right.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
