# partitions-mbr-inv-mbr-013-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: in an EBR the logical partition entry is in entry 1 and the link in entry 2. What a careless reader does with it: takes entry 1 as the data and entry 2 as the link by position: returns a partition at LBA 47104 (14336 sectors, type 0x05), follows the data entry to LBA 34816 (no 55 AA) and loses every logical partition, without an error.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
