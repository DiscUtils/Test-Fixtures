# xfs-4k-inv-sb-016-0

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 5 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-016: Superblock 0, byte 8 (byte 8 of the image), 8 bytes: `0000000000009fd8`, was `0000000000007fe0`. Superblock 0, byte 88 (byte 88 of the image), 4 bytes: `00000005`, was `00000004`. The mistake it shows: A reader without this check that reads the header of every group only after it has opened the volume (sb.size) goes wrong a step later: read of 512 bytes at 134087168 past the end of the disk (134086656) (687 paths in all). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The data device (or image file) is at least sb_dblocks * sb_blocksize bytes long, so the last sector of the filesystem can be read. The rest of the volume is sound.

The break: Superblock 0, byte 8 (byte 8 of the image), 8 bytes: `0000000000009fd8`, was `0000000000007fe0`. Superblock 0, byte 88 (byte 88 of the image), 4 bytes: `00000005`, was `00000004`.

Linux 7.3 refuses the volume. The kernel says: `last sector read failed`.
