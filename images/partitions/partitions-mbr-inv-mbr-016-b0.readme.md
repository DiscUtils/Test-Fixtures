# partitions-mbr-inv-mbr-016-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: no two used entries of the MBR, the extended one included and 0xEE ones aside (the GPT areas), share a sector, except that an entry starting at LBA 0 may contain others (PARTITIONS-MBR-037, isohybrid images). What a careless reader does with it: drops partition 2 or trims it to start at LBA 18432, or returns only partition 1 (and the logicals).

The right list was read from this disk by Linux and by libblkid, libfdisk, grub, sleuthkit, disktype.
