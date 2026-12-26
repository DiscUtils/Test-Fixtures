# xfs-4k-no-bigtime

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A version 5 volume with the old timestamps: 32 bits of seconds, with a sign, then 32 bits of nanoseconds. Five files have a modification time at an edge: the first and the last second (1901 and 2038), the second before 1970, and 1970 itself.

A reader gets these wrong when it reads the seconds without a sign, or when it decodes every version 5 time as one 64-bit count of nanoseconds.
