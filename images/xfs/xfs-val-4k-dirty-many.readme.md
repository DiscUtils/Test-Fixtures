# xfs-val-4k-dirty-many

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log with many transactions, cut off after the last commit: checkpoints over several records, cancelled and reused buffers, sparse inode chunks, a directory that turns into node form, and buffers of the directory and attribute block types.

Each folder under `/cases` shows one thing in the log: a transaction over several records, a cancelled buffer, a sparse group of inodes and so on.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
