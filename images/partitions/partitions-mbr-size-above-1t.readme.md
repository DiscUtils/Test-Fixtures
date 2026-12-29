# partitions-mbr-size-above-1t

**Facts** (generated from the build log and the tally): a 1025 GiB image.

A partition whose start or size has the top bit set (2^31 sectors or more, beyond 1 TiB at 512 bytes). What a careless reader does with it: reads the field as a signed 32-bit number: partition 2 gets a negative length (0x80000800) and partition 3 a negative start (0x80008000), or one of them is dropped. Both top bits are in this image, so a reader that signs only one field still fails. linux-partitions, libfdisk, libblkid, gptfdisk and grub read unsigned (traces/other-readers-2.md:73-88). Hashing partition 2 reads 1 TiB of a sparse file.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
