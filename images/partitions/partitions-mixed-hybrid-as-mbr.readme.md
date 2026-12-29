# partitions-mixed-hybrid-as-mbr

**Facts** (generated from the build log and the tally): a 64 MiB image.

A hybrid MBR read as MBR: 0xEE in slot 1 and real entries in the later slots, which mirror only some of the GPT partitions, in another order than the GPT and with MBR types; one real entry differs from its GPT partition (start or length no longer in step) as after a later edit of the GPT. What a careless reader does with it: treats any 0xEE entry as meaning there is no MBR table (as linux msdos.c and libblkid do when they choose a table themselves) and returns nothing; or answers from the GPT: 1 (2048, 8192), 2 (40960, 8192), 3 (57344, 4096).

Linux: the partitions of the GPT. Linux cannot be told which table to read; it takes the GPT, and the answer is that of the MBR. The right list was read from this disk by libfdisk, sleuthkit, disktype.
