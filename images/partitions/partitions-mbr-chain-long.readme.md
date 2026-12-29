# partitions-mbr-chain-long

**Facts** (generated from the build log and the tally): a 128 MiB image.

A long chain of more than 100 logical partitions (104 here; more than a small fixed table or a fixed EBR count holds; ms-disks allows 128; sfdisk stops at 60 partitions, so built by field edit). What a careless reader does with it: caps the chain at a fixed count such as 60 partitions, 64, or 100 EBRs: the list is cut short. Linux's loop count of 100 resets at every data partition and its number limit is 256 (traces/linux-partitions.md:174-181), so all 104 are listed. libfdisk cuts at 60 partitions, parted numbers up to 64, gptfdisk has 128 slots in all (traces/other-readers.md, long chain).

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype.
