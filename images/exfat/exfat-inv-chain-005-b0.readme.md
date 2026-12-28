# exfat-inv-chain-005-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: In a FAT chain (NoFatChain clear, and the root), every entry followed holds a cluster index from 2 to ClusterCount+1 or a value of FFFFFFF7h or above. What a careless reader does with it: rejects 0, 1 and FFFFFFF7h and above only, follows the link past the last cluster and returns 4096 bytes of 5Ah from behind the volume as the second half of /a.bin.
