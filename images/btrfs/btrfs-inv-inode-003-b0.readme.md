# btrfs-inv-inode-003-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-INODE-003: inode of path /link mode@52 u32 511. The mistake it shows: Takes a mode without a kind for a file's, and shows the link as a file whose data is its target. Right: refused.

This does not hold here: An inode mode is one of the seven S_IF* file types combined with permission bits 07777: no other S_IFMT value and no bit above 0177777. What a careless reader does with it: Takes a mode without a kind for a file's. Right: refused.
