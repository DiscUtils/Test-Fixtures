# fat-val-32-root-at-70000

**Facts** (generated from the build log and the tally): a 40 MiB image.

A FAT32 root that begins in cluster 70000. What a careless reader does with it: looks for the FAT32 root at cluster 2; reads the low 16 bits of the root's cluster.
