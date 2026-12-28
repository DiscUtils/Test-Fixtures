# exfat-inv-boot-006-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: ClusterCount is at most (VolumeLength - ClusterHeapOffset) / 2^SectorsPerClusterShift, rounded down, and at most 2^32-11. What a careless reader does with it: trusts ClusterCount and shows a size and a free count larger than the volume, or reads clusters behind its end.
