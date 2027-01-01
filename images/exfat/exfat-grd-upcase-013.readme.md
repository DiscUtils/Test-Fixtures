# exfat-grd-upcase-013

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-GRD-UPCASE-013: up-case entry of the root FirstCluster@20 u32le 0. The mistake it shows: Reads the up-case table from cluster 0, outside the cluster heap, and throws or takes those bytes as the table.

This does not hold here: FirstCluster of the Up-case Table entry lies in 2..ClusterCount+1. What a careless reader does with it: reads outside the cluster heap and throws, or takes those bytes as the table. A right reader refuses the volume, or lists the files without the table.
