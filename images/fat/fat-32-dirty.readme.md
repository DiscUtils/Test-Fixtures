# fat-32-dirty

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32: the state byte is 0x01. What a careless reader does with it: refuses a volume whose state byte says that it was left dirty.
