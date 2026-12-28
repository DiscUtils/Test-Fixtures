# xfs-4k-log-admin-uuid

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, meta_uuid, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

`xfs_admin -U` gave the volume a new UUID and wrote the log anew. That log starts at cycle 2: its one unmount record stands at the start of the log, its tail lies in cycle 1, and the rest is filled with records of cycle 1.

The log is clean. A reader that compares only the cycles of head and tail takes it for dirty.
