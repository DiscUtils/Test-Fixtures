# exfat-inv-bitmap-005-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: The FAT chain of the Allocation Bitmap reaches its end mark no earlier than the cluster that covers DataLength. What a careless reader does with it: loads the bitmap along its FAT chain, meets the end mark before DataLength is covered and refuses the whole volume.
