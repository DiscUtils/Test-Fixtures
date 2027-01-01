# fat-dmg-chain-025

**Facts** (generated from the build log and the tally): a 40 MiB image.

FAT32 with the flags 0x0001 and FATs that differ: Linux reads the first, whatever the flags say. What a careless reader does with it: reads the FAT copy that the low bits of the FAT32 flags name, also where bit 7 says that all copies are alike.
