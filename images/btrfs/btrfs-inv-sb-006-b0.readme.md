# btrfs-inv-sb-006-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-INV-SB-006: super nodesize@148 u32 131072 super leafsize@152 u32 131072. The mistake it shows: Reads tree blocks of 128 KiB: their checksums fail, or items are looked for behind the real block. Right: refused before the first tree block.

This does not hold here: nodesize of the super block is a power of two, not below sectorsize and not above 65536. What a careless reader does with it: Reads tree blocks of 128 KiB: their checksums fail, or items are looked for behind the real block. Right: refused before the first tree block.
