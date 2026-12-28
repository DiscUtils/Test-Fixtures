# btrfs-inv-chunk-004-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-004: chunk of data stripe_len@16 u64 32768. The mistake it shows: Changes the device every 32 KiB as the field says: big has bytes of other offsets. Right: refused.

This does not hold here: A chunk item's stripe_len is 65536. What a careless reader does with it: Changes the device every 32 KiB as the field says: big has bytes of other offsets. Right: refused.
