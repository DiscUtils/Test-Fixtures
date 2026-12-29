# partitions-mbr-extended-empty

**Facts** (generated from the build log and the tally): a 64 MiB image.

An extended partition with no logical partitions: its first EBR has the 55AA signature and four empty entries. What a careless reader does with it: returns a zero-length partition 5 or fails on the empty EBR, instead of only the primary partitions. sfdisk writes an empty signed EBR at the extended start; the filler elsewhere in the extended partition stays. No logicals is agreed by programs; the defining source is silent. The other extended types give the same EBR.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, sleuthkit, disktype.
