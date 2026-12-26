# fat-16-cluster-512k

**Facts** (generated from the build log and the tally): a 2560 MiB image.

Clusters of 512 KiB: 128 sectors of 4096 bytes. What a careless reader does with it: reads the sectors per cluster as a signed byte; takes every sector for 512 bytes.
