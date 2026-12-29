# partitions-mbr-slot-gap

**Facts** (generated from the build log and the tally): a 64 MiB image.

An unused slot between used ones (slot 2 all zeros, slots 1 and 3 used). What a careless reader does with it: stops at the first empty entry or numbers the used entries consecutively: on this image it returns only partition 1, or returns the partition at LBA 32768 as number 2. MBR entry 2 (byte 462) is 16 zero bytes, entry 3 (byte 478) is 00 0a 09 02 07 8c 0a 02 00 80 00 00 00 20 00 00. The number is the slot (rules.md section 7; agreed by programs, traces/other-readers-2.md:70).

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
