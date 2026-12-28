# exfat-inv-chain-007-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: FirstCluster of a Stream Extension with a non-zero DataLength is a cluster index from 2 to ClusterCount+1. What a careless reader does with it: computes a sector from the index without a check and returns 4096 bytes of 5Ah from before the cluster heap in /a.bin.
