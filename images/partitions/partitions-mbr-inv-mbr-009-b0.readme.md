# partitions-mbr-inv-mbr-009-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: an extended entry of the MBR starts after LBA 0. What a careless reader does with it: reads the MBR as an EBR and returns LBA 2048 and 20480 again as 5, 6 and on, for ever or up to a number limit.

Linux: the partitions of the MBR again and again. Linux reads the MBR as a boot record of the chain until it has no more numbers. The right list was read from this disk by libblkid, libfdisk, grub, disktype.
