# xfs-dmg-realtime-010

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 16384 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-DMG-REALTIME-010: The realtime disk of the set is not given. No byte was edited. The mistake it shows: A reader that does not notice the missing disk returns zeros, or bytes of the data disk, for the files on it without a word. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume was made as xfs-val-realtime-002 was, with files on a realtime disk of 64 MiB; that disk is lost, and only the data disk is here. The folders and inodes are whole, the content of the realtime files is gone.
