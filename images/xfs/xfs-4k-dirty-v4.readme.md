# xfs-4k-dirty-v4

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, dirty.

A version 4 volume cut off with a dirty log: version 2 inodes logged, one of them by an item of the core alone. The view shows what recovery makes of the volume.

Such a log has no checksums, and its inodes have the short core of version 2.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
