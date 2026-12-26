# xfs-4k-log-append-efi

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

The log was left dirty by records written by hand: extent free intents with no done item, from one extent to as many as one log record holds. The files they belonged to already have no extents in their inodes, so recovery only has to give the blocks back. A reader of files sees the same before and after; one that skips the intents leaves space lost, and one that assumes at most the driver's sixteen extents per intent fails.
