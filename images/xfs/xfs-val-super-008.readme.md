# xfs-val-super-008

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, meta_uuid, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The UUID changed by xfs_admin -U after the format: the superblocks hold the new UUID, all other metadata the old one, named by sb_meta_uuid.

A reader must compare the UUID in each block with the old one.
