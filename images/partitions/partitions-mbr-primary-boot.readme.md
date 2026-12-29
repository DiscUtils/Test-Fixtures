# partitions-mbr-primary-boot

**Facts** (generated from the build log and the tally): a 64 MiB image.

An ordinary MBR with primary partitions of different sizes and types filling slots from 1, one of them (not the first) with the boot flag 0x80, 512-byte sectors. What a careless reader does with it: reads an entry's fields at the wrong offset or byte order, or takes the boot flag from slot 1 only: on this image a big-endian reader puts partition 1 at sector 524288 with 4194304 sectors (both past the disk), and a slot-1 reader finds no active partition although slot 2 is.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
