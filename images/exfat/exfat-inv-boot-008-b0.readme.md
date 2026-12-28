# exfat-inv-boot-008-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: FatOffset is at least 24 and ClusterHeapOffset is at least FatOffset + FatLength * NumberOfFats. What a careless reader does with it: does not test FatOffset against the 24 sectors of the boot regions and lists the files through a FAT that lies in the backup boot region.
