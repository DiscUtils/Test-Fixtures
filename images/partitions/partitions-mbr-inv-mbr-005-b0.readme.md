# partitions-mbr-inv-mbr-005-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: the sector every link of an EBR chain names carries the signature 55 AA at bytes 510-511. What a careless reader does with it: parses the unsigned sector and returns 6: LBA 49152, 12288 and 7: LBA 65536, 20480 as if the chain were sound.

The right list was read from this disk by Linux and by libblkid, grub, sleuthkit, disktype.
