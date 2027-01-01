# xfs-val-4k-log-append

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

The log of this volume is dirty and holds operations no writer leaves at will. Files have data at their start and a longer size; most transactions move that data further into the file when the log is replayed. Transactions with no commit, or with too small an operation count, must leave their file alone. Others have a commit with an extra end flag, non-zero reserved bytes, a transaction header cut in two, or two transactions mixed operation by operation.
