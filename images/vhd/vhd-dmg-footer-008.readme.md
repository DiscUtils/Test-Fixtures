# vhd-dmg-footer-008

**Facts:** files `disk.vhd` (image, 6295552 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 6291456+2097152; zeros elsewhere.

VHD-DMG-FOOTER-008: A dynamic disk whose last sector, the end footer, reads as zeros; the footer copy at 0, header, BAT and blocks are sound. Written: all else; not written: the end footer. A reader that looks for the footer only at the end refuses the whole disk although the copy at 0 describes it and all data still reads.

Read by Windows Server 2025, with the data that was written.
