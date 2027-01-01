# btrfs-chk-super-013

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-CHK-SUPER-013: super csum@0 flip --stale super. The mistake it shows: Fails with a fault of its own, or opens an empty volume, instead of refusing it or reading it whole.

This does not hold here: The checksum in bytes 0-31 of the super block is the checksum, of the type in csum_type, over bytes 32-4095. What a careless reader does with it: Opens an empty volume or crashes. Right: refused, or every file as written.
