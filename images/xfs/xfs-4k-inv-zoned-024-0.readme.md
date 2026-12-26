# xfs-4k-inv-zoned-024-0

**Facts** (generated from the build log and the tally): a 512 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes, zoned; an internal log of 16384 blocks, clean; an internal realtime section of 98304 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-ZONED-024: Superblock 0, byte 288 (byte 288 of the image), 8 bytes: `0000000000020000`, was `0000000000000000`. The mistake it shows: One that opens the volume and returns zeros, short content or other bytes for a file in the realtime section, such as /company/c1/extents, without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A zoned fs keeps its rt section either inside the data device (sb_rtstart non-zero) or on an external rt device (sb_rtstart 0), never both. The rest of the volume is sound.

The break: Superblock 0, byte 288 (byte 288 of the image), 8 bytes: `0000000000020000`, was `0000000000000000`.

Linux 7.3 refuses the volume. The kernel says: `can't use internal and external rtdev at the same time`.
