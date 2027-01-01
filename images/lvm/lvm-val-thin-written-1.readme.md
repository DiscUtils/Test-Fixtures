# lvm-val-thin-written-1

**Facts** (generated from the build log and the tally): a 200 MiB image.

Thin pools as lvm2 and the kernel write them in ordinary use: one volume, several volumes, snapshots that share blocks, and holes. A reader has to walk the two-level mapping tree and return zeroes for blocks that were never mapped. One pool has a transaction number above 2^32, the same in the text and in its superblock. Each pool is small enough to check by hand against its dump.
