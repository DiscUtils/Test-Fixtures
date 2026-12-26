# fat-32-active-1-dirty-in-1

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32 whose flags name the second FAT; FAT[1] says not clean in the second only. What a careless reader does with it: Linux takes the state from the boot sector: a reader that takes it from the active FAT says dirty.
