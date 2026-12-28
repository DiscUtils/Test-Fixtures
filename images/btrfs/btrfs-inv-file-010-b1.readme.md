# btrfs-inv-file-010-b1

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: For a file extent item with disk_bytenr not 0, offset plus num_bytes is at most disk_num_bytes when uncompressed (BTRFS-FILE-012: ram_bytes may be smaller) and at most ram_bytes when compressed. What a careless reader does with it: Copies past the end of what the stream gives, foreign bytes of a buffer. Right: g from its second sector on, then zeros.
