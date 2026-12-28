# exfat-inv-guid-005-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: AllocationPossible (bit 0 of GeneralPrimaryFlags) of an in-use Volume GUID entry is 0. What a careless reader does with it: honours the set AllocationPossible bit, reads FirstCluster 55906 and DataLength 0 as for any primary with an allocation, finds the cluster outside this 16 MiB volume's heap and refuses the volume or reports it corrupt.
