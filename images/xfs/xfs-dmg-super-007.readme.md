# xfs-dmg-super-007

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, needsrepair, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-DMG-SUPER-007: set sb:0 --crc recompute features_incompat=features_incompat|0x10. The mistake it shows: A reader that ignores NEEDSREPAIR opens the volume and shows its files without a word, where the driver refuses until xfs_repair has run.

A repair that did not end leaves this mark; here a field edit set it in the first superblock of a whole volume. The driver refuses a normal mount; xfs_repair clears the mark.
