# exfat-chk-boot-021

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-CHK-BOOT-021: main boot sector (sector 0 of the main boot region) FileSystemName@3 4558464154312020 backup boot sector (sector 0 of the backup boot region) FileSystemName@3 4558464154312020 --sums main --sums backup. The mistake it shows: Identifies the volume by signature, geometry or a 5-byte prefix and lists files of a volume the reference refuses.

This does not hold here: FileSystemName (bytes 3..10 of the boot sector) is 'EXFAT   ', eight bytes with three trailing spaces. What a careless reader does with it: identifies by signature, geometry or a 5-byte prefix only and lists files of a volume the reference reader refuses.
