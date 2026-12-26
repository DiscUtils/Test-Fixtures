# fat-inv-state-001-b0

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT[1] has the clean bit cleared in the first FAT copy and set in the second. What a careless reader does with it: takes the clean bit of FAT[1] for the dirty state too.
