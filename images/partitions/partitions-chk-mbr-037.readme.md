# partitions-chk-mbr-037

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-CHK-MBR-037: the disk holds an NTFS volume from sector 0 and no partition table. The mistake it shows: Takes 55 AA alone for an MBR and lists partitions from the boot code: 1 at LBA 1920221984 with 1816210284 sectors (type 0x72), 2 at LBA 1936028192 with 1953653108 sectors (type 0x6C), and from slot 4 one at LBA 27722122 with 447 sectors if type 0 is not skipped. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A disk that Windows Server 2025 formatted as NTFS without any partition table: sector 0 is the volume's boot sector, and its boot messages fill the four MBR slots with entries that lie far past the disk. The disk is no MBR disk, although its sector 0 ends in 55 AA, so it catches a reader that takes 55 AA alone for an MBR. Made once on the Windows server and imported as a closed build.
