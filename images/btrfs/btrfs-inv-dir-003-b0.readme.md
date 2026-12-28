# btrfs-inv-dir-003-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-DIR-003: the DIR_INDEX item of the 255-byte name in /d gets a name of 256 bytes, its length field says 256, and the item grows by one byte. The mistake it shows: Keeps the length in one byte and lists an entry without a name. The item is as long as the name says, so a test of the item's end does not find it. Right: refused.

This does not hold here: The name of a directory entry is at most 255 bytes (name_len <= 255). What a careless reader does with it: Lists a name of 256 bytes, or keeps the length in one byte and lists an empty one. The item is as long as the name says, so a test of the item's end does not find it. Right: refused.
