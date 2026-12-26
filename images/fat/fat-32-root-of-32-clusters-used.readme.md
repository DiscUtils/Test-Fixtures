# fat-32-root-of-32-clusters-used

**Facts** (generated from the build log and the tally): a 40 MiB image.

A FAT32 root of 32 clusters, as FreeDOS makes it, after use: the first cluster holds deleted entries only, a file stands in the second. What a careless reader does with it: reads the first cluster of a folder only.
