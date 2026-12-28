# btrfs-inv-sb-002-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SB-002: super label@299 58 --stale super. The mistake it shows: Shows the label X that no checksum vouches for, or turns to the copy, and lists the files. Right: refused.

This does not hold here: The checksum in bytes 0-31 of the super block is the checksum, of the type in csum_type, over bytes 32-4095. What a careless reader does with it: Shows the label X that no checksum vouches for, or turns to the copy, and lists the files. Right: refused.
