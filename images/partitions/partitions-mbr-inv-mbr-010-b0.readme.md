# partitions-mbr-inv-mbr-010-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: the extended partition ends on the disk. What a careless reader does with it: drops the extended entry as out of range and returns only LBA 2048 and 20480, without an error.

The right list was read from this disk by Linux and by libblkid, libfdisk, grub, 7zip, sleuthkit, disktype.
