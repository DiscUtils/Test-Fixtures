# xfs-4k-log-su

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume whose log has a stripe unit of 64 KiB: each write to the log is padded to a multiple of it, and record headers therefore stand further apart than their data needs.

A reader that steps from one record to the next by the length of the data finds padding where it expects a header.
