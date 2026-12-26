# xfs-4k-inv-bmap-005-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: The bmdr root of a btree-format fork has bb_level from 1 to the maximum bmbt height and bb_numrecs from 1 to what the fork's root space holds. The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-BMAP-005/f`), byte 178 (byte 67762 of the image), 2 bytes: `0000`, was `0001`.

Linux 7.3 mounts, and an access fails: `lstat` of `/cases/XFS-INV-BMAP-005/f` fails (EUCLEAN). The kernel says: `corrupt inode 132 (btree)`. `xfs_repair` finds it, and its repair throws data away.
