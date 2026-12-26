# fat-32-active-1-dirty-in-0

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32 whose flags name the second FAT; FAT[1] says not clean in the first only. What a careless reader does with it: takes the clean bit of FAT[1] for the dirty state too.
