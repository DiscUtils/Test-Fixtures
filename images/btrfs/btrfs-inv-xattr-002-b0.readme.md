# btrfs-inv-xattr-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-XATTR-002: xattr user.color of path /u data_len@25 u16 +100. The mistake it shows: Returns `blue` and 100 bytes of the items behind it as the value. Right: refused.

This does not hold here: The records of an XATTR_ITEM (30-byte header, name and value) fill the item exactly: none crosses its end. What a careless reader does with it: Returns `blue` and 100 bytes of the items behind it as the value. Right: refused.
