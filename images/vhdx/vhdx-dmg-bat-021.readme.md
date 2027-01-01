# vhdx-dmg-bat-021

**Facts:** files `disk.vhdx` (image, 7340032 bytes), `parent.vhdx` (parent, 8388608 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 2097152+2097152; an error for every sector of 0+2097152; zeros elsewhere.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHDX-DMG-BAT-021: Differencing disk with a PARTIALLY_PRESENT block whose bitmap entry lies in another 4 KiB sector of the BAT, and that sector reads as zeros: the bitmap entry and all its neighbours are NOT_PRESENT with offset 0 (2 MiB blocks and 512-byte sectors: entry 2048 opens the fifth sector). A reader that does not check the state of the bitmap entry takes bytes at the start of the file as the bitmap and mixes child and parent sectors wrongly without a report.

Read by Windows Server 2025, with an error, as expected.
