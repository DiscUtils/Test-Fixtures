# partitions-mbr-extended-85

**Facts** (generated from the build log and the tally): a 64 MiB image.

An extended partition of type 0x85 (Linux extended) with logical partitions. What a careless reader does with it: recognises only the types 0x05 and 0x0F: returns a partition of type 0x85 and none of the logical partitions. 0x85 is extended by agreement of programs (libfdisk, parted, gptfdisk, grub, Apple; Linux too); the defining source is silent; edk2 lists it as an ordinary partition and freebsd does not take it as an outer extended type. Links are typed 0x05.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, sleuthkit, disktype.
