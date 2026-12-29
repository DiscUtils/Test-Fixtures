# partitions-mbr-inv-mbr-011-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: entries 3 and 4 of an EBR are all zeros. What a careless reader does with it: reads only entries 1 and 2 of each EBR: the partition at LBA 45056 is missing and LBA 49152 and 65536 get numbers 6 and 7 instead of 7 and 8.

The right list was read from this disk by Linux and by libblkid, grub, sleuthkit, disktype.
