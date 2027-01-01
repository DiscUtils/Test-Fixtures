# partitions-dmg-mbr-034

**Facts** (generated from the build log and the tally): a 64 MiB image.

A disk of 96 MiB was copied to one of 64 MiB. The MBR is as it was, and its entry 4 names a partition that lay wholly behind the end of the smaller disk. What a careless reader does with it: leaves partition 4 out with no error, so its user does not learn that a partition is lost.

The list as written, partition 4 included, was read from this disk by libblkid, libfdisk, grub, 7zip, sleuthkit and disktype. Linux leaves partition 4 out, with a line in its log only; parted refuses the table.
