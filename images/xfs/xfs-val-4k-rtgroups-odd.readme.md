# xfs-val-4k-rtgroups-odd

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 36864 blocks.

Realtime groups of 12288 blocks, which is no power of two, with files in the second and third group. A block number holds the group in its high bits, and the place on the device has to be worked out by multiplying. One file has its data on the realtime device and its attributes in blocks of the data device.
