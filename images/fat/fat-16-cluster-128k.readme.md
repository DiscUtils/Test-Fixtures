# fat-16-cluster-128k

**Facts** (generated from the build log and the tally): a 640 MiB image.

Clusters of 128 KiB: 128 sectors of 1024 bytes. What a careless reader does with it: reads the sectors per cluster as a signed byte; takes every sector for 512 bytes.
