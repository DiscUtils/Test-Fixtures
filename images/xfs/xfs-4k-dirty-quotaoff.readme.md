# xfs-4k-dirty-quotaoff

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, lazysbcount, projid32; an internal log of 16384 blocks, dirty.

A version 4 volume written by Linux 3.10 and cut off after user quota was switched off while mounted: the dirty log holds the two quotaoff items.

Current kernels do not write these items, so Linux 3.10 did. They change nothing in the files.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
