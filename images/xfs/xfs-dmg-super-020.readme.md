# xfs-dmg-super-020

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-DMG-SUPER-020: set sb:0 --crc recompute +126:1=1. The mistake it shows: Opens the volume and shows its file as if nothing was wrong, where the driver refuses it.

A mkfs that did not end leaves this: `sb_inprogress` is 1, the value mkfs writes first and clears at its end. Here a field edit set it, and everything else on the volume is complete, but Linux refuses to mount it.

A reader that ignores this field opens a volume that may be half made.
