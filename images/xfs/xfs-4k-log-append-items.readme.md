# xfs-4k-log-append-items

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

Buffer and inode items made by hand. Two symlink blocks are newer on disk than their logged copies, so the link targets must stay as they are. Two inodes are newer than their logged cores and keep mode 644. Items with only the timestamp or version flag, and one with non-zero DMAPI and padding fields and a project id, must be applied.
