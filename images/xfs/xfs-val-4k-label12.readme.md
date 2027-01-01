# xfs-val-4k-label12

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume whose label fills all 12 bytes with no terminating NUL and holds two accented letters and the control bytes 0x01 and 0x7F, formatted with no limit on the space for inodes, with three small files. A reader gets it wrong when it reads past the label field, cuts or converts the label, or takes a limit of 0 percent as no room for inodes.
