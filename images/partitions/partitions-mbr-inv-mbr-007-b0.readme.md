# partitions-mbr-inv-mbr-007-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: an EBR holds at most one entry of an extended type with a non-zero size. What a careless reader does with it: follows every link (parted) and returns LBA 65536 twice, or follows the last one and loses LBA 49152.

The right list was read from this disk by Linux and by libblkid, libfdisk, grub, sleuthkit.
