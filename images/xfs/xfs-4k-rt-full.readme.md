# xfs-4k-rt-full

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 1048576 blocks.

The largest unit a realtime device may have, 1 GiB, with each of the four units in use by one small file. The bitmap has no free bit left and the free-space summary is all zeros.

The files start at 0, 1, 2 and 3 GiB of the realtime device. A reader that computes the unit in bytes with too few bits, or that reads such a file from the main device, returns other bytes.
