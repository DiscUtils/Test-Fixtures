# vhdx-dmg-bat-017

**Facts:** files `disk.vhdx` (image, 5767168 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+1048576; the content of the disk at 2097152+524288; an error for every sector of 2621440+524288; zeros elsewhere.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHDX-DMG-BAT-017: File cut short inside a FULLY_PRESENT block, so that virtual sectors of that block lie past the end of the file. A reader that fills the missing bytes with zeros or ends the read early without an error shows lost sectors as content.

Read by Windows Server 2025, with an error, as expected.
