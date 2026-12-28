# btrfs-inv-space-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The extent_count of a block group's free space info item equals the number of free extents of that group, counted from its free space extent items or from the runs of set bits in its bitmap items. What a careless reader does with it: Refuses a volume for a count that only a writer needs. Right: both files read.
