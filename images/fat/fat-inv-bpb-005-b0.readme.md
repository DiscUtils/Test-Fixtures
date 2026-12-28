# fat-inv-bpb-005-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

FAT16 with 0 root entries: a root that holds nothing. What a careless reader does with it: takes the root for 512 entries; takes a volume without root entries for FAT32, one with some for FAT12/16.
