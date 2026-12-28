# btrfs-inv-chunk-005-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-005: chunk of data length@0 u64 0. The mistake it shows: Takes the chunk of the next lower start and never looks at its length: big reads as if nothing were wrong. Right: refused.

This does not hold here: A chunk item's length is not 0, is a multiple of the sector size and is below 4294967295 * 65536, and the chunk's logical start (the key offset) is a multiple of the sector size and its sum with length does not overflow 64 bits. What a careless reader does with it: Takes the chunk of the next lower start and never looks at its length: big reads as if nothing were wrong. Right: refused.
