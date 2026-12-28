# btrfs-inv-file-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-FILE-002: extent at 0 of path /s ram_bytes@8 u64 +100 inode of path /s size@16 u64 +100 inode of path /s nbytes@24 u64 +100. The mistake it shows: Copies ram_bytes from the item, 100 bytes past its end, and returns another item's bytes in s. Right: refused.

This does not hold here: In an uncompressed inline extent ram_bytes equals the item size less 21. What a careless reader does with it: Copies ram_bytes from the item and goes 100 bytes past its end into another item. Right: refused.
