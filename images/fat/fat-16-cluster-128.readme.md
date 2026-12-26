# fat-16-cluster-128

**Facts** (generated from the build log and the tally): a 320 MiB image.

FAT16 with 128 sectors to a cluster. What a careless reader does with it: reads the sectors per cluster as a signed byte; takes the length of the chain for the size of a file.
