# btrfs-chk-extent-017

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-CHK-EXTENT-017: extent at 0 of path /r type@20 u8 3. The mistake it shows: Takes a type that it does not know for a regular extent, and returns what a removed file left where r was never written. Right: refused.

This does not hold here: The type byte of a file extent item is 0 (inline), 1 (regular) or 2 (preallocated). What a careless reader does with it: Takes every type but inline for a regular extent and returns the data. Right: refused.
