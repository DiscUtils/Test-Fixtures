# vhdx-dmg-parent-006

**Facts:** files `disk.vhdx` (image, 5242880 bytes), `parent.vhdx` (parent, 7340032 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 5242880+65536; an error for every sector of 0+5242880, 5308416+3080192.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHDX-DMG-PARENT-006: A child whose parent was written after the child was made: new data and a new DataWriteGuid in the parent, the old GUID in the child's parent_linkage, a parent_linkage2 of zeros. A reader that does not compare the two mixes the parent's new data into the old child; its user sees a corrupt disk without a warning.

Read by Windows Server 2025, with an error, as expected.
