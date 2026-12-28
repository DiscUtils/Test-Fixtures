# btrfs-inv-file-006-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-FILE-006: header of (259, 108, 131072) of tree 5 offset@9 u64 131082. The mistake it shows: Lays the second extent at the key's byte, 10 behind its place, and returns shifted data. Right: refused.

This does not hold here: The key offset of every EXTENT_DATA item is a multiple of the sector size. What a careless reader does with it: Lays the second extent at the key's byte, 10 behind its place, and returns shifted data. Right: refused.
