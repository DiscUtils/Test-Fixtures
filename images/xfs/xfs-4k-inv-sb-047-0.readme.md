# xfs-4k-inv-sb-047-0

**Facts** (generated from the build log and the tally): a 130944 KiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-SB-047: Superblock 0, byte 56 (byte 56 of the image), 8 bytes: `7fffffffffffffff`, was `0000000000000080`. The mistake it shows: A reader without this check (sb.rootino) goes wrong a step later: read of 512 bytes at 4717754796851184305152 past the end of the disk (134086656) (687 paths in all); right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: sb_rootino names an inode of an allocated inode chunk in an AG of the filesystem. The rest of the volume is sound.

The break: Superblock 0, byte 56 (byte 56 of the image), 8 bytes: `7fffffffffffffff`, was `0000000000000080`.

Linux 7.3 refuses the volume. The kernel says: `Failed to read root inode 0x7fffffffffffffff, error 22`. `xfs_repair` finds it and repairs it without a loss.
