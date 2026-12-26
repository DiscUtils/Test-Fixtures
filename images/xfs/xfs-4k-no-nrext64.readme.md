# xfs-4k-no-nrext64

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Version 3 inodes with the small extent counters: 32 bits for the data fork and 16 bits for the attribute fork, in the places that version 4 volumes use. Two files have several extents, and one also has an attribute that takes a block of its own.

A reader that picks the width of the counters by the inode's version, and not by its flag, reads wrong counts.
