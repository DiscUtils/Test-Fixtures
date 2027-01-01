# fat-val-16-reserved-65535

**Facts** (generated from the build log and the tally): a 48 MiB image.

FAT16 whose first FAT lies behind 65535 reserved sectors. What a careless reader does with it: looks for the first FAT behind the boot sector; takes a FAT12/16 volume only with one reserved sector.
