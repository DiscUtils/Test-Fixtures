# btrfs-inv-csum-006-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CSUM-006: header of (-10, 128, *) of tree 7 key.offset@9 u64 +512. The mistake it shows: Counts the entries from a start inside a sector: each sector is held against its neighbour's checksum. Right: the leaf is refused, and with this root the volume.

This does not hold here: The key offset of a checksum item, the logical address of its first sector, is a multiple of the sector size. What a careless reader does with it: Counts the entries from a start inside a sector: each sector is held against its neighbour's checksum. Right: the leaf is refused, and with this root the volume.
