# partitions-gpt-inv-gpt-006-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: partitionEntryArrayCRC32 of a GPT header matches the CRC-32 of its NumberOfPartitionEntries * SizeOfPartitionEntry bytes of entry array. What a careless reader does with it: does not check the array CRC and returns partition 2 at LBA 45056 with 4096 sectors, or checks it without falling back and returns no partitions.

The right list was read from this disk by Linux (with `gpt` on its command line) and by libblkid, libfdisk, gptfdisk, parted.
