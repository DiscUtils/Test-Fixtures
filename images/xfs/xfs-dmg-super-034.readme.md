# xfs-dmg-super-034

**Facts** (generated from the build log and the tally): a 225 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-DMG-SUPER-034: --size 235929600. The mistake it shows: A reader that does not compare the size in the superblock with that of the image takes what is missing for zeros and shows empty or wrong folders and links without an error.

The image of xfs-val-4k-no-parent, cut off at 225 MiB, where its fourth allocation group starts, as a copy that ended early. The superblock still counts 300 MiB.
