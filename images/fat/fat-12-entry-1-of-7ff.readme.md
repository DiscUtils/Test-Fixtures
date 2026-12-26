# fat-12-entry-1-of-7ff

**Facts** (generated from the build log and the tally): a 1440 KiB image.

FAT[1] of a FAT12 volume is 0x7FF: the bit that says dirty on FAT16 means nothing here. What a careless reader does with it: takes the top bit of FAT[1] for a clean bit on FAT12 as well.
