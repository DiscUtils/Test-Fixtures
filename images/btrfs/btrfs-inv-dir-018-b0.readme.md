# btrfs-inv-dir-018-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The key offset of a DIR_INDEX item is below 2^64-1. What a careless reader does with it: Goes on at the index plus 1, which is 0 again, and lists d without end. Right: the listing of d is an error.
