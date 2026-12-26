# xfs-2k-quota

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 2048-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 32768 blocks, clean.

User quota on blocks of 2 KiB. A block holds 15 quota records and leaves 8 bytes over, so users 14 and 15 lie in different blocks.

A reader that counts a different number of records in a block finds user 14 and gives users 15 and 16 the wrong limits.
