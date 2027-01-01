# partitions-val-mbr-040

**Facts** (generated from the build log and the tally): a 64 MiB image.

In the chain of logical partitions the link stands in entry 1: in the first EBR ahead of the partition in entry 2, in the second alone, with entry 2 empty (the DR-DOS form). What a careless reader does with it: takes entry 1 for the partition and entry 2 for the link by their place: lists the link as a partition of type 0x05 and loses the logical partitions behind it.

The right list was read from this disk by Linux, libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
