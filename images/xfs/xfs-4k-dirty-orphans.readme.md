# xfs-4k-dirty-orphans

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

Unlinked files held open at the cut: named files removed and a never-named temporary file on the unlinked lists on the disk, more removed files only in the log, with their inode cluster buffers.

Some of the files have no name any more but keep their inode, because a program had them open at the cut. They are no part of what a reader shows.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
