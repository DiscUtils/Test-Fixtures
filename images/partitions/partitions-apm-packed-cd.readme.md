# partitions-apm-packed-cd

**Facts** (generated from the build log and the tally): a 64 MiB image.

Old-style map on a CD (Apple CD masters): driver descriptor block size 2048 but map entries packed every 512 bytes ('PM' at byte 512), start and length counted in 512-byte blocks, except for a driver entry at a place divisible by 4, counted in 2048-byte blocks (Apple's IOKit detects this). What a careless reader does with it: (a) Spaces entries and scales starts by the recorded block size: on this image reads at byte 2048, which is the 4th packed entry (the driver), and reports one partition, number 1, first LBA 24640 (6160*4), length 1024 (256*4); the others are missing.

Linux: shows the driver's entry alone, as /1. Linux steps through the map by the recorded block size and does not know the packed form of a disc. Partly confirmed: each entry is confirmed by some program, and no program that was run gives the whole list: sleuthkit, disktype and file give the entries 1, 2, 3 and 5 as expected and count the driver's in the wrong unit; Linux and grub give the driver's place as expected and miss the others.
