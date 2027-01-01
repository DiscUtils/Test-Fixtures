# vhd-grd-parent-015

**Facts:** files `disk.vhd` (image, 5120 bytes), `other.vhd` (parent, 5120 bytes). It is a disk of 8 MiB with 512-byte sectors: an error for every sector of 0+8388608.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHD-GRD-PARENT-015: Two differencing disks name each other as parent, with matching Unique Ids and names. A reader without a check for cycles opens parents without end until it hangs or the stack overflows.

Read by Windows Server 2025, with an error, as expected.
