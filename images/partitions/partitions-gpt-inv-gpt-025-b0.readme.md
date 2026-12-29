# partitions-gpt-inv-gpt-025-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: no two used GPT partition entries have a sector in common. What a careless reader does with it: silently drops one or both entries (returns only 1: LBA 2048, 16384), or moves the start of entry 2 to LBA 18432.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, grub, 7zip, sleuthkit, disktype.
