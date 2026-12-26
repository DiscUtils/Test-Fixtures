# xfs-4k-inv-inode-032-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The link count of a file is 2147483648, one more than XFS allows. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-032/f`), byte 16 (byte 67600 of the image), 4 bytes: `80000000`, was `00000001`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it and repairs it without a loss.
