# btrfs-inv-csum-005-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CSUM-005: root block of tree 7 moved entries@16318 from root block of tree 7 @16320:64 header of (-10, 128, *) of tree 7 offset@17 u32 -2 header of (-10, 128, *) of tree 7 size@21 u32 +2. The mistake it shows: Rounds the number of entries and reads on. Right: the leaf is refused, and with this root the volume.

This does not hold here: The size of a checksum item is a multiple of the checksum width (4, 8 or 32 bytes by csum_type). What a careless reader does with it: Rounds the number of entries and reads on. Right: the leaf is refused, and with this root the volume.
