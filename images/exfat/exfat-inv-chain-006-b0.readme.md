# exfat-inv-chain-006-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: No cluster of a FAT chain (NoFatChain clear) has FFFFFFF7h as its FAT entry. What a careless reader does with it: treats every value from FFFFFFF7h up as the end of the chain (FAT habit) and returns /a.bin cut to 4096 bytes with no error.
