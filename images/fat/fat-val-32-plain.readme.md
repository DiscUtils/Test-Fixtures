# fat-val-32-plain

**Facts** (generated from the build log and the tally): a 40 MiB image.

A FAT32 volume of 40 MiB in use, as mkfs.fat and Linux make it. What a careless reader does with it: reads the boot sector's label at byte 43 on every volume; takes no volume whose 16-bit FAT size is 0; the common form: every reader of FAT has to get it, and one that does not reads nothing here.
