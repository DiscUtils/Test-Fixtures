# exfat-inv-boot-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BOOT-001: main boot sector (sector 0 of the main boot region) FileSystemName@3 4558464154312020 backup boot sector (sector 0 of the backup boot region) FileSystemName@3 4558464154312020 --sums main --sums backup. The mistake it shows: Identifies by signature, geometry or a 5-byte prefix only and lists files of a volume the reference reader refuses. Right: refused; a boot-sector field with a forbidden value (rules.md section 7), in both regions, so neither copy serves. Linux refuses. fsck.exfat 1.4.5 stops with exit 8 before it looks at the backup.

This does not hold here: FileSystemName (bytes 3..10 of the boot sector) is 'EXFAT   ', eight bytes with three trailing spaces. What a careless reader does with it: identifies by signature, geometry or a 5-byte prefix only and lists files of a volume the reference reader refuses.
