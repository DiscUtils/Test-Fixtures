# fat-inv-bpb-010-b0

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32 with a 16-bit FAT size that is not 0, in both boot sectors: a FAT16 volume with too many clusters. What a careless reader does with it: takes the 16-bit FAT size where it is not 0, on a volume that it knows for FAT32 by its root entries.
