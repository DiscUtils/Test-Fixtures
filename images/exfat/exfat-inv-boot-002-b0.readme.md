# exfat-inv-boot-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BOOT-002: main boot sector (sector 0 of the main boot region) MustBeZero@11 000208200002 backup boot sector (sector 0 of the backup boot region) MustBeZero@11 000208200002 --sums main --sums backup. The mistake it shows: Ignores the field and lists a volume the reference refuses, or takes a FAT BPB left there and reads it as FAT. Right: refused; a boot-sector field with a forbidden value (rules.md section 7), in both regions, so neither copy serves. Linux refuses without a message of its own. fsck.exfat never looks at the field and exits 0.

This does not hold here: MustBeZero (bytes 11..63 of the boot sector) is all zero. What a careless reader does with it: ignores the field and lists a volume the reference refuses, or takes a FAT BPB left there and reads it as FAT.
