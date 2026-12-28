# btrfs-inv-sb-005-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SB-005: super sectorsize@144 u32 6144. The mistake it shows: Tests the range alone, and looks up checksums and the ends of files by sectors of 6144 bytes. Right: refused.

This does not hold here: sectorsize of the super block is a power of two from 4096 to 65536. What a careless reader does with it: Tests the range alone, and looks up checksums and the ends of files by sectors of 6144 bytes. Right: refused.
