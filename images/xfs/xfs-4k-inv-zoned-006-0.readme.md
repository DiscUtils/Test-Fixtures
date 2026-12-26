# xfs-4k-inv-zoned-006-0

**Facts** (generated from the build log and the tally): a 512 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, rmapbt, spinodes, zoned; an internal log of 16384 blocks, clean; an external realtime section of 98304 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-ZONED-006: Superblock 0, byte 216 (byte 216 of the image), 4 bytes: `000002eb`, was `000003eb`. The mistake it shows: One that checks nothing and takes sizes from the superblock's shifts: /company/c1/extents has other bytes; right is a refusal of the volume (Linux crashes). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: INCOMPAT_ZONED is only valid together with INCOMPAT_METADIR (realtime groups). The rest of the volume is sound.

The break: Superblock 0, byte 216 (byte 216 of the image), 4 bytes: `000002eb`, was `000003eb`.

Linux 7.3 crashes.
