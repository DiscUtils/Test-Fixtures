# btrfs-inv-chunk-015-b0

**Facts** (generated from the build log and the tally): a 256 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-CHUNK-015: chunk of metadata length@0 u64 +8388608. The mistake it shows: Has two chunks for the addresses of the chunk tree and takes the one that it finds: the files, or garbage in place of a tree block. Right: refused.

This does not hold here: The logical ranges of two chunk items do not overlap. What a careless reader does with it: Has two chunks for the addresses of the chunk tree and takes the one that it finds: the files, or garbage in place of a tree block. Right: refused.
