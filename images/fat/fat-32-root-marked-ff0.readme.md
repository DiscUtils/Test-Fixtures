# fat-32-root-marked-ff0

**Facts** (generated from the build log and the tally): a 40 MiB image.

The root's FAT entry holds 0x0FFFFFF0, FreeDOS's bad mark. What a careless reader does with it: takes 0x0FFFFFF0 for the end of a chain.
