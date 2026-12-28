# btrfs-inv-chunk-011-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-011: array entry 0 key type@8 u8 216. The mistake it shows: Takes every entry for a chunk without a look at its key and lists the files. Right: refused.

This does not hold here: Every system chunk array entry has a key of type CHUNK_ITEM (228) and a chunk whose type has the SYSTEM bit. What a careless reader does with it: Takes every entry for a chunk without a look at its key and lists the files. Right: refused.
