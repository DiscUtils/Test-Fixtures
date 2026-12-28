# fat-inv-bpb-006-b2

**Facts** (generated from the build log and the tally): a 40 MiB image.

The FAT32 size is 2^31 too large: in 32 bits the data begins 1000 sectors behind its old place, where an old folder lies. What a careless reader does with it: counts the first data sector in 32 bits, so a FAT size of 2^31 sectors and more wraps away.
