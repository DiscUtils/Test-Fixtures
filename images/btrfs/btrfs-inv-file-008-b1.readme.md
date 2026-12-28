# btrfs-inv-file-008-b1

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-FILE-008: extent at 65536 of path /m num_bytes@45 u64 0xFFFFFFFFFFFFF000 extent at 65536 of path /m ram_bytes@8 u64 0xFFFFFFFFFFFFF000. The mistake it shows: Adds the length to the key without looking for an overflow, so that the end lies before the item: a test for overlap passes, and the position goes back without end. Right: refused.

This does not hold here: The EXTENT_DATA items of one inode do not overlap: key offset plus num_bytes (inline: ram_bytes rounded up to the sector size) is at most the key offset of the next item, and the sum does not overflow 64 bits. What a careless reader does with it: Adds the length to the key without looking for an overflow, so that the end lies before the item: a test for overlap passes, and the position goes back without end. Right: refused.
