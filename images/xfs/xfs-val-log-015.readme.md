# xfs-val-log-015

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

A version 4 volume with version 1 log records, no LOGV2 bit and no attribute bit. A reader that wants version 2 records or the bits refuses it.
