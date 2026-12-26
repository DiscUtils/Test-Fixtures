# xfs-4k-inv-bmap-027-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The volume breaks this rule: The bmbt agrees with the extent list: a btree lookup for an extent being changed finds it in the leaf, and a lookup for one being added does not find it already there. The rest of the volume is sound.

The break: The block at filesystem block 81, byte 80 (byte 331856 of the image), 8 bytes: `00000000000001f7`, was `00000000000001f6`.

Linux 7.3 mounts and reports nothing. `xfs_repair` finds it and repairs it without a loss.
