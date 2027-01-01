# btrfs-chk-inode-019

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-CHK-INODE-019: inode of path /link mode@52 u32 511. The mistake it shows: takes the mode without a kind for a regular file's, and returns the link's target as the data of a file.

This does not hold here: An inode mode is one of the seven S_IF* file types combined with permission bits 07777: no other S_IFMT value and no bit above 0177777. What a careless reader does with it: Takes a mode without a kind for a file's. Right: refused.
