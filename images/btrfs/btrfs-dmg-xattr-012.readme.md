# btrfs-dmg-xattr-012

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-DMG-XATTR-012: xattr user.€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€n of path /n name_len@27 u16 257 xattr user.€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€n of path /n data_len@25 u16 3 xattr user.€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€€n of path /n name@284 e282ac header of (258, 24, 0x72bade2) of tree 5 offset@9 u64 0x5f5f4cb2. The mistake it shows: Keeps the length of the name in one byte or its bytes in a buffer of 255, and returns a cut name or overruns.

This does not hold here: An attribute name is at most 255 bytes (name_len <= 255). What a careless reader does with it: Keeps the length in one byte and reads a name of one byte, or overruns a buffer of 255. Right: refused.
