# partitions-gpt-inv-gpt-021-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-INV-GPT-021: 1+84=40000000 131071+84=40000000 --crc both. The mistake it shows: Takes 64 as the stride and returns 1: LBA 2048, 16384; 3: LBA 40960, 8192 (the second partition under the wrong number).

This does not hold here: sizeOfPartitionEntry of a GPT header is 128 x 2^n bytes, n zero or more. What a careless reader does with it: takes 64 as the stride and returns 1: LBA 2048, 16384; 3: LBA 40960, 8192 (the second partition under the wrong number).

Linux and libblkid, gptfdisk, parted, sleuthkit find no such table on this disk, as expected.
