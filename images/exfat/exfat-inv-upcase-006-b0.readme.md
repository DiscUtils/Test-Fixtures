# exfat-inv-upcase-006-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-UPCASE-006: up-case entry of the root FirstCluster@20 u32le 0. The mistake it shows: Silently takes a default table and lists the files, or reads outside the cluster heap and throws. Right: as Linux reads (rules.md section 7): the sector read fails and the mount is refused with -EIO. A cluster past the heap but inside the device would instead give the built-in table. fsck.exfat finds the table at cluster 3, after the bitmap, rewrites the entry and exits 1. relan refuses with -EIO.

This does not hold here: FirstCluster of the Up-case Table entry lies in 2..ClusterCount+1. What a careless reader does with it: silently takes a default table and lists the files, or reads outside the cluster heap and throws.
