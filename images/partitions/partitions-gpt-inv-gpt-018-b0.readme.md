# partitions-gpt-inv-gpt-018-b0

**Facts** (generated from the build log and the tally): a 67091968 bytes image.

This does not hold here: alternateLBA of the primary header is an LBA of the disk. What a careless reader does with it: fails with a read error on the missing backup (or rejects the primary because AlternateLBA is off the disk): returns no partitions.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, grub, 7zip, sleuthkit, disktype.
