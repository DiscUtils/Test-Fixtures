# fat-val-16-plain

**Facts** (generated from the build log and the tally): a 16 MiB image.

A FAT16 volume of 16 MiB in use, as mkfs.fat and Linux make it. What a careless reader does with it: reads the 32-bit number of sectors only; no reader needs the field: one that takes something from it, or refuses the volume for it, is wrong; the common form: every reader of FAT has to get it, and one that does not reads nothing here.
