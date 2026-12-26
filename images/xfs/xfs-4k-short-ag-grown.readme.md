# xfs-4k-short-ag-grown

**Facts** (generated from the build log and the tally): a 304 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 5 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The filesystem was grown by a few MiB, leaving a last group far shorter than mkfs makes. Files are spread over the groups, one of them in the short one. A reader that rounds the group count down misses it.
