# btrfs-inv-space-003-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

This does not hold here: While the quota status flags have neither INCONSISTENT nor RESCAN, the rfer and excl of each qgroup info item equal the referenced and exclusive bytes of the extents its qgroup covers; under simple quotas (status flag SIMPLE_MODE) only extents of generation enable_gen or later count, each for its owner subvolume alone and the qgroups above it, so both fields equal the bytes of those extents. What a careless reader does with it: Refuses a volume for its quota counts, or reports 12345 bytes as the size of s1. Right: all files read.
