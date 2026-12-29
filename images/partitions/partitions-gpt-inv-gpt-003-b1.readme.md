# partitions-gpt-inv-gpt-003-b1

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: the primary header at LBA 1 and its entry array are valid: a destroyed primary leaves the table to the backup, whose array is where the backup's PartitionEntryLBA says. What a careless reader does with it: reads only the primary (LBA 1 and its array): returns no partitions. On the second image one that falls back but computes the place of the backup array (LBA 131039, directly before the header: zeros) or reuses the primary's PartitionEntryLBA 2 (bytes 0xFF) also returns no partitions.

The right list was read from this disk by Linux (with `gpt` on its command line) and by libblkid, libfdisk, gptfdisk, parted, sleuthkit.
