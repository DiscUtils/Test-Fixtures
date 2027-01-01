# xfs-val-4k-dirty-v4-log1

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, dirty.

A version 4 volume with a dirty version 1 log. Its records have one header block and are not filled up, and new inodes are logged as plain buffers and not by the item that newer volumes have.
