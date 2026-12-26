# xfs-4k-rtgroups-meta-uuid

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, meta_uuid, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 16384 blocks.

The UUID was changed with xfs_admin after the files were written. The realtime superblock holds the new UUID and the old one as metadata UUID.
