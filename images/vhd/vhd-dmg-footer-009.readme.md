# vhd-dmg-footer-009

**Facts:** files `disk.vhd` (image, 6295552 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 0+3145728; the content of the disk at 6291456+2097152; zeros elsewhere.

VHD-DMG-FOOTER-009: A dynamic disk whose sector 0, the footer copy, reads as zeros; the end footer, header, BAT and blocks are sound. Written: all else; not written: the copy. A reader that takes the footer of a dynamic disk from offset 0 only refuses a disk whose end footer is good.

Read by Windows Server 2025, with the data that was written.
