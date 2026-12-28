# exfat-inv-region-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-REGION-002: main boot checksum sector (sector 11 of the main boot region) checksum word 127@508 00000000 backup boot checksum sector (sector 11 of the backup boot region) checksum word 127@508 00000000. The mistake it shows: Compares only the first word of the checksum sector, finds both regions sound and opens the volume; or skips the checksum, or falls back to the backup without checking it. Right: refused; no sound copy is left (3.1, 3.4), and every word of the sector is the checksum. Linux refuses with 'Invalid boot checksum' and fsck.exfat 1.4.5 exits 4 (run 2026-12-28). Both regions are broken because with the main one alone the right answer is the same files. The break also makes the main region fail, which is EXFAT-INV-REGION-001; no edit isolates it.

This does not hold here: At least one of the two boot regions matches its own Boot Checksum sector. What a careless reader does with it: compares only the first word of the checksum sector, finds both regions sound and opens the volume; or skips the checksum, or falls back to the backup without checking it.
