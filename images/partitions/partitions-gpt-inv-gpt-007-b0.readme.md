# partitions-gpt-inv-gpt-007-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: the entry array named by PartitionEntryLBA lies within the disk. What a careless reader does with it: lets the failed read end the scan, or goes on with an unfilled buffer: raises an error or returns no partitions.

The right list was read from this disk by Linux (with `gpt` on its command line) and by libblkid, libfdisk, parted, sleuthkit.
