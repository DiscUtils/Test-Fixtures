# xfs-val-4k-zoned-internal

**Facts** (generated from the build log and the tally): a 1600 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes, zoned; an internal log of 16384 blocks, clean; an internal realtime section of 327680 blocks.

A zoned realtime section on the same disk, behind the data section, with five zones: the fewest that a volume may have. Block numbers in the realtime section start from 0 at its own beginning.

A reader has to add the section's start from the superblock to reach a file's data. Without it, the data of these files comes from the wrong place in the data section, with no error.

One file is not in the zones: its folder had the realtime flag taken off, so the file has none either, and its data is in the data section.
