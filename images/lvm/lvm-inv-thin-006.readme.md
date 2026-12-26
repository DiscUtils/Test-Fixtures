# lvm-inv-thin-006

**Facts** (generated from the build log and the tally): a 64 MiB image.

Block 0 holds the superblock of the metadata snapshot, sound but for its block number. Goes on without a look at that number, nor at the counts, which are 0 there: thin1 comes out as it was at the snapshot, with older bytes, and the later volume is missing. The driver refuses the pool.
