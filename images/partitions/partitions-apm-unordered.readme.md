# partitions-apm-unordered

**Facts** (generated from the build log and the tally): a 64 MiB image.

Entries listed in an order different from the order of the partitions on disk. What a careless reader does with it: numbers partitions by start block instead of place in the map: numbers, names and bytes swapped between partitions. On this image it gives number 2 to data1 (start 64, 8 MiB, 0x11); number 2 is data2 (4 MiB, 0x22). Linux numbers by place. Linux reads the map only with CONFIG_MAC_PARTITION.

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.
