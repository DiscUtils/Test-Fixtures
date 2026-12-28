# btrfs-inv-file-011-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-FILE-011: inode of path /s size@16 u64 10000 header of (258, 108, 0) of tree 5 offset@9 u64 4096. The mistake it shows: Lays the inline bytes at the key's offset: zeros, then 100 bytes at 4096. Right: refused.

This does not hold here: An inline file extent item has key offset 0. What a careless reader does with it: Lays the inline bytes at the key's offset: zeros, then 100 bytes at 4096. Right: refused.
