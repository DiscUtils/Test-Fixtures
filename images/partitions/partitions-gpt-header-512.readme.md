# partitions-gpt-header-512

**Facts** (generated from the build log and the tally): a 64 MiB image.

HeaderSize larger than 92 (e.g. 96 or the whole sector), the extra bytes zero, HeaderCRC32 covering HeaderSize bytes. What a careless reader does with it: computes the header CRC over a fixed 92 bytes (or demands HeaderSize 92) and rejects sound headers: returns no partitions. Programs agree that 92 to the logical block size is valid and the CRC covers HeaderSize bytes; grub does not read the field. No traced writer writes HeaderSize other than 92.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
