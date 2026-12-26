# xfs-4k-v4-log-append

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, dirty.

A version 4 volume with a log that was not applied. It changes the mode and owner of four files. A counter in each inode says which of the two versions is newer: two changes apply, one of them past the point where the counter starts again, and two are older than the disk.

`view.jsonl` shows the volume with the log applied.
