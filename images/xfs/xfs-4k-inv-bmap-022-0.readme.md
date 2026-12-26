# xfs-4k-inv-bmap-022-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: Every pointer of a btree-format fork's root and interior blocks names an fsblock inside the filesystem (agno below sb_agcount, agbno below the AG's size). The rest of the volume is sound.

The break: Inode 132 (`/cases/XFS-INV-BMAP-022/f`), byte 268 (byte 67852 of the image), 8 bytes: `0000000000020000`, was `0000000000000019`.

Linux 7.3 mounts, and an access fails: reading of `/cases/XFS-INV-BMAP-022/f` fails (EUCLEAN). The kernel says: `Inode 132 fork 0: Corrupt bmapbt pointer at level 1 index 0`. `xfs_repair` finds it, and its repair throws data away.
