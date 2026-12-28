# exfat-inv-file-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: DataLength of a file is at most ClusterCount clusters (ClusterCount * the cluster size in bytes). What a careless reader does with it: trusts the length: allocates a buffer of that size, takes it as a negative number or shows a file of 2^63 bytes.
