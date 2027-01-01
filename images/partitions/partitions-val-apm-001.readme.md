# partitions-val-apm-001

**Facts** (generated from the build log and the tally): a 64 MiB image.

A plain map (as pdisk or parted write it): driver descriptor record 'ER' with 512-byte blocks, map at block 1 with several entries (entry 1 the map itself, data partitions of different type and size), all fields big-endian. What a careless reader does with it: reads start and block count little-endian, or numbers from 0 or leaves out the map's own entry: returns wrong starts and lengths, or numbers one less than the entry's place. On this image data1's start 00 00 00 40 read little-endian is 0x40000000, past the disk, and the count of 4 reads as 0x04000000; leaving out the map gives data1 number 1 instead of 2. Linux reads the map only with CONFIG_MAC_PARTITION.

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.
