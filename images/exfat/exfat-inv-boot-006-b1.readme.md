# exfat-inv-boot-006-b1

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: ClusterCount is at most (VolumeLength - ClusterHeapOffset) / 2^SectorsPerClusterShift, rounded down, and at most 2^32-11. What a careless reader does with it: tests the count in unsigned arithmetic, so VolumeLength - ClusterHeapOffset wraps to a huge room when the heap starts past the end, and lists the files.
