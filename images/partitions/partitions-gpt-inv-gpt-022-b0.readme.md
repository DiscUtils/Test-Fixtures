# partitions-gpt-inv-gpt-022-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: endingLBA of a used GPT partition entry is at or above its StartingLBA. What a careless reader does with it: leaves the entry out without an error. The length that a reader computes from the two numbers is not compared.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, grub, 7zip, sleuthkit, disktype.
