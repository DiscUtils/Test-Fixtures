# btrfs-inv-chunk-006-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-006: chunk of data type@24 u64 0x100000001. The mistake it shows: Gate. Ignores the type bit that it does not know and lists the files. Right: refused.

This does not hold here: A chunk item's type has no bit outside the block group type bits, the profile bits and REMAPPED. What a careless reader does with it: Gate. Ignores the type bit that it does not know and lists the files. Right: refused.
