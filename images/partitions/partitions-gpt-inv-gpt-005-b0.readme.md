# partitions-gpt-inv-gpt-005-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: myLBA of a GPT header is the LBA the header lies at. What a careless reader does with it: does not compare MyLBA with the LBA read: returns partition 2 at LBA 45056 with 4096 sectors.

The right list was read from this disk by Linux (with `gpt` on its command line) and by libblkid, libfdisk, parted.
