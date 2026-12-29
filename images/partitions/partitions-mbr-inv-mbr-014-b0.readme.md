# partitions-mbr-inv-mbr-014-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-INV-MBR-014: 0+510=5500. The mistake it shows: Returns 1: LBA 2048, 16384; 2: LBA 20480, 8192; 5: LBA 34816, 10240; 6: LBA 49152, 12288; 7: LBA 65536, 20480 from a sector that holds no table.

This does not hold here: the sector at LBA 0 of an MBR disk ends in the signature bytes 55 AA at bytes 510 and 511. What a careless reader does with it: returns 1: LBA 2048, 16384; 2: LBA 20480, 8192; 5: LBA 34816, 10240; 6: LBA 49152, 12288; 7: LBA 65536, 20480 from a sector that holds no table.

Linux and libblkid, libfdisk, parted, 7zip, sleuthkit, disktype find no such table on this disk, as expected.
