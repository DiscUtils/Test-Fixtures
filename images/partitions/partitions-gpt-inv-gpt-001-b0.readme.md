# partitions-gpt-inv-gpt-001-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: LBA 0 of a GPT disk holds a protective MBR: signature 0xAA55 and an entry of type 0xEE. What a careless reader does with it: told to read GPT, it finds no 0xEE entry and returns the MBR's partition (1: LBA 20480, 12288 sectors).

The right list was read from this disk by Linux (with `gpt` on its command line) and by 7zip, sleuthkit, disktype.
