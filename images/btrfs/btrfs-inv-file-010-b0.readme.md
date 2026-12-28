# btrfs-inv-file-010-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: For a file extent item with disk_bytenr not 0, offset plus num_bytes is at most disk_num_bytes when uncompressed (BTRFS-FILE-012: ram_bytes may be smaller) and at most ram_bytes when compressed. What a careless reader does with it: Reads on past a buffer that is as long as the extent. Linux reads what the addresses say: p is 4096 bytes off, and its last sector there is the first one of x.
