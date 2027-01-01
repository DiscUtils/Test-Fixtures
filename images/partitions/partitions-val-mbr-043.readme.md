# partitions-val-mbr-043

**Facts** (generated from the build log and the tally): a 64 MiB image.

An empty extended partition whose first sector is filled with 0xF6, without the signature 55 AA, as PartitionMagic leaves it. What a careless reader does with it: refuses the whole table because the extended partition has no boot record, or reads the fill as entries and lists partitions of type 0xF6.

The right list was read from this disk by Linux, libblkid, parted, grub, sleuthkit, disktype. libfdisk, 7zip list something else.
