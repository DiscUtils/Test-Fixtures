# exfat-inv-boot-004-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BOOT-004: main boot sector (sector 0 of the main boot region) BytesPerSectorShift@108 u8 13 backup boot sector (sector 0 of the backup boot region) BytesPerSectorShift@108 u8 13 --sums main --sums backup. The mistake it shows: Shifts by the unchecked value and crashes, hangs or returns garbage instead of refusing. Right: refused; a boot-sector field with a forbidden value (rules.md section 7), in both regions, so neither copy serves. Linux refuses; fsck.exfat finds no sound region and exits 4; both do so for 8 as well. Read with the edited sector size, the sectors VolumeLength counts would reach past the end of the image.

This does not hold here: BytesPerSectorShift (byte 108 of the boot sector) is 9 to 12. What a careless reader does with it: shifts by the unchecked value and crashes, hangs or returns garbage instead of refusing.
