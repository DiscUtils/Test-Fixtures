# vhd-dmg-bat-024

**Facts:** files `disk.vhd` (image, 1052672 bytes). It is a disk of 96 MiB with 512-byte sectors: the content of the disk at 68157440+524288; an error for every sector of 0+67108864; zeros elsewhere.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHD-DMG-BAT-024: One 512-byte sector of the BAT reads as zeros, so its 128 entries are 0 and point at the footer copy. Written: the other sectors; not written: the 128 entries. A reader that does not test an entry against the end of the metadata returns footer copy, header, BAT and foreign blocks as disk data without a report.

Read by Windows Server 2025, with an error, as expected.
