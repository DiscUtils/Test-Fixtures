# btrfs-inv-subvol-003-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SUBVOL-003: (5, 156, 256) of the root tree name_len@16 u16 200. The mistake it shows: Reads the name past the item and shows the subvolume under 200 bytes of the leaf. Right: refused.

This does not hold here: In a ROOT_REF or ROOT_BACKREF item name_len is 1 to 255 and equals the item size minus 18. What a careless reader does with it: Reads the name past the item and shows the subvolume under 200 bytes of the leaf. Right: refused.
