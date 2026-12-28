# exfat-inv-chain-008-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: A NoFatChain allocation ends inside the cluster heap: FirstCluster plus DataLength in clusters, rounded up, is at most ClusterCount+2. What a careless reader does with it: reads past the cluster heap and passes a short read off as the file (the 4096 bytes of 5Ah), or crashes.
