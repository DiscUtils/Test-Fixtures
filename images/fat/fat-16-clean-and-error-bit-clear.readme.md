# fat-16-clean-and-error-bit-clear

**Facts** (generated from the build log and the tally): a 16 MiB image.

FAT16: the state byte is 0x00, FAT[1] is 0x3FFF. What a careless reader does with it: takes the clean bit of FAT[1] for the dirty state too.
