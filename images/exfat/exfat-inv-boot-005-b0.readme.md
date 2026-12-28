# exfat-inv-boot-005-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BOOT-005: main boot sector (sector 0 of the main boot region) SectorsPerClusterShift@109 u8 17 backup boot sector (sector 0 of the backup boot region) SectorsPerClusterShift@109 u8 17 --sums main --sums backup. The mistake it shows: Accepts it and fails with an overflow, huge allocation or wrong content instead of refusing. Right: refused; a boot-sector field with a forbidden value (rules.md section 7), in both regions, so neither copy serves. Linux refuses; fsck.exfat finds no sound region and exits 4. also_breaks: with 64 MiB clusters no cluster fits in the volume, so ClusterCount is too large.

This does not hold here: SectorsPerClusterShift (byte 109 of the boot sector) is at most 25 - BytesPerSectorShift. What a careless reader does with it: accepts it and fails with an overflow, huge allocation or wrong content instead of refusing.
