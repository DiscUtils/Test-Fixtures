# partitions-gpt-one-sector

**Facts** (generated from the build log and the tally): a 64 MiB image.

A partition of one sector: StartingLBA equals EndingLBA. What a careless reader does with it: treats end <= start as empty or invalid: leaves partition 2 out, or returns it with length 0; here the right answer is length 1 sector with 512 bytes of 0x22, and the sector behind it holds 0x5A, so a length of 0 or 2 shows. The partition is the blocks StartingLBA to EndingLBA inclusive (uefi-spec:uefi-2.11.txt:12790). linux lists it (size 1 sector).

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
