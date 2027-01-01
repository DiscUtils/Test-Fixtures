# xfs-val-realtime-001

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 16384 blocks.

The realtime device hands out space in units of seven blocks, which is not a power of two. The last blocks of the device do not fill a whole unit and belong to none.

The file's map counts in blocks and not in units. A reader that takes its numbers for units reads another part of the device. The rounding itself matters to a program that writes or checks only.

A removed file filled the device before these files were written. So the blocks of a unit that a file owns but never wrote hold old bytes, and a reader that returns them instead of zeros is seen.
