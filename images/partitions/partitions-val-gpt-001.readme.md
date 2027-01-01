# partitions-val-gpt-001

**Facts** (generated from the build log and the tally): a 64 MiB image.

A GPT disk with 4096-byte logical sectors: the primary header lies at byte 4096 (LBA 1) and every LBA in header and entries counts 4096-byte sectors. What a careless reader does with it: looks for the header at byte 512 or multiplies LBAs by 512: finds no table, or returns starts, lengths and bytes 8 times too small. On this image bytes 512-4095 hold no header, so the first finds nothing; the second returns byte 131072 length 1048576 and byte 2621440 length 524288.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, sleuthkit.
