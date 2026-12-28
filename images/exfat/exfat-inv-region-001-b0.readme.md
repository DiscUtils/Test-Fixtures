# exfat-inv-region-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-REGION-001: main boot sector (sector 0 of the main boot region) FirstClusterOfRootDirectory@96 u32le 100. The mistake it shows: Skips the boot checksum, follows the changed root cluster and lists an empty root. Right: the files, by the geometry of the backup region: /a.bin is 4096 bytes of A then 4096 of C, /b.bin 4096 of B.

This does not hold here: Every 4-byte word of the Main Boot Checksum sector is the checksum of sectors 0 to 10 of the main boot region. What a careless reader does with it: skips the boot checksum, follows the changed root cluster and lists an empty root.
