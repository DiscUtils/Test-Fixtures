# exfat-inv-dir-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A directory's DataLength is a whole number of clusters and equals the size of its allocation (its FAT chain, or the NoFatChain run). What a careless reader does with it: rounds the length down to whole clusters and misses the files in the last cluster, or refuses /d.
