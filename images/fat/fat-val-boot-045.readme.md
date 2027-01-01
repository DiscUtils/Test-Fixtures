# fat-val-boot-045

**Facts** (generated from the build log and the tally): a 16 MiB image.

FAT16: the state byte is 0x00, FAT[1] is 0x7FFF. What a careless reader does with it: refuses a volume whose clean bit in FAT[1] is 0.
