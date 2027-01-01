# partitions-val-gpt-003

**Facts** (generated from the build log and the tally): a 64 MiB image.

A protective MBR whose 0xEE size_in_lba is 0xFFFFFFFF on a small disk. What a careless reader does with it: requires the 0xEE entry to span exactly the disk and rejects the table: returns no partitions. A size smaller than the disk is in the image of PARTITIONS-VAL-GPT-008, a larger one in that of PARTITIONS-DMG-GPT-038. Programs agree that the size does not stop GPT recognition.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
