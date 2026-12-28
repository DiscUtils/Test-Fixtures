# exfat-clusters-above-2-28

**Facts** (generated from the build log and the tally): a 132 GiB image.

Files in clusters above 2^28: a reader that drops the top four bits, as of FAT32, lands in /old. What a careless reader does with it: masks FAT entries or FirstCluster to 28 bits as in FAT32 and returns bytes of low clusters (the freed range, or the bitmap). FatFs masks only the top bit of a FAT value (ff.c:1230), which leaves these numbers intact. The build time and the space mkfs.exfat takes are unobserved; record the cluster numbers in the build log.
