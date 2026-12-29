# partitions-gpt-entry-1024

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-GPT-029: partitions:gpt.entry_size>128. The mistake it shows: Steps through the array by 128 instead of SizeOfPartitionEntry: reads padding as entries. On this image it takes array byte 128 as an unused entry and reports the second partition as number 3 (256) or 9 (1024) instead of 2; or it demands 128 and returns nothing, as linux does.

SizeOfPartitionEntry 256 (also a larger 128 x 2^n, e.g. 512 or more than a sector), the bytes past offset 128 of each entry zero, several used entries that far apart; linux refuses it. What a careless reader does with it: steps through the array by 128 instead of SizeOfPartitionEntry: reads padding as entries. On this image it takes array byte 128 as an unused entry and reports the second partition as number 3 (256) or 9 (1024) instead of 2; or it demands 128 and returns nothing, as linux does.

Linux: refuses the table. Linux takes entries of 128 bytes only; the specification allows 128 x 2^n. The right list was read from this disk by libfdisk, parted, grub, 7zip, disktype.
