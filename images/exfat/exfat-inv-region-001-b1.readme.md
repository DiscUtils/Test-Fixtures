# exfat-inv-region-001-b1

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-REGION-001: main boot sector (sector 0 of the main boot region) whole sector, first 512 bytes@0 00 x 512 main boot sector excess space of the main boot region ExcessSpace@0 00 x 3584. The mistake it shows: Needs a readable main boot sector for the file system name and the sector size before it looks for the backup, or looks for the backup only at byte 6144 (12 sectors of 512 bytes), and says that there is no exFAT volume. Right: the files, by the backup region, which lies at sector 12 of 4096-byte sectors.

This does not hold here: Every 4-byte word of the Main Boot Checksum sector is the checksum of sectors 0 to 10 of the main boot region. What a careless reader does with it: needs a readable main boot sector for the file system name and the sector size before it looks for the backup, or looks for the backup only at byte 6144 (12 sectors of 512 bytes), and says that there is no exFAT volume.
