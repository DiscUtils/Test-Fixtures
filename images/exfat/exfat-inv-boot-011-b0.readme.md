# exfat-inv-boot-011-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BOOT-011: main boot sector (sector 0 of the main boot region) NumberOfFats@110 u8 0 backup boot sector (sector 0 of the backup boot region) NumberOfFats@110 u8 0 --sums main --sums backup. The mistake it shows: Tests only whether the number is 2, or not at all, and lists the files of a volume it must refuse. Right: refused; a boot-sector field with a forbidden value (rules.md section 7), in both regions, so neither copy serves. Linux refuses; fsck.exfat finds no sound region and exits 4; both do so for 3 as well.

This does not hold here: NumberOfFats (byte 110 of the boot sector) is 1 or 2. What a careless reader does with it: tests only whether the number is 2, or not at all, and lists the files of a volume it must refuse.
