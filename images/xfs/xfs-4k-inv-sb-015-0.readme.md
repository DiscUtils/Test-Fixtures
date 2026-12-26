# xfs-4k-inv-sb-015-0

**Facts** (generated from the build log and the tally): a 128 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-015: Superblock 0, byte 8 (byte 8 of the image), 8 bytes: `000000000000603f`, was `0000000000008000`. The mistake it shows: takes the count for the end of the volume: the files behind it are cut or fail; right is a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The superblock counts fewer blocks than the volume has: the last group would have 63. The rest of the volume is sound.

The break: Superblock 0, byte 8 (byte 8 of the image), 8 bytes: `000000000000603f`, was `0000000000008000`.

Linux 7.3 refuses the volume. The kernel says: `SB sanity check failed`. `xfs_repair` finds it and repairs it without a loss.
