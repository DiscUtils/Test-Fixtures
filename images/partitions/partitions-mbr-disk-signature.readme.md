# partitions-mbr-disk-signature

**Facts** (generated from the build log and the tally): a 64 MiB image.

The disk signature at byte 440, non-zero with four different bytes. What a careless reader does with it: reads the signature from another offset or big-endian: on this image bytes 440-443 are d4 c3 b2 a1, the disk signature is 0xa1b2c3d4, a big-endian reader reports 0xd4c3b2a1, and a reader at byte 442 gets bytes b2 a1 00 00.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
