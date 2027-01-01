# btrfs-dmg-csum-014

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-DMG-CSUM-014: insert (-13, 248, 1) of the root tree super flags@56 u64 +0x8000000000 super copy 1 flags@56 u64 +0x8000000000. The mistake it shows: Takes the checksums that are there for those of the new type, and gives an error for every file.

This does not hold here: The super block flags hold neither CHANGING_DATA_CSUM nor CHANGING_META_CSUM. What a careless reader does with it: Takes the checksums for those of the new type and gives an error for every file. Right: refused, or every file as written.
