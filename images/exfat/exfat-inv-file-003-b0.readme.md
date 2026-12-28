# exfat-inv-file-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A Stream Extension with NoFatChain set has a DataLength above 0. What a careless reader does with it: takes the last cluster of the run as FirstCluster + count - 1 with count 0 (unsigned underflow, a huge read), or reads cluster 7 because FirstCluster is valid and returns B bytes.
