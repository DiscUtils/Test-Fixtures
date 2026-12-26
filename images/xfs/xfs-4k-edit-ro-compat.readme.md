# xfs-4k-edit-ro-compat

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes, unknown_0x10; an internal log of 16384 blocks, clean.

The superblock has a read-only compatible feature bit that nothing defines. Such a bit promises that an implementation that does not know it can still read the volume, but must not write to it. Linux refuses a read-write mount and allows a read-only one; `xfs_repair` stops.

A reader that treats every unknown feature bit alike refuses a volume that it could read, or writes to one that it should leave alone.
