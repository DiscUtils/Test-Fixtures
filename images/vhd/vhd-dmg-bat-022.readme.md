# vhd-dmg-bat-022

**Facts:** files `disk.vhd` (image, 4206592 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+2097152; the content of the disk at 4194304+2097152; zeros elsewhere.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHD-DMG-BAT-022: The last block ends exactly at the end of the file and no footer follows it; the footer copy at offset 0 is right. Written: bitmap, data and BAT entry over the old end footer; not written: the footer at the new end. A reader that takes the footer from the copy at offset 0 but still keeps the last 512 bytes of the file for the end footer opens the disk and loses the last sector of the block, though the block is whole.

Read by Windows Server 2025, with an error, as expected.
