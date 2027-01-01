# fat-val-boot-044

**Facts** (generated from the build log and the tally): a 16 MiB image.

FAT16: the state byte is 0x01. What a careless reader does with it: refuses a volume whose state byte says that it was left dirty.
