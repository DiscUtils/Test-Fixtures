# partitions-mbr-inv-mbr-003-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: a logical partition ends inside its extended partition and on the disk. What a careless reader does with it: silently cuts partition 7 to the disk end (LBA 65536, 65536 sectors) or to the extended end, drops it, or ends the walk there.

Linux: cuts /7 to the disk. Linux cuts a partition at the end of the disk, with a line in its log only. The right list was read from this disk by libfdisk, grub, 7zip, sleuthkit, disktype.
