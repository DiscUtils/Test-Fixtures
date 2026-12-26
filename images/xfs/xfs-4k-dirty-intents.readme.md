# xfs-4k-dirty-intents

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log whose intents have no done items: a free of a file's last blocks followed by a move of the rest, and one unfinished intent each for extent free, reverse map, reference count, block map, attribute and exchange. The items are appended by hand after a clean log.

The driver writes an intent and its done item together in most cases, so these were put in the log by hand. A replay must carry out each intent that has no done item.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
