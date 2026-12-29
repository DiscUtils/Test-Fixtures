# partitions-apm-inv-apm-005-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: every map entry's pmPyPartStart plus pmPartBlkCnt, in map blocks, is at most the number of blocks on the disk. What a careless reader does with it: silently cuts partition 4 to 106432 blocks, or drops it.

Linux: cuts /4 to the disk. Linux cuts a partition at the end of the disk, with a line in its log only. The right list was read from this disk by libblkid, grub, 7zip, sleuthkit, disktype, file.
