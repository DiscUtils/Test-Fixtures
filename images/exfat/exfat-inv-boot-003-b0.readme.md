# exfat-inv-boot-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BOOT-003: main boot sector (sector 0 of the main boot region) BootSignature@510 u16le 0x0000 backup boot sector (sector 0 of the backup boot region) BootSignature@510 u16le 0x0000 --sums main --sums backup. The mistake it shows: Does not check it and lists a volume the reference refuses. Right: refused; a boot-sector field with a forbidden value (rules.md section 7), in both regions, so neither copy serves. Linux refuses at its first check. fsck.exfat never tests the signature. A fault in the main region only is a different state: the backup serves.

This does not hold here: BootSignature (bytes 510..511 of the boot sector) is AA55h. What a careless reader does with it: does not check it and lists a volume the reference refuses.
