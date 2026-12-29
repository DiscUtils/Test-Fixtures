# partitions-mbr-links-0f-85

**Facts** (generated from the build log and the tally): a 64 MiB image.

An EBR chain whose link entries (entry 2 of an EBR) are typed 0x0F or 0x85 instead of 0x05. What a careless reader does with it: follows only links of type 0x05: returns partitions 1, 2 and 5 and loses 6 and 7 (a reader that also takes 0x0F loses only 7), or lists the link as a partition of type 0x0F or 0x85. A writer makes the 0x0F form: gptfdisk (fixparts, and gdisk's MBR conversion) writes each link with type 0x0F (basicmbr.cc:417); sfdisk and parted write 0x05.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, sleuthkit.
