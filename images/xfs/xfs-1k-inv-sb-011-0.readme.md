# xfs-1k-inv-sb-011-0

**Facts** (generated from the build log and the tally): a 512 MiB image; XFS version 5 with 512-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 65536 blocks, no-record.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-011: Superblock 0, byte 4 (byte 4 of the image), 4 bytes: `00000200`, was `00000400`. Superblock 0, byte 120 (byte 120 of the image), 1 byte: `09`, was `0a`. Superblock 0, byte 106 (byte 106 of the image), 2 bytes: `0001`, was `0002`. Superblock 0, byte 123 (byte 123 of the image), 1 byte: `00`, was `01`. Superblock 0, byte 80 (byte 80 of the image), 4 bytes: `00000008`, was `00000004`. The mistake it shows: One that checks nothing: /company/c0/n000 is missing; /company/c0/n001 is missing (122 paths in all); right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: On a v5 filesystem sb_blocksize is at least XFS_MIN_CRC_BLOCKSIZE (1024 bytes). The rest of the volume is sound.

The break: Superblock 0, byte 4 (byte 4 of the image), 4 bytes: `00000200`, was `00000400`. Superblock 0, byte 120 (byte 120 of the image), 1 byte: `09`, was `0a`. Superblock 0, byte 106 (byte 106 of the image), 2 bytes: `0001`, was `0002`. Superblock 0, byte 123 (byte 123 of the image), 1 byte: `00`, was `01`. Superblock 0, byte 80 (byte 80 of the image), 4 bytes: `00000008`, was `00000004`.

Linux 7.3 refuses the volume. The kernel says: `Block size (512 bytes) too small for Version 5 superblock (minimum 1024 bytes)`. `xfs_repair` finds it and repairs it without a loss.
