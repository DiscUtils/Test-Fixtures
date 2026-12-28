# exfat-inv-upcase-009-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-UPCASE-009: up-case entry of the root DataLength@24 u64le 0x10000000000. The mistake it shows: Allocates or loops over DataLength bytes before testing it against the volume and dies or hangs. Right: as Linux reads (rules.md section 7): it reads to the device end, fails with -EIO and refuses the mount. fsck.exfat reuses the table at cluster 3 and rewrites the entry, exit 1. relan refuses (-EIO). An odd length, 5837 with a checksum over those bytes, breaks the rule too: Linux logs 'failed to load upcase table' (its checksum covers the 5836 bytes that it uses), takes its built-in table and reads the files (run).

This does not hold here: DataLength of the Up-case Table entry is the byte length of the table: even, at most 131072 and within its cluster chain. What a careless reader does with it: allocates or loops over DataLength bytes, 2^40, before it tests the length, and dies or hangs.
