# partitions-gpt-array-9-entries

**Facts** (generated from the build log and the tally): a 64 MiB image.

An entry array that does not fill whole sectors (9 entries of 128 bytes): the array CRC covers exactly NumberOfPartitionEntries * SizeOfPartitionEntry bytes. What a careless reader does with it: checksums 16384 bytes, 128 entries, whole sectors or only the used entries: rejects both sound copies and returns no partitions. With 9 entries a whole-sector, 16384-byte or 128-entry checksum differs from the stored CRC; other counts are in PARTITIONS-GPT-027 and PARTITIONS-GPT-028. Linux accepts any count (efi.c:433); only entries 1..255 become partitions.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
