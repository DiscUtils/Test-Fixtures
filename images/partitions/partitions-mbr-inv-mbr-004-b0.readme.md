# partitions-mbr-inv-mbr-004-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: the logical partition of an EBR starts after that EBR (relative start greater than 0). What a careless reader does with it: drops the partition without an error, or ends the walk in the first EBR: edk2 returns no logicals at all, Apple skips it and uses up its number.

The right list was read from this disk by Linux and by libfdisk, grub, disktype.
