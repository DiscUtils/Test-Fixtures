# partitions-apm-above-1t

**Facts** (generated from the build log and the tally): a 1100 GiB image.

A partition whose start or length in bytes exceeds 32 bits (block number times block size beyond 4 GiB, or block numbers with the top bit set). What a careless reader does with it: computes in 32 bits or signed: on this image data2's byte start 1099511660544 truncates to 32768 (data1's first byte, so it returns 0x11 bytes) and its length 4295000064 to 32768 bytes (64 sectors); a signed block number makes start 2147483712 negative.

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.
