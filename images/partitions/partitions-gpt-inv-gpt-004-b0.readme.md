# partitions-gpt-inv-gpt-004-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: headerCRC32 of a GPT header matches the CRC-32 of its first HeaderSize bytes, taken with the field zero. What a careless reader does with it: does not verify the header CRC: returns partition 2 at LBA 45056 with 4096 sectors.

The right list was read from this disk by Linux (with `gpt` on its command line) and by libblkid, libfdisk, gptfdisk, parted.
