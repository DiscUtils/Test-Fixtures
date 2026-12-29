# partitions-gpt-inv-gpt-023-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: endingLBA of a used GPT partition entry is no later than the last LBA of the disk. What a careless reader does with it: silently returns only 1: LBA 2048, 16384, dropping the second partition (or cuts it to end at LBA 131071).

Linux: without /2. Linux leaves out an entry that ends past the disk, without a message. The right list was read from this disk by libfdisk, gptfdisk, grub, 7zip, sleuthkit, disktype.
