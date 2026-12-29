# partitions-mbr-inv-mbr-008-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: the MBR holds at most one entry of an extended type with a non-zero size. What a careless reader does with it: reads the first chain only and drops the logical partition at LBA 127040 without an error.

The right list was read from this disk by Linux and by libblkid, disktype.
