# xfs-4k-inv-sb-067-0

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-067: Superblock 0, byte 272 (byte 272 of the image), 4 bytes: `00000001`, was `00000000`. The mistake it shows: One that believes the count looks for the metadata files of a realtime group that is not there, and stops with an unclear error or shows an object for it. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The superblock counts one realtime group more than the realtime size and the group size give. The rest of the volume is sound.

The break: Superblock 0, byte 272 (byte 272 of the image), 4 bytes: `00000001`, was `00000000`.

Linux 7.3 refuses the volume. The kernel says: `Realtime groups (1) do not cover the entire rt section; need (0) groups`. `xfs_repair` finds it and repairs it without a loss.
