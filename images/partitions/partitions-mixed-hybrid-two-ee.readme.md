# partitions-mixed-hybrid-two-ee

**Facts** (generated from the build log and the tally): a 64 MiB image.

A hybrid MBR with two 0xEE entries (slot 1 from LBA 1, and slot 4 over the largest free area, as gdisk's hybrid menu writes) read as GPT. What a careless reader does with it: a reader told GPT that gives up on a second 0xEE entry (Apple's scan does), or keeps the last 0xEE entry and requires it to start at LBA 1 (here slot 4 starts at 18432), finds no GPT and returns no partitions for a sound disk; one that takes the real entry to mean an MBR disk returns only (2048, 16384). PARTITIONS-MIXED-001 and -002 hold one 0xEE entry each, so neither catches the first two.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
