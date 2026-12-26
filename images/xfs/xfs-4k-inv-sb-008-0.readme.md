# xfs-4k-inv-sb-008-0

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes, unknown_0x10; an internal log of 4096 blocks, clean.

The superblock has an unknown read-only compatible feature. The rest of the volume is sound.

The break: Superblock 0, byte 212 (byte 212 of the image), 4 bytes: `0000001f`, was `0000000f`.

Linux 7.3 mounts it read-only and refuses to write. The kernel says: `Superblock has unknown read-only compatible features (0x10) enabled`.
