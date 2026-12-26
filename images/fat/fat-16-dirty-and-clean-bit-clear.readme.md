# fat-16-dirty-and-clean-bit-clear

**Facts** (generated from the build log and the tally): a 16 MiB image.

FAT16: the state byte is 0x01, FAT[1] is 0x7FFF. What a careless reader does with it: never says that a volume was left dirty.
