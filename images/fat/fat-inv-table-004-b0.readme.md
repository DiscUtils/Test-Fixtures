# fat-inv-table-004-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

The last FAT entry of a file holds the reserved value 0xFFF0. What a careless reader does with it: follows a chain to its end mark before it reads a file.
