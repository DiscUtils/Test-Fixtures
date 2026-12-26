# fat-32-dirty-and-clean-bit-clear

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32: the state byte is 0x01, FAT[1] is 0x07FFFFFF. What a careless reader does with it: never says that a volume was left dirty.
