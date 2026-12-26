# fat-32-entry-1-high-bits

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT[1] of FAT32 has its high four bits set, as mformat leaves it. What a careless reader does with it: compares all 32 bits of FAT[1] with 0x0FFFFFFF, and says dirty when they differ.
