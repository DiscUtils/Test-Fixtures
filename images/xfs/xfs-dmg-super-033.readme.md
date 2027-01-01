# xfs-dmg-super-033

**Facts** (generated from the build log and the tally): a 375 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 5 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A grow from four to five allocation groups was cut off before the copies of the superblock were written: the first superblock has 5 groups and 96000 blocks, all four copies have 4 groups and 76800 blocks, with sb_inprogress 1.

A reader that takes the sizes from a copy of the superblock leaves out the fifth group and refuses the file that lies in it.

Linux mounts without a word and returns every file, also the one in the fifth group.
