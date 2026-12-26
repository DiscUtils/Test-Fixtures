# xfs-4k-inv-zoned-002-0

**Facts** (generated from the build log and the tally): a 512 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes, zoned; an internal log of 16384 blocks, clean; an internal realtime section of 98304 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-ZONED-002: Superblock 0, byte 288 (byte 288 of the image), 8 bytes: `000000000001ffff`, was `0000000000000000`. The mistake it shows: One that does not check sb_rtstart and uses it as the start of the realtime section on the data device: /company/c1/extents has other bytes or zeros. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: On a v5 filesystem with INCOMPAT_ZONED, sb_rtstart is 0 (separate rt device) or at least sb_dblocks (internal rt section after the data section); a value in between overlaps the data section. The rest of the volume is sound.

The break: Superblock 0, byte 288 (byte 288 of the image), 8 bytes: `000000000001ffff`, was `0000000000000000`.

Linux 7.3 refuses the volume. The kernel says: `sb_rtstart (131071) overlaps sb_dblocks (131072)`.
