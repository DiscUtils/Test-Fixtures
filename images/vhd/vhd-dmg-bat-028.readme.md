# vhd-dmg-bat-028

**Facts:** files `disk.vhd` (image, 5246464 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+5242880; an error for every sector of 5242880+1048576; zeros elsewhere.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHD-DMG-BAT-028: The file ends inside the last block; the end footer is gone, the copy at offset 0 and all earlier blocks are whole. Written: everything before the cut; not written: the rest of the last block and the end footer. A reader that takes the bytes behind the end of the file for zeros, or ends the read early without an error, shows lost sectors of the cut block as content.

Read by Windows Server 2025, with an error, as expected.
