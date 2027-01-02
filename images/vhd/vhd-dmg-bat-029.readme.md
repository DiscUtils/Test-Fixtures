# vhd-dmg-bat-029

**Facts:** files `disk.vhd` (image, 2048 bytes). It is a disk of 128 MiB with 512-byte sectors: an error for every sector of 0+1048576, 67108864+67108864; zeros elsewhere.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHD-DMG-BAT-029: The file ends inside the BAT; footer copy, dynamic header and the first entries are whole. Written: everything before the cut; not written: the other entries, all blocks and the end footer. A reader that treats the entries it could not read as unused shows zeros for blocks that it cannot know and calls the disk sound.

Read by Windows Server 2025, with an error, as expected.
