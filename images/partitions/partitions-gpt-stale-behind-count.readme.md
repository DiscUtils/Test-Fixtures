# partitions-gpt-stale-behind-count

**Facts** (generated from the build log and the tally): a 64 MiB image.

NumberOfPartitionEntries smaller than the reserved space holds (e.g. 4), with a stale non-zero entry in the reserved space after the last counted one; the array CRC covers only the counted entries. What a careless reader does with it: reads all 128 slots of the reserved area and lists a partition 5 (61440, 4096 sectors, 0x33) that the table does not have. The array is NumberOfPartitionEntries * SizeOfPartitionEntry bytes and the CRC covers that (uefi-spec:uefi-2.11.txt:12568-12569). linux reads and checksums only 4 * 128 bytes (efi.c:270, :433), so the stale entry is never seen.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
