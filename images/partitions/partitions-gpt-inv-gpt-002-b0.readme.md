# partitions-gpt-inv-gpt-002-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: headerSize of a GPT header is at least 92 and at most the logical block size. What a careless reader does with it: checksums HeaderSize (4294967295) bytes from a 512-byte buffer without a bound: reads past it, crashes, hangs or raises an error, and returns no partitions instead of 1 (LBA 2048, 16384 sectors) and 2 (LBA 40960, 8192 sectors).

The right list was read from this disk by Linux (with `gpt` on its command line) and by libblkid, libfdisk, gptfdisk, parted, grub, sleuthkit, disktype.
