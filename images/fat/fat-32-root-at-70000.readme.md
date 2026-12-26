# fat-32-root-at-70000

**Facts** (generated from the build log and the tally): a 40 MiB image.

A FAT32 root that begins in cluster 70000, a number that needs the high half of the cluster field. What a careless reader does with it: looks for the FAT32 root at cluster 2.
