# xfs-val-4k-log-append-done

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log built by hand in which each intent (extent free, reverse map, reference count, block map, exchange) has its done item in a later record, plus a done item with no intent. A reader that redoes a released block map or exchange intent shows a hole or swapped files. One extent free intent is split over two records and has no done item, so replay does finish it, on a file already emptied in its inode; a reader that cannot join the two parts fails the replay.
