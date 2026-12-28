# exfat-inv-chain-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: No FAT entry of a file's cluster chain points to a cluster already in that chain. What a careless reader does with it: follows the chain to its end mark with no bound and never ends (to count clusters or to build an extent list).
