# xfs-val-realtime-002

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 16384 blocks.

A volume with a realtime device in the older layout, without realtime groups. The files' data lies on the second disk, and the bitmap and summary of its free space are plain files without block headers. Kept and deleted files take turns on the device, so the free space is in several pieces.

A reader needs both disks, and has to look at each inode's realtime flag to know which of them an extent is on. The words of the bitmap and the summary are in the byte order of the machine that wrote them, unlike the rest of the volume.
