# btrfs-inv-file-007-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-FILE-007: extent at 0 of path /f offset@37 u64 10. The mistake it shows: Adds the offset as it is and returns f from its tenth byte on. Right: refused.

This does not hold here: ram_bytes, disk_bytenr, disk_num_bytes, offset and num_bytes of a regular or preallocated file extent item are each a multiple of the sector size. What a careless reader does with it: Adds the offset as it is and returns f from its tenth byte on. Right: refused.
