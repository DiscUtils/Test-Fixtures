# fat-16-cluster-256k

**Facts** (generated from the build log and the tally): a 1280 MiB image.

Clusters of 256 KiB: 128 sectors of 2048 bytes. What a careless reader does with it: reads the sectors per cluster as a signed byte; takes every sector for 512 bytes.
