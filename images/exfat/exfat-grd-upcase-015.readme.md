# exfat-grd-upcase-015

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-GRD-UPCASE-015: up-case entry of the root DataLength@24 u64le 0x10000000000. The mistake it shows: Allocates or loops over DataLength bytes before testing it against the volume and dies or hangs.

This does not hold here: DataLength of the Up-case Table entry is the byte length of the table: even, at most 131072 and within its cluster chain. What a careless reader does with it: allocates or loops over DataLength bytes, 2^40, before it tests the length, and dies or hangs.
