# xfs-4k-log-torn-only

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The log was cleanly closed, and then one more record was appended, with a whole change to the file `before` and a wrong record checksum. Such a record counts as never written: the log is clean, nothing is replayed, and `before` keeps its data at offset 0. The file `s` is the control.
