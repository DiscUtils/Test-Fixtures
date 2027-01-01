# xfs-val-4k-dirty-32bit

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log with items in the layout of a 32-bit kernel: inode items of 52 bytes, and extent free intents and their done item with extents of 12 bytes.

The items were rewritten by hand from those of a 64-bit kernel, for lack of a 32-bit one. A reader tells the two layouts apart by the length of the item.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.

The transaction with the first intent also changes the mode of the file, so a reader that stops at the intent shows the old mode.
