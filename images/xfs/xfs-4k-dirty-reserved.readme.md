# xfs-4k-dirty-reserved

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log whose records have eight header blocks (`logbsize=256k`), written by one checkpoint that makes a folder of 300 files. In the first record to be replayed, the reserved bytes of the record header and of its first extended header are not zero, and `h_pad0` holds a value; the record's checksum is right again. Linux and xfsprogs never look at these bytes. After the replay the folder has all 300 files; before it, there is no such folder.
