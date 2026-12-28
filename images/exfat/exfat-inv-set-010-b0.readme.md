# exfat-inv-set-010-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: FirstCluster of a Vendor Allocation entry with a non-zero DataLength lies in the cluster heap (2 to ClusterCount + 1). What a careless reader does with it: follows the vendor allocation while reading the set and fails the whole file, or takes its clusters as sound and reports a wrong used map.
