# xfs-4k-inv-inode-033-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The nanoseconds of the file's modification time are 4294967295, and the format allows less than 1000000000. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-INODE-033/f`), byte 44 (byte 67628 of the image), 4 bytes: `ffffffff`, was `03cf7fda`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it, and its repair throws data away.
