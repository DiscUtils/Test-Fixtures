# btrfs-inv-inode-001-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-INODE-001: inode of path /f flags@64 u64 0x1000. The mistake it shows: Does not know the flag and returns the bytes of f all the same. A gate. Right: refused.

This does not hold here: The lower 32 bits of the inode item flags hold no bit outside BTRFS_INODE_FLAG_MASK (0x80000FFF). What a careless reader does with it: Does not know the flag and returns the bytes of f all the same. A gate. Right: refused.
