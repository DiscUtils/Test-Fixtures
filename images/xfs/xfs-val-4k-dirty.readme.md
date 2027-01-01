# xfs-val-4k-dirty

**Facts** (generated from the build log and the tally): a 320 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A volume cut off while mounted: its last changes are in the log alone. A reader that replays the log (or refuses) gives the files of the view; one that ignores the log gives the volume as it lies, with stale counters. The volume was also grown from 300 to 320 MiB just before, and only the log knows the new size. The log holds the driver's ordinary items: buffers of the common types, inodes in every form, a chunk of new inodes, quota changes and a new label.
