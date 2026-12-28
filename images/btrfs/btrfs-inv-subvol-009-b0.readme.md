# btrfs-inv-subvol-009-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SUBVOL-009: root item of tree 256 flags@208 u64 2. The mistake it shows: Does not know the flag and shows s as a common subvolume. A gate. Right: refused.

This does not hold here: The flags field of a ROOT_ITEM has no bit set other than bit 0 (read-only) and bit 48 (DEAD). What a careless reader does with it: Does not know the flag and shows s as a common subvolume. A gate. Right: refused.
