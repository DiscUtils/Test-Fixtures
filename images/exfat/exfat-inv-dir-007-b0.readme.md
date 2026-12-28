# exfat-inv-dir-007-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A directory with a non-zero DataLength has its FirstCluster in the cluster heap (2 to ClusterCount + 1). What a careless reader does with it: reads outside the heap and fails or returns garbage.
