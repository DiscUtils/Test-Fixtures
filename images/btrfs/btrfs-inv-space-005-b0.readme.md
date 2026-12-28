# btrfs-inv-space-005-b0

**Facts** (generated from the build log and the tally): a 1 GiB image.

This does not hold here: No free range recorded in the v1 free space cache of a block group, extent entry or set bitmap bit, overlaps an extent allocated in that group. What a careless reader does with it: Refuses a volume for a cache that only a writer needs. Right: all files read.
