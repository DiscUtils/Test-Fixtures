# fat-12-entry-over-sectors-4096

**Facts** (generated from the build log and the tally): a 12000 KiB image.

A FAT12 entry of which one half lies in the next sector of 4096 bytes. What a careless reader does with it: reads a FAT12 entry in the last byte of a sector without its second half.
