# xfs-4k-inv-attr-032-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: In the chain of blocks of one level of an attr da tree each block's back names the previous block, the last block's forw is 0 and the first block's back is 0 (the root block has forw and back 0). The rest of the volume is sound.

The break: The hash or attribute block at filesystem block 24, byte 0 (byte 98304 of the image), 4 bytes: `00000001`, was `00000000`.

Linux 7.3 mounts, and an access fails: listing the attributes of `/cases/XFS-INV-ATTR-032/f` fails (E2BIG). `xfs_repair` finds it, and its repair throws data away.
