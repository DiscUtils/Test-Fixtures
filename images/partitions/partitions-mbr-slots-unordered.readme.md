# partitions-mbr-slots-unordered

**Facts** (generated from the build log and the tally): a 64 MiB image.

Entries whose slot order differs from disk order (slot 1 holds the partition with the higher start). What a careless reader does with it: sorts the entries by start before numbering: on this image it returns number 1 = LBA 2048, 16384 sectors, type 0x83, and number 2 = LBA 40960, 8192 sectors, type 0x07, each swapped. MBR entries 1 and 2: 00 8c 0b 02 07 0f 0c 03 00 a0 00 00 00 20 00 00; 00 20 21 00 83 25 24 01 00 08 00 00 00 40 00 00. sfdisk gives each script line the first unused slot, so the line order is the slot order (traces/sfdisk.md:38).

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, sleuthkit, disktype.
