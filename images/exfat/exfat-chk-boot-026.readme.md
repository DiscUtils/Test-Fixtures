# exfat-chk-boot-026

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-CHK-BOOT-026: main boot sector (sector 0 of the main boot region) FileSystemRevision@104 u16le 0x0200 backup boot sector (sector 0 of the backup boot region) FileSystemRevision@104 u16le 0x0200 --sums main --sums backup. The mistake it shows: Never reads the revision, mounts and lists a volume of a layout it does not know.

This does not hold here: The major revision (byte 105, the high byte of FileSystemRevision) is 1. What a careless reader does with it: never reads the revision (as the reference reader does): mounts and lists a volume of a layout it does not know.
