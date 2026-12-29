# partitions-mbr-logical-boot

**Facts** (generated from the build log and the tally): a 64 MiB image.

A logical partition whose entry in its EBR has boot flag 0x80. What a careless reader does with it: a reader whose separate EBR code does not carry the boot flag over shows partition 6 of this image with boot flag 0x00 (not bootable) although its entry holds 0x80. EBRs at LBA 32768, 47104, 63488, as in MBR-001. Entry 1 of the 2nd EBR (byte 24117694): 80 0f 0d 03 0b d2 0f 03 00 08 00 00 00 30 00 00 (computed with CHS 255/63, not run). sfdisk (`bootable`) and fdisk write the flag on any partition number.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
