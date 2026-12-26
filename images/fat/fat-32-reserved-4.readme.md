# fat-32-reserved-4

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32 with 4 reserved sectors instead of 32. What a careless reader does with it: looks for the first FAT of a FAT32 volume at sector 32; takes a FAT32 volume only with 32 reserved sectors or more; looks for the first FAT of a FAT32 volume at sector 32.
