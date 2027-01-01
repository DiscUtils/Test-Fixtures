# xfs-val-dir-031

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume that ignores the case of ASCII letters in names and still has a folder with both a and A. The names must be listed as they are stored, and a search must first look for the exact name.
