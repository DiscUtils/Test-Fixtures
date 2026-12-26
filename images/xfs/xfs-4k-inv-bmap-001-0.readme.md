# xfs-4k-inv-bmap-001-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Both mappings of the file start at block 0: the second one was at a later block, which now has none. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-BMAP-001/f`), byte 192 (byte 67776 of the image), 8 bytes: `0000000000000000`, was `0000000000020000`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it, and its repair throws data away.
