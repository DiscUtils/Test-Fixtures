# xfs-4k-zoned-gaps-bit

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 4096-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes, zone_gaps, zoned; an internal log of 16384 blocks, clean; an external realtime section of 65536 blocks.

The feature bit for gaps between zones is set, and there are no gaps: each zone can be filled to its end. `/cases/XFS-SB-032/subject` is a file of 20 MiB that goes over the end of the first zone. A reader that leaves out blocks at the end of each zone because of the bit alone reads the second part from the wrong place. `xfs-4k-zoned-gaps` is the volume where the gaps are real.
