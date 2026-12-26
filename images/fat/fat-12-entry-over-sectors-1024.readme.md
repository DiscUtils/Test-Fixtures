# fat-12-entry-over-sectors-1024

**Facts** (generated from the build log and the tally): a 3000 KiB image.

A FAT12 entry of which one half lies in the next sector of 1024 bytes. What a careless reader does with it: reads a FAT12 entry in the last byte of a sector without its second half.
