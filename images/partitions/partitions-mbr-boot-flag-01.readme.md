# partitions-mbr-boot-flag-01

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-MBR-041: partitions:disk.table=mbr & partitions:mbr.boot_other. The mistake it shows: Refuses the whole table over the boot flag, or takes any non-zero value as active: no partitions at all, or partition 2 marked bootable.

One used primary entry has a boot flag byte other than 0x00 and 0x80 (e.g. 0x01), beside an entry with 0x00; signature and LBA fields sound. What a careless reader does with it: refuses the whole table over the boot flag, or takes any non-zero value as active: no partitions at all, or partition 2 marked bootable.

Linux: refuses the table. Linux takes a boot byte of 0 or 0x80 only; the entries are sound. The right list was read from this disk by libfdisk, sleuthkit.
