# partitions-gpt-inv-gpt-027-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-INV-GPT-027: 1+80=80000002 131071+80=80000002 --header-crc both. The mistake it shows: Multiplies count by size in 32 bits, gets 16384, finds the array CRC matching and returns 1: LBA 2048, 16384; 2: LBA 40960, 8192 as from a sound table (and may then loop over 33554560 entries in a 16384-byte buffer).

This does not hold here: the entry array of a GPT header, NumberOfPartitionEntries * SizeOfPartitionEntry bytes computed without truncation, ends before FirstUsableLBA (primary) or before the backup header (backup). What a careless reader does with it: multiplies count by size in 32 bits, gets 16384, finds the array CRC matching and returns 1: LBA 2048, 16384; 2: LBA 40960, 8192 as from a sound table (and may then loop over 33554560 entries in a 16384-byte buffer).

Linux and libblkid, parted, sleuthkit find no such table on this disk, as expected.
