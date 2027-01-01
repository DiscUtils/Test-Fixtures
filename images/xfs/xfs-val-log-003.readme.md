# xfs-val-log-003

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Header fields that no tool leaves this way: the spare bytes of an AGF are not zero, and the superblock has the log-incompatible bit that the driver sets only while logged attributes are in use. Both were set by bytes, with good checksums. The volume is checked before the edits too, so what the checker says after them comes from the edits. A reader that only reads should pass over both. The unknown compatible feature bit is in xfs-4k-edit-sb-compat, because the driver warns of it at every mount.
