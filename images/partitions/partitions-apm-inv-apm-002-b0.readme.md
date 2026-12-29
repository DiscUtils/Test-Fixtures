# partitions-apm-inv-apm-002-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: every map entry within the count holds the same pmMapBlkCnt as the first entry. What a careless reader does with it: a reader that takes the loop bound from each entry in turn returns only 1: LBA 1, 63 and 2: LBA 64, 16384.

The right list was read from this disk by Linux and by libblkid, grub, sleuthkit, disktype, file.
