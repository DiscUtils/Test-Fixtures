# exfat-grd-chain-020

**Facts** (generated from the build log and the tally): a 16 MiB image.

The guard for a chain that leads past the cluster heap: the FAT entry of /a.bin's first cluster points to cluster 3586, one past the last cluster of the heap, and nothing else on the volume is wrong. A careless reader computes the sector of that cluster and reads past the volume or returns whatever lies there; a right one fails the read of /a.bin and lists the rest.
