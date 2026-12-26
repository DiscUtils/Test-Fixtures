# xfs-4k-inv-symlink-005-1

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

The tenth and last byte of a target is zero, and the format allows no such byte in a target. The size stays. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-SYMLINK-005/link`), byte 185 (byte 67769 of the image), 1 byte: `00`, was `74`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it, and its repair throws data away.
