# partitions-val-gpt-031

**Facts** (generated from the build log and the tally): a 64 MiB image.

A disk with a whole GPT that a program which knows the MBR alone partitioned again: LBA 0 holds one ordinary entry and no 0xEE entry. The MBR is the table, and the GPT is left from before. What a careless reader does with it: finds "EFI PART" at LBA 1 and lists the two old partitions.

The one partition of the MBR was read from this disk by Linux, libblkid, libfdisk, parted, grub, sleuthkit and disktype. 7zip, and Linux with `gpt` on its command line, take the old GPT.
