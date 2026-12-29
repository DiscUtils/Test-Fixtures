# partitions-mbr-inv-mbr-015-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: every used entry of the MBR that is neither an extended one (PARTITIONS-INV-MBR-010) nor a 0xEE one (the GPT areas) lies wholly on the disk: start_sect + nr_sects is not larger than the disk's sector count. What a careless reader does with it: element 0: returns 4: LBA 126976, 4096 (clipped to the disk end) with no error for the entry; element 1: leaves 4 out with no error.

Linux: cuts /4 to the disk. Linux cuts a partition at the end of the disk, with a line in its log only. The right list was read from this disk by libblkid, libfdisk, grub, 7zip, sleuthkit, disktype.
