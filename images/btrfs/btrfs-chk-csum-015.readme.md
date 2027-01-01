# btrfs-chk-csum-015

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. BTRFS-CHK-CSUM-015: super csum_type@196 u16 4. The mistake it shows: Assumes CRC-32C (or indexes its algorithm table out of range), finds the super block checksum right and lists data.bin and small.txt, where it must refuse.

This does not hold here: csum_type of the super block is 0 (crc32c), 1 (xxhash64), 2 (sha256) or 3 (blake2b). What a careless reader does with it: Gate. Falls back to CRC-32C, which fits here, and lists the files. Right: refused.
