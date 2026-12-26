# xfs-4k-inv-ag-001-0

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 8 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, no-record.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-AG-001: Superblock 0, byte 84 (byte 84 of the image), 4 bytes: `00000fff`, was `00001ff8`. Superblock 0, byte 124 (byte 124 of the image), 1 byte: `0c`, was `0d`. Superblock 0, byte 88 (byte 88 of the image), 4 bytes: `00000008`, was `00000004`. The mistake it shows: computes the places of the groups from the wrong size: the folders of groups 1 and 2 are lost, and names in `decoy` and `block` show the bytes of other files; right is a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The superblock says a group has 4095 blocks, one less than the smallest group of 16 MiB, where it has 8184. The rest of the volume is sound.

The break: Superblock 0, byte 84 (byte 84 of the image), 4 bytes: `00000fff`, was `00001ff8`. Superblock 0, byte 124 (byte 124 of the image), 1 byte: `0c`, was `0d`. Superblock 0, byte 88 (byte 88 of the image), 4 bytes: `00000008`, was `00000004`.

Linux 7.3 refuses the volume. The kernel says: `SB sanity check failed`. `xfs_repair` finds it and repairs it without a loss.
