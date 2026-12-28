# btrfs-inv-file-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: An inline extent holds at most one sector: uncompressed, ram_bytes is below the sector size (at most 4095 at 4 KiB); compressed, ram_bytes is at most the sector size. What a careless reader does with it: Returns the 4097 bytes that the item holds, or overruns a buffer of one sector. Right: Linux takes one sector from it, and the byte behind it is 0.
