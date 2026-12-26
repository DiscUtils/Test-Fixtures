# fat-16-ea-handle

**Facts** (generated from the build log and the tally): a 16 MiB image.

The high word of a first cluster set on FAT16, as OS/2 leaves its extended attributes' handle there. What a careless reader does with it: reads the high half of the first cluster on FAT12/16 too.
