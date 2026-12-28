# btrfs-inv-xattr-003-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-XATTR-003: name_len of the attribute user.nnn... of /n goes from 255 to 256 and data_len from 5 to 4, and the key has the hash of the longer name. The mistake it shows: Keeps the length in one byte and reads an empty name, or overruns a buffer of 255. Right: refused.

This does not hold here: An attribute name is at most 255 bytes (name_len <= 255). What a careless reader does with it: Keeps the length in one byte and reads an empty name, or overruns a buffer of 255. Right: refused.
