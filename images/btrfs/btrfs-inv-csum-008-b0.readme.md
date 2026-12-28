# btrfs-inv-csum-008-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CSUM-008: super flags@56 u64 +0x8000000000. The mistake it shows: Gate. Ignores that a change of the checksums is under way and lists the files. Right: refused.

This does not hold here: The super block flags hold neither CHANGING_DATA_CSUM nor CHANGING_META_CSUM. What a careless reader does with it: Gate. Ignores that a change of the checksums is under way and lists the files. Right: refused.
