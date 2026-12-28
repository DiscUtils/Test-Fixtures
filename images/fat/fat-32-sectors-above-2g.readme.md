# fat-32-sectors-above-2g

**Facts** (generated from the build log and the tally): a 1200 GiB image.

FAT32 of more than 2^31 sectors. What a careless reader does with it: reads the number of sectors as a signed number; takes a sector number for a signed 32-bit number and reads nothing behind sector 2^31; loads the first 64 MiB of a FAT and takes every entry behind them for 0.
