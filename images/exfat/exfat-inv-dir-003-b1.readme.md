# exfat-inv-dir-003-b1

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A directory's DataLength is a whole number of clusters and equals the size of its allocation (its FAT chain, or the NoFatChain run). What a careless reader does with it: walks from FirstCluster to the 00h entry without looking at DataLength, or reads the first cluster before testing the length, and lists first.txt in /d; or computes the last cluster as count - 1 and fails.
