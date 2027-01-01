# exfat-chk-boot-030

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-CHK-BOOT-030: main boot checksum sector (sector 11 of the main boot region) checksum word 127@508 00000000 backup boot checksum sector (sector 11 of the backup boot region) checksum word 127@508 00000000. The mistake it shows: Compares only the first word of the checksum sector, finds both regions sound and opens the volume; or skips the checksum.

This does not hold here: At least one of the two boot regions matches its own Boot Checksum sector. What a careless reader does with it: compares only the first word of the checksum sector, finds both regions sound and opens the volume; or skips the checksum, or falls back to the backup without checking it.
