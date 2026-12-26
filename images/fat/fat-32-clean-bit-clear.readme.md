# fat-32-clean-bit-clear

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32: the state byte is 0x00, FAT[1] is 0x07FFFFFF. What a careless reader does with it: takes the clean bit of FAT[1] for the dirty state too.
