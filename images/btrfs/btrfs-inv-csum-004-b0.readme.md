# btrfs-inv-csum-004-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CSUM-004: header of sum at 786432 of path /part.bin key.offset@9 u64 -520192. The mistake it shows: Takes the entry of whichever item its search ends at: false errors, or data that nothing vouches for. Right: the leaf is refused, and with this root the volume.

This does not hold here: The sector ranges of the checksum items do not overlap: each item's key offset plus its number of entries times sectorsize is at most the key offset of the next item. What a careless reader does with it: Takes the entry of whichever item its search ends at: false errors, or data that nothing vouches for. Right: the leaf is refused, and with this root the volume.
