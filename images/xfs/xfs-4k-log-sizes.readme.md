# xfs-4k-log-sizes

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume mounted with the smallest log buffer, 16 KiB, with some files made and the volume unmounted cleanly. The log records of that mount have the small size. A reader takes no data from a clean log, so it reads the same either way; a log checker or writer that knows only the 32 KiB default would get the record size wrong.
