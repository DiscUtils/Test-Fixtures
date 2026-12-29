# partitions-gpt-ee-size-all

**Facts** (generated from the build log and the tally): a 64 MiB image.

A protective MBR whose 0xEE size_in_lba is 0xFFFFFFFF on a small disk. What a careless reader does with it: requires the 0xEE entry to span exactly the disk and rejects the table: returns no partitions. A size smaller than the disk is in the image of PARTITIONS-GPT-009, a larger one in that of PARTITIONS-INV-GPT-018. Programs agree that the size does not stop GPT recognition.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
