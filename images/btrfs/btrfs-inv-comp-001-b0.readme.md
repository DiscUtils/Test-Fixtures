# btrfs-inv-comp-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-COMP-001: extent at 0 of path /g compression@16 u8 4. The mistake it shows: Takes an algorithm that it does not know for none and returns the stream. Right: the item is refused, and with its leaf the volume.

This does not hold here: The compression byte of every EXTENT_DATA item is 0 (none), 1 (zlib), 2 (LZO) or 3 (zstd). What a careless reader does with it: Takes an algorithm that it does not know for none and returns the stream. Right: the item is refused, and with its leaf the volume.
