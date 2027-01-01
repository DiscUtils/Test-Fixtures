# partitions-grd-mbr-031

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-GRD-MBR-031: 0+490=400d0300. The mistake it shows: Drops the extended entry as out of range and returns only LBA 2048 and 20480, without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: the extended partition ends on the disk. What a careless reader does with it: drops the extended entry as out of range and returns only LBA 2048 and 20480, without an error.

The right list was read from this disk by Linux and by libblkid, libfdisk, grub, 7zip, sleuthkit, disktype.
