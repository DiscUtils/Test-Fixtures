# xfs-dmg-log-158

**Facts** (generated from the build log and the tally): an image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an external log of 16384 blocks, dirty; an external realtime section of 16384 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-DMG-LOG-158. The mistake it shows: A reader that does not compare the uuid of the log records with that of the superblock replays the changes of the other volume into this one, and shows its files or broken folders.

Two disks were mixed up: the data disk and the realtime disk are those of xfs-val-log-001, the log disk is that of xfs-val-log-012, which was cut off with changes in its log. No byte was edited. The uuid in the log records is the only thing that says that the log is not of this volume.
