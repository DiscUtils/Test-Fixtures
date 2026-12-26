# fat-32-flags-0080

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32 with the flags 0x0080 and FATs that differ: Linux reads the first, whatever the flags say. What a careless reader does with it: reads the last FAT copy.
