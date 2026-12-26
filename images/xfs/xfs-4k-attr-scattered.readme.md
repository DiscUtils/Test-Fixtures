# xfs-4k-attr-scattered

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, spinodes; an internal log of 4096 blocks, clean.

An attribute whose value takes three blocks that lie apart. The free blocks of the volume are all single, so the value could not get blocks in a row. A reader has to look up each block of the value.
